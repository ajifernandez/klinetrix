"""Postmark email provider for multi-tenant invoice delivery.

Each clinic can use its own Postmark server token and domain, or fall back
to the global infrastructure token configured by the superadmin.

Uses httpx for direct REST API calls instead of postmark-python SDK,
which doesn't support per-call parameters like ReplyTo, Metadata, or dynamic tokens.
"""
import base64
import logging
import os
from datetime import datetime
from typing import Optional

import httpx

from app.core.config import DEFAULT_PLATFORM_BILLING_EMAIL, get_settings
from app.core.localization import format_currency, normalize_language, translate

logger = logging.getLogger(__name__)


# Default from_email used when clinic doesn't have one configured
DEFAULT_FROM_EMAIL = os.getenv("PLATFORM_BILLING_EMAIL", DEFAULT_PLATFORM_BILLING_EMAIL)
# Global Postmark server token (configured by superadmin)
GLOBAL_POSTMARK_TOKEN = os.getenv("POSTMARK_SERVER_TOKEN", "")


def _invoice_html_body(invoice_number: str, patient_name: str, total: str, currency: str, language: str = "es") -> str:
    """Generate RGPD-compliant HTML email body for invoice delivery.

    Neutral subject and body — no medical diagnoses, pathologies, or specialties.
    """
    brand_name = get_settings().APP_BRAND_NAME
    language = normalize_language(language)
    localized_total = format_currency(float(total), currency, language)
    return f"""<!DOCTYPE html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f5f5f5; margin: 0; padding: 0; }}
  .container {{ max-width: 600px; margin: 20px auto; background: #ffffff; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
  .header {{ background: #1e40af; color: #ffffff; padding: 24px 32px; }}
  .header h1 {{ margin: 0; font-size: 20px; font-weight: 600; }}
  .body {{ padding: 32px; color: #374151; }}
  .body p {{ margin: 0 0 16px; line-height: 1.6; }}
  .invoice-info {{ background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 6px; padding: 16px; margin: 20px 0; }}
  .invoice-info .row {{ display: flex; justify-content: space-between; padding: 6px 0; }}
  .invoice-info .label {{ color: #6b7280; font-size: 14px; }}
  .invoice-info .value {{ color: #111827; font-weight: 500; font-size: 14px; }}
  .footer {{ background: #f9fafb; padding: 16px 32px; text-align: center; color: #9ca3af; font-size: 12px; border-top: 1px solid #e5e7eb; }}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>{translate('Factura', language)} {invoice_number} · {brand_name}</h1>
  </div>
  <div class="body">
    <p>{translate('Hola', language)} {patient_name},</p>
    <p>{translate('Adjunto a este correo encontrará la factura', language)} <strong>{invoice_number}</strong> {translate('correspondiente a una consulta médica reciente.', language)}</p>
    <div class="invoice-info">
      <div class="row">
        <span class="label">{translate('Número de factura', language)}</span>
        <span class="value">{invoice_number}</span>
      </div>
      <div class="row">
        <span class="label">{translate('Importe total', language)}</span>
        <span class="value">{localized_total}</span>
      </div>
    </div>
    <p>{translate('Si tiene alguna consulta sobre esta factura, no dude en contactarnos.', language)}</p>
    <p>{translate('Atentamente,', language)}<br><em>{translate('Equipo de facturación de', language)} {brand_name}</em></p>
  </div>
  <div class="footer">
    <p>{translate('Este correo ha sido enviado automáticamente por', language)} {brand_name}. {translate('Por favor, no responda a este mensaje.', language)}</p>
  </div>
</div>
</body>
</html>"""


def _invoice_text_body(invoice_number: str, patient_name: str, total: str, currency: str, language: str = "es") -> str:
    """Plain text version of the invoice email."""
    brand_name = get_settings().APP_BRAND_NAME
    language = normalize_language(language)
    localized_total = format_currency(float(total), currency, language)
    return (
        f"{translate('Hola', language)} {patient_name},\n\n"
        f"{translate('Adjunto a este correo encontrará la factura', language)} {invoice_number} "
        f"{translate('correspondiente a una consulta médica reciente.', language)}\n\n"
        f"{translate('Número de factura', language)}: {invoice_number}\n"
        f"{translate('Importe total', language)}: {localized_total}\n\n"
        f"{translate('Si tiene alguna consulta sobre esta factura, no dude en contactarnos.', language)}\n\n"
        f"{translate('Atentamente,', language)}\n{translate('Equipo de facturación de', language)} {brand_name}\n\n"
        f"---\n{translate('Este correo ha sido enviado automáticamente por', language)} {brand_name}. {translate('Por favor, no responda a este mensaje.', language)}"
    )


