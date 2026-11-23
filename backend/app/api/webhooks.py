"""Postmark webhook endpoint for invoice delivery status updates.

Receives Delivery, Bounce, and SpamComplaint events from Postmark
and updates the PatientInvoice email_status accordingly.

Protected by POSTMARK_WEBHOOK_SECRET header — no JWT auth needed (external service).
"""
import logging
import os

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.clinic_ops import PatientInvoice

logger = logging.getLogger(__name__)

router = APIRouter(tags=["webhooks"])

WEBHOOK_SECRET = os.getenv("POSTMARK_WEBHOOK_SECRET", "")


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
    if WEBHOOK_SECRET and x_postmark_secret != WEBHOOK_SECRET:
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
