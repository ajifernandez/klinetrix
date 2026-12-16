"""Webhook endpoints for external services (Postmark, Stripe SaaS billing).

No JWT auth — each endpoint is protected by service-specific Basic Auth, a secret, or a signature.
"""
import hashlib
import hmac
import logging
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import blind_index
from app.db.session import get_db
from app.models.clinic_ops import PatientInvoice
from app.models.plan import Invoice
from app.models.saas import ClinicBilling
from app.models.postmark import PostmarkWebhookReceipt
from app.models.user import Patient

logger = logging.getLogger(__name__)

router = APIRouter(tags=["webhooks"])

WEBHOOK_SECRET = os.getenv("POSTMARK_WEBHOOK_SECRET", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
_postmark_basic_auth = HTTPBasic(auto_error=False)

# Idempotency: track processed Stripe SaaS event IDs in RedisStore (shared across replicas).
_STRIPE_EVENTS_SET_KEY = "stripe_saas_events"


def _postmark_auth_valid(credentials: HTTPBasicCredentials | None, legacy_secret: str) -> bool:
    settings = get_settings()
    username = settings.POSTMARK_WEBHOOK_USERNAME
    password = settings.POSTMARK_WEBHOOK_PASSWORD
    if settings.ENV == "production":
        return bool(
            username
            and password
            and credentials
            and hmac.compare_digest(credentials.username, username)
            and hmac.compare_digest(credentials.password, password)
        )
    if username or password:
        return bool(
            username
            and password
            and credentials
            and hmac.compare_digest(credentials.username, username)
            and hmac.compare_digest(credentials.password, password)
        )
    return bool(WEBHOOK_SECRET and hmac.compare_digest(legacy_secret, WEBHOOK_SECRET))


def _webhook_occurrence(value: str | None) -> datetime:
    if value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.replace(tzinfo=None) if parsed.tzinfo else parsed
        except ValueError:
            pass
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _postmark_event_key(
    *, trace_id: str | None, message_id: str, record_type: str, recipient_hash: str | None
) -> str:
    material = "|".join((trace_id or "", message_id, record_type, recipient_hash or ""))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _webhook_patients(db: Session, email: str | None, metadata: dict, invoice: PatientInvoice | None) -> list[Patient]:
    recipient_type = metadata.get("recipient_type")
    if recipient_type in {"account", "external"}:
        return []
    metadata_email_hash = metadata.get("patient_email_hash")
    email_hash = metadata_email_hash or (blind_index(email) if email else None)
    if metadata_email_hash and (not isinstance(metadata_email_hash, str) or len(metadata_email_hash) != 64):
        return []
    raw_patient_id = metadata.get("patient_id") or (invoice.patient_id if invoice else None)
    raw_clinic_id = metadata.get("clinic_id") or (invoice.clinic_id if invoice else None)
    try:
        patient_id = int(raw_patient_id) if raw_patient_id else None
        clinic_id = int(raw_clinic_id) if raw_clinic_id else None
    except (TypeError, ValueError):
        return []
    query = db.query(Patient)
    if patient_id:
        query = query.filter(Patient.id == int(patient_id))
    elif email_hash:
        query = query.filter(Patient.email_hash == email_hash)
    else:
        return []
    if clinic_id:
        query = query.filter(Patient.clinic_id == int(clinic_id))
    patients = query.all()
    if email_hash:
        patients = [patient for patient in patients if patient.email_hash == email_hash]
    return patients


@router.post("/webhooks/postmark")
def postmark_webhook(
    request: Request,
    body: dict | None = None,
    credentials: HTTPBasicCredentials | None = Depends(_postmark_basic_auth),
    x_postmark_secret: str = Header(default=""),
    db: Session = Depends(get_db),
):
    """Idempotently record delivery events and reflect patient bounces/complaints."""
    if not _postmark_auth_valid(credentials, x_postmark_secret):
        logger.warning("Postmark webhook rejected: invalid credentials")
        raise HTTPException(status_code=403, detail="Forbidden")

    if not isinstance(body, dict):
        return {"status": "ok", "message": "No body provided"}

    record_type = body.get("RecordType", "")
    message_id = body.get("MessageID", "")
    metadata = body.get("Metadata") or {}
    if not isinstance(metadata, dict):
        metadata = {}
    if record_type not in {"Delivery", "Bounce", "SpamComplaint"}:
        logger.info("Postmark webhook ignored: RecordType=%s", record_type)
        return {"status": "ignored", "record_type": record_type}
    if not message_id:
        raise HTTPException(status_code=400, detail="Postmark MessageID is required")

    email = body.get("Email")
    email = email.strip() if isinstance(email, str) else ""
    email_hash = blind_index(email) if email else None
    occurred_at = _webhook_occurrence(body.get("DeliveredAt") or body.get("BouncedAt"))
    trace_id = request.headers.get("X-PM-Webhook-Trace-Id")
    event_key = _postmark_event_key(
        trace_id=trace_id,
        message_id=message_id,
        record_type=record_type,
        recipient_hash=email_hash,
    )
    try:
        with db.begin_nested():
            db.add(PostmarkWebhookReceipt(
                event_key=event_key,
                message_id=message_id,
                record_type=record_type,
                trace_id=trace_id,
            ))
            db.flush()
    except IntegrityError:
        return {"status": "duplicate", "message_id": message_id}

    invoice_id_str = metadata.get("invoice_id", "")
    invoice = None
    invoice_id = None
    try:
        if invoice_id_str:
            invoice_id = int(invoice_id_str)
            invoice = db.execute(
                select(PatientInvoice).where(PatientInvoice.id == invoice_id)
            ).scalar_one_or_none()
    except (ValueError, TypeError):
        logger.warning("Invalid Postmark invoice metadata (MessageID: %s)", message_id)
    if invoice and metadata.get("clinic_id"):
        try:
            if int(metadata["clinic_id"]) != invoice.clinic_id:
                logger.warning("Postmark invoice tenant mismatch (MessageID: %s)", message_id)
                invoice = None
        except (TypeError, ValueError):
            invoice = None

    patients = _webhook_patients(db, email, metadata, invoice)
    if record_type == "Delivery":
        if invoice:
            invoice.email_status = "delivered"
            invoice.email_error_detail = None
        for patient in patients:
            if email_hash and patient.email_suppression_email_hash == email_hash:
                continue
            patient.email_delivery_status = "delivered"
            patient.email_last_delivered_at = occurred_at
    elif record_type == "Bounce":
        bounce_type = str(body.get("Type") or "Unknown")[:48]
        try:
            type_code = int(body.get("TypeCode") or 0)
        except (TypeError, ValueError):
            type_code = 0
        hard_bounce = type_code == 1 or bounce_type.lower() == "hardbounce" or body.get("Inactive") is True
        if invoice:
            invoice.email_status = "bounced"
            invoice.email_error_detail = f"Bounce type {type_code}: {bounce_type}"
        for patient in patients:
            patient.email_delivery_status = "bounced"
            patient.email_bounced_at = occurred_at
            patient.email_bounce_type = bounce_type
            if hard_bounce and email_hash:
                patient.email_suppressed_at = occurred_at
                patient.email_suppression_reason = "hard_bounce"
                patient.email_suppression_email_hash = email_hash
    elif record_type == "SpamComplaint":
        if invoice:
            invoice.email_status = "bounced"
            invoice.email_error_detail = "Spam complaint received"
        for patient in patients:
            patient.email_delivery_status = "complained"
            patient.email_complained_at = occurred_at
            if email_hash:
                patient.email_suppressed_at = occurred_at
                patient.email_suppression_reason = "spam_complaint"
                patient.email_suppression_email_hash = email_hash

    db.commit()
    return {
        "status": "ok",
        "invoice_id": invoice_id,
        "email_status": invoice.email_status if invoice else None,
        "patients_updated": len(patients),
        "record_type": record_type,
    }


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