def send_invoice_email(
    *,
    invoice_id: int,
    invoice_number: str,
    clinic_id: int,
    patient_email: str,
    patient_name: str,
    total: str,
    currency: str,
    pdf_bytes: bytes,
    # Clinic-specific config (None = use global defaults)
    clinic_token: Optional[str] = None,
    from_email: Optional[str] = None,
    from_name: Optional[str] = None,
    reply_to_email: Optional[str] = None,
    language: str = "es",
    patient_id: int | None = None,
    patient_email_hash: str | None = None,
) -> Optional[str]:
    """Send an invoice email via Postmark API.

    Args:
        invoice_id: Database ID of the invoice
        invoice_number: Human-readable invoice number (e.g., "F-2026-0001")
        clinic_id: Database ID of the clinic
        patient_email: Recipient email address
        patient_name: Patient name for greeting
        total: Formatted total amount (e.g., "45.00")
        currency: Currency code (e.g., "EUR")
        pdf_bytes: PDF file content
        clinic_token: Clinic's Postmark server token (None = use global)
        from_email: Sender email (None = use default)
        from_name: Sender name (None = use clinic name)
        reply_to_email: Reply-to address (None = use clinic email)

    Returns:
        Postmark MessageID if sent successfully, None if in dev mode or failed.
    """
    # Resolve token: clinic-specific > global
    token = (clinic_token or GLOBAL_POSTMARK_TOKEN).strip()
    if not token:
        logger.info(
            "DEV MODE: No Postmark token configured. Invoice %s would be sent to %s",
            invoice_number,
            patient_email,
        )
        return None

    # Resolve from_email and from_name
    sender_email = from_email or os.getenv("PLATFORM_BILLING_EMAIL") or DEFAULT_FROM_EMAIL
    sender_name = from_name or "Clínica - Facturación"
    sender = f"{sender_name} <{sender_email}>"

    # Reply-to
    reply_to = reply_to_email

    language = normalize_language(language)
    # Subject — neutral, RGPD-compliant
    subject = f"{translate('Factura', language)} {invoice_number} - {translate('Consulta médica', language)}"

    # PDF attachment
    pdf_name = f"{invoice_number}.pdf"
    pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")

    # Build payload
    payload = {
        "From": sender,
        "To": patient_email,
        "Subject": subject,
        "HtmlBody": _invoice_html_body(invoice_number, patient_name, total, currency, language),
        "TextBody": _invoice_text_body(invoice_number, patient_name, total, currency, language),
        "MessageStream": "outbound",
        "Metadata": {
            "clinic_id": str(clinic_id),
            "invoice_id": str(invoice_id),
            "invoice_number": invoice_number,
            "recipient_type": "patient" if patient_id is not None or patient_email_hash else "external",
            "patient_id": str(patient_id) if patient_id is not None else "",
            "patient_email_hash": patient_email_hash or "",
        },
        "Attachments": [
            {
                "Name": pdf_name,
                "Content": pdf_b64,
                "ContentType": "application/pdf",
            }
        ],
    }
    if reply_to:
        payload["ReplyTo"] = reply_to

    # Send via Postmark REST API
    try:
        with httpx.Client(timeout=15) as client:
            resp = client.post(
                "https://api.postmarkapp.com/email",
                json=payload,
                headers={
                    "X-Postmark-Server-Token": token,
                    "Content-Type": "application/json",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            message_id = data.get("MessageID", "")
            logger.info(
                "Invoice %s sent to %s via Postmark (MessageID: %s)",
                invoice_number,
                patient_email,
                message_id,
            )
            return message_id
    except httpx.HTTPStatusError as e:
        error_detail = e.response.text[:500] if e.response.content else str(e)
        logger.error(
            "Postmark API error for invoice %s: %s",
            invoice_number,
            error_detail,
        )
        raise RuntimeError(f"Postmark API error: {error_detail}") from e
    except Exception as e:
        logger.error(
            "Failed to send invoice %s via Postmark: %s",
            invoice_number,
            str(e),
        )
        raise RuntimeError(f"Failed to send email: {str(e)}") from e
