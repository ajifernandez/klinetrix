"""Webhook endpoints for external services (Postmark, Stripe SaaS billing).

No JWT auth — each endpoint is protected by its own secret/signature.
"""
import hashlib
import hmac
import logging
import os
import time
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.clinic_ops import PatientInvoice
from app.models.plan import Invoice
from app.models.saas import ClinicBilling

logger = logging.getLogger(__name__)

router = APIRouter(tags=["webhooks"])

WEBHOOK_SECRET = os.getenv("POSTMARK_WEBHOOK_SECRET", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")

# Idempotency: track processed Stripe SaaS event IDs in RedisStore (shared across replicas).
_STRIPE_EVENTS_SET_KEY = "stripe_saas_events"


@router.post("/webhooks/postmark")
def postmark_webhook(
    x_postmark_secret: str = Header(default=""),
    body: dict = None,
    db: Session = Depends(get_db),
):
    """Receive Postmark webhook events and update invoice email status.

    This endpoint is public (no JWT auth) but protected by POSTMARK_WEBHOOK_SECRET.
    Postmark sends Delivery, Bounce, and SpamComplaint events.
    """
    # Verify secret
    if not WEBHOOK_SECRET or not hmac.compare_digest(
        x_postmark_secret, WEBHOOK_SECRET
    ):  # fail closed
        logger.warning("Postmark webhook rejected: invalid secret")
        raise HTTPException(status_code=403, detail="Forbidden")

    if not body:
        return {"status": "ok", "message": "No body provided"}

    record_type = body.get("RecordType", "")
    message_id = body.get("MessageID", "")
    metadata = body.get("Metadata", {})
    invoice_id_str = metadata.get("invoice_id", "")

    if not invoice_id_str:
        logger.warning("Postmark webhook without invoice_id metadata: %s", message_id)
        return {"status": "ok", "message": "No invoice_id in metadata"}

    try:
        invoice_id = int(invoice_id_str)
    except (ValueError, TypeError):
        logger.warning("Invalid invoice_id in webhook metadata: %s", invoice_id_str)
        return {"status": "ok", "message": "Invalid invoice_id"}

    # Find the invoice
    invoice = db.execute(
        select(PatientInvoice).where(PatientInvoice.id == invoice_id)
    ).scalar_one_or_none()

    if not invoice:
        logger.warning("Postmark webhook for unknown invoice_id: %s", invoice_id)
        return {"status": "ok", "message": "Invoice not found"}

    # Process by record type
    if record_type == "Delivery":
        invoice.email_status = "delivered"
        logger.info("Invoice %s delivered (MessageID: %s)", invoice_id, message_id)

    elif record_type == "Bounce":
        bounce_type = body.get("Type", "Unknown")
        description = body.get("Description", "")
        invoice.email_status = "bounced"
        invoice.email_error_detail = f"Bounce ({bounce_type}): {description[:500]}"
        logger.warning(
            "Invoice %s bounced: %s (MessageID: %s)",
            invoice_id,
            description[:200],
            message_id,
        )

    elif record_type == "SpamComplaint":
        invoice.email_status = "bounced"
        invoice.email_error_detail = "Spam complaint received"
        logger.warning("Invoice %s spam complaint (MessageID: %s)", invoice_id, message_id)

    else:
        logger.info("Postmark webhook ignored: RecordType=%s", record_type)

    db.commit()
    return {"status": "ok", "invoice_id": invoice_id, "email_status": invoice.email_status}


# ---------------------------------------------------------------------------
# Stripe SaaS billing webhook
# ---------------------------------------------------------------------------
# Handles platform->clinic billing events (subscription invoices, not patient
# payments).  Separate from payments.py which handles patient->clinic checkout.
# ---------------------------------------------------------------------------


def _verify_stripe_signature(body: bytes, signature: str) -> dict | None:
    """Verify Stripe webhook signature and return the parsed event, or None."""
    if not STRIPE_WEBHOOK_SECRET:
        logger.error("STRIPE_WEBHOOK_SECRET not configured — cannot verify signature")
        return None
    try:
        import stripe
    except ImportError:
        logger.error("stripe package not installed — cannot process webhook")
        return None
    try:
        event = stripe.Webhook.construct_event(body, signature, STRIPE_WEBHOOK_SECRET)
        return event
    except ValueError:
        logger.warning("Stripe webhook: invalid payload")
        return None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Stripe webhook: signature verification failed: %s", exc)
        return None


def _find_saaS_invoice_by_gateway_id(db: Session, gateway_id: str) -> Invoice | None:
    """Find a SaaS Invoice row by Stripe PaymentIntent ID stored in gateway_id."""
    return db.execute(
        select(Invoice).where(Invoice.gateway_id == gateway_id)
    ).scalar_one_or_none()


def _find_clinic_billing_by_stripe_customer(db: Session, customer_id: str) -> ClinicBilling | None:
    return db.execute(
        select(ClinicBilling).where(ClinicBilling.stripe_customer_id == customer_id)
    ).scalar_one_or_none()


@router.post("/webhooks/stripe-saas")
async def stripe_saas_webhook(
    request: Request,
    stripe_signature: str = Header(default=""),
    db: Session = Depends(get_db),
):
    """Receive Stripe webhook events for SaaS billing (platform <- clinic).

    This endpoint is public (no JWT auth) but protected by Stripe signature verification.
    Handles:
      - invoice.payment_failed  → record the provider error; local retry policy remains authoritative
      - invoice.payment_succeeded → mark the matching invoice paid and restore access if clear
      - checkout.session.completed → confirm card saved for setup sessions
      - payment_intent.payment_failed → record failed charge attempt
      - payment_intent.succeeded → record successful charge attempt
    """
    if os.getenv("PAYMENTS_ENABLED", "1") != "1":
        raise HTTPException(status_code=503, detail="Stripe payments are disabled in this beta.")
    body = await request.body()

    # --- Signature verification ---
    if not stripe_signature:
        logger.warning("Stripe SaaS webhook: no stripe-signature header")
        raise HTTPException(status_code=400, detail="No signature provided")

    event = _verify_stripe_signature(body, stripe_signature)
    if event is None:
        raise HTTPException(status_code=400, detail="Invalid signature")
    if not isinstance(event, dict):
        event = event.to_dict()

    event_id = event.get("id", "")
    event_type = event.get("type", "")
    data = event.get("data", {})
    object_data = data.get("object", {})

    # --- Idempotency check ---
    from app.services.redis_store import store

    if store.is_in_set(_STRIPE_EVENTS_SET_KEY, event_id):
        logger.info("Stripe SaaS webhook: duplicate event %s (%s) — skipping", event_id, event_type)
        return {"status": "ok", "event": event_type, "idempotent": True}

    logger.info("Stripe SaaS webhook: %s (event_id=%s)", event_type, event_id)

    try:
        if event_type == "invoice.payment_failed":
            _handle_invoice_payment_failed(db, object_data)
        elif event_type == "invoice.payment_succeeded":
            _handle_invoice_payment_succeeded(db, object_data)
        elif event_type == "checkout.session.completed":
            _handle_checkout_session_completed(db, object_data)
        elif event_type == "payment_intent.payment_failed":
            _handle_payment_intent_failed(db, object_data)
        elif event_type == "payment_intent.succeeded":
            _handle_payment_intent_succeeded(db, object_data)
        else:
            logger.info("Stripe SaaS webhook: unhandled event type %s", event_type)
    except Exception as exc:  # noqa: BLE001
        logger.error("Stripe SaaS webhook: error processing %s: %s", event_type, exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal error processing webhook")

    # Mark processed only after success so Stripe retries of failed events are not dropped
    store.add_to_set(_STRIPE_EVENTS_SET_KEY, event_id, ttl=86400 * 30)
    if store.set_size(_STRIPE_EVENTS_SET_KEY) > 10000:
        store.clear_set(_STRIPE_EVENTS_SET_KEY)

    return {"status": "ok", "event": event_type}


def _handle_invoice_payment_failed(db: Session, invoice_data: dict) -> None:
    """Record a provider failure; the four-attempt local retry policy remains authoritative."""
    metadata = invoice_data.get("metadata", {})
    invoice_id_str = metadata.get("invoice_id")
    clinic_id_str = metadata.get("clinic_id")
    if not invoice_id_str:
        logger.info("invoice.payment_failed without a platform invoice_id; retry policy is unchanged")
        return
    try:
        clinic_id = int(clinic_id_str) if clinic_id_str else None
        invoice_id = int(invoice_id_str)
    except (ValueError, TypeError):
        logger.warning("Invalid local invoice metadata in invoice.payment_failed")
        return

    query = select(Invoice).where(Invoice.id == invoice_id, Invoice.status.in_(["sent", "overdue"]))
    if clinic_id is not None:
        query = query.where(Invoice.clinic_id == clinic_id)
    inv = db.execute(query).scalar_one_or_none()

    if not inv:
        logger.info("invoice.payment_failed: no matching pending platform invoice %s", invoice_id)
        return

    error = invoice_data.get("last_finalization_error") or {}
    inv.gateway_status = error.get("message") or "Stripe notificó un intento fallido; se aplicarán los reintentos de la plataforma."
    db.commit()
    logger.info("Stripe invoice failure recorded for platform invoice %s; scheduled retries remain active", inv.id)


def _handle_invoice_payment_succeeded(db: Session, invoice_data: dict) -> None:
    """Mark the matching local invoice paid and restore access when all debt is cleared."""
    metadata = invoice_data.get("metadata", {})
    invoice_id_str = metadata.get("invoice_id")
    clinic_id_str = metadata.get("clinic_id")
    if not invoice_id_str:
        logger.info("invoice.payment_succeeded without a platform invoice_id; ignoring unrelated Stripe invoice")
        return
    try:
        clinic_id = int(clinic_id_str)
        invoice_id = int(invoice_id_str)
    except (ValueError, TypeError):
        logger.warning("Invalid local invoice metadata in invoice.payment_succeeded")
        return

    inv = db.execute(
        select(Invoice).where(
            Invoice.id == invoice_id,
            Invoice.clinic_id == clinic_id,
            Invoice.status.in_(["sent", "overdue", "lost"]),
        )
    ).scalar_one_or_none()

    if not inv:
        logger.info("invoice.payment_succeeded: no pending invoice for clinic %s", clinic_id)
        return

    inv.status = "paid"
    inv.paid_at = datetime.utcnow()
    inv.gateway_status = "succeeded"
    if invoice_data.get("payment_intent"):
        inv.gateway_id = invoice_data["payment_intent"]
    db.commit()

    from app.services.saas_billing import reactivate_if_clear

    if reactivate_if_clear(db, clinic_id):
        logger.info("Clinic %s reactivated after invoice %s paid", clinic_id, inv.name or inv.id)


def _handle_checkout_session_completed(db: Session, session_data: dict) -> None:
    """checkout.session.completed → confirm card saved for setup intent sessions."""
    mode = session_data.get("mode", "")
    if mode != "setup":
        logger.info("checkout.session.completed (non-setup) — ignoring in SaaS webhook")
        return

    customer_id = session_data.get("customer")
    if not customer_id:
        logger.warning("checkout.session.completed without customer")
        return

    billing = _find_clinic_billing_by_stripe_customer(db, customer_id)
    if not billing:
        logger.warning("checkout.session.completed: unknown stripe_customer %s", customer_id)
        return

    # Store the reusable payment method (pm_...), never the setup intent id (seti_...):
    # off-session charges need a PaymentMethod. Raise on failure so Stripe retries the event.
    session_id = session_data.get("id")
    if session_data.get("setup_intent") and session_id:
        from app.services.gateway import get_gateway

        card = get_gateway().card_from_session(session_id)
        billing.payment_method_id = card.payment_method_id
        billing.card_last4 = card.last4
        billing.card_brand = card.brand
        billing.card_exp = card.exp

    billing.updated_at = datetime.utcnow()
    db.commit()
    logger.info("Card saved for clinic %s (stripe_customer=%s)", billing.clinic_id, customer_id)


def _handle_payment_intent_failed(db: Session, pi_data: dict) -> None:
    """payment_intent.payment_failed → record the failure on the matching invoice."""
    gateway_id = pi_data.get("id")
    if not gateway_id:
        return

    inv = _find_saaS_invoice_by_gateway_id(db, gateway_id)
    if not inv:
        # May belong to a patient payment (payments.py webhook) — ignore
        return

    inv.gateway_status = pi_data.get("last_payment_error", {}).get("message", "payment_failed")
    inv.status = "overdue" if inv.status == "sent" else inv.status
    db.commit()
    logger.warning(
        "PaymentIntent %s failed for invoice %s: %s",
        gateway_id, inv.name or inv.id, inv.gateway_status,
    )


def _handle_payment_intent_succeeded(db: Session, pi_data: dict) -> None:
    """payment_intent.succeeded → mark the matching invoice as paid."""
    gateway_id = pi_data.get("id")
    if not gateway_id:
        return

    inv = _find_saaS_invoice_by_gateway_id(db, gateway_id)
    if not inv:
        # May belong to a patient payment (payments.py webhook) — ignore
        return

    if inv.status != "paid":
        inv.status = "paid"
        inv.paid_at = datetime.utcnow()
        inv.gateway_status = "succeeded"
        db.commit()
        logger.info("PaymentIntent %s succeeded → invoice %s marked paid", gateway_id, inv.name or inv.id)

        from app.services.saas_billing import reactivate_if_clear

        if reactivate_if_clear(db, inv.clinic_id):
            logger.info("Clinic %s reactivated after payment_intent %s", inv.clinic_id, gateway_id)
