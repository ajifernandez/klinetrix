import os
import smtplib
import base64
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders

import httpx

from app.core.config import (
    DEFAULT_APP_BRAND_NAME,
    DEFAULT_PLATFORM_BILLING_EMAIL,
    DEFAULT_PLATFORM_INFO_EMAIL,
)
from app.core.localization import normalize_language, translate



def _patient_room_link(consultation) -> str:
    """Patient-facing video links are disabled; video consultations are internal-only."""
    return ""


class PostmarkEmailError(RuntimeError):
    def __init__(self, error_code: int, provider_status: int | None = None):
        super().__init__("Postmark rejected the email")
        self.provider_code = error_code
        self.provider_status = provider_status


class EmailService:
    """Unified email service supporting Postmark (primary), SMTP (Gmail, Brevo, etc.), SendGrid, and dev mode.

    Provider priority:
    1. Postmark (central infrastructure, configured by superadmin)
    2. SMTP (clinic-level, Gmail/Brevo/Mailtrap)
    3. SendGrid (legacy)
    4. Dev mode (prints to console)
    """

    def __init__(self):
        self.provider = os.getenv("EMAIL_PROVIDER", "dev").lower()
        self.from_email = (
            os.getenv("PLATFORM_INFO_EMAIL") or DEFAULT_PLATFORM_INFO_EMAIL
        ).strip()
        self.billing_from_email = (
            os.getenv("PLATFORM_BILLING_EMAIL")
            or os.getenv("SENDGRID_FROM_EMAIL")
            or DEFAULT_PLATFORM_BILLING_EMAIL
        ).strip()
        self.from_name = os.getenv("FROM_NAME", os.getenv("APP_BRAND_NAME", DEFAULT_APP_BRAND_NAME))

        # Postmark settings (central infrastructure)
        self.postmark_server_token = os.getenv("POSTMARK_SERVER_TOKEN", "")

        # SMTP settings (Gmail, Brevo, Mailtrap, etc.)
        self.smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com") or "smtp.gmail.com"
        smtp_port_str = os.getenv("SMTP_PORT", "587")
        self.smtp_port = int(smtp_port_str) if smtp_port_str else 587
        self.smtp_user = os.getenv("SMTP_USER", "") or ""
        self.smtp_password = os.getenv("SMTP_PASSWORD", "") or ""

        # SendGrid settings (legacy)
        self.sendgrid_api_key = os.getenv("SENDGRID_API_KEY", "")

    def _send_postmark(
        self,
        to_email: str,
        subject: str,
        html: str,
        pdf: bytes = None,
        sender_email: str | None = None,
        metadata: dict[str, str] | None = None,
    ):
        """Send email via Postmark API (central infrastructure)."""
        payload = {
            "From": f"{self.from_name} <{sender_email or self.from_email}>",
            "To": to_email,
            "Subject": subject,
            "HtmlBody": html,
            "MessageStream": "outbound",
            "Metadata": metadata or {"recipient_type": "account"},
        }
        if pdf:
            payload["Attachments"] = [
                {
                    "Name": f"{subject.split()[-1] if subject.split() else 'factura'}.pdf",
                    "Content": base64.b64encode(pdf).decode(),
                    "ContentType": "application/pdf",
                }
            ]

        response = httpx.post(
            "https://api.postmarkapp.com/email",
            json=payload,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "X-Postmark-Server-Token": self.postmark_server_token,
            },
            timeout=15,
        )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            try:
                result = response.json()
            except ValueError:
                raise exc
            if isinstance(result, dict) and result.get("ErrorCode"):
                raise PostmarkEmailError(
                    int(result["ErrorCode"]), response.status_code
                ) from exc
            raise exc
        result = response.json()
        if result.get("ErrorCode", 0):
            raise PostmarkEmailError(
                int(result["ErrorCode"]), response.status_code
            )
        return result.get("MessageID")

    def _send_smtp(
        self, to_email: str, subject: str, html: str, pdf: bytes = None, sender_email: str | None = None
    ):
        """Send email via SMTP (Gmail, Brevo, etc.)."""
        sender_email = sender_email or self.from_email
        msg = MIMEMultipart()
        msg["From"] = f"{self.from_name} <{sender_email}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(html, "html"))

        if pdf:
            part = MIMEBase("application", "pdf")
            part.set_payload(pdf)
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", "attachment", filename=f"{subject.split()[-1] if subject.split() else 'factura'}.pdf")
            msg.attach(part)

        with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
            server.starttls()
            server.login(self.smtp_user, self.smtp_password)
            server.sendmail(sender_email, to_email, msg.as_string())

    def _send_sendgrid(
        self, to_email: str, subject: str, html: str, pdf: bytes = None, sender_email: str | None = None
    ):
        """Send email via SendGrid API (legacy)."""
        from sendgrid import SendGridAPIClient
        from sendgrid.helpers.mail import Mail, Attachment, Disposition, FileContent, FileName, FileType

        msg = Mail(
            from_email=(sender_email or self.from_email, self.from_name),
            to_emails=to_email,
            subject=subject,
            html_content=html,
        )
        if pdf:
            msg.attachment = Attachment(
                FileContent(base64.b64encode(pdf).decode()),
                FileName(f"{subject.split()[-1] if subject.split() else 'factura'}.pdf"),
                FileType("application/pdf"),
                Disposition("attachment"),
            )
        SendGridAPIClient(self.sendgrid_api_key).send(msg)

    def _send(
        self,
        to_email: str,
        subject: str,
        html: str,
        pdf: bytes = None,
        sender_email: str | None = None,
        metadata: dict[str, str] | None = None,
    ):
        """Route to the configured provider."""
        sender_email = sender_email or self.from_email
        if self.provider == "postmark" and self.postmark_server_token:
            self._send_postmark(to_email, subject, html, pdf, sender_email=sender_email, metadata=metadata)
        elif self.provider == "smtp" and self.smtp_user and self.smtp_password:
            self._send_smtp(to_email, subject, html, pdf, sender_email=sender_email)
        elif self.provider == "sendgrid" and self.sendgrid_api_key:
            self._send_sendgrid(to_email, subject, html, pdf, sender_email=sender_email)
        else:
            if os.getenv("ENV", "development").lower() == "production":
                raise RuntimeError(f"Email provider '{self.provider}' is not configured; refusing development fallback.")
            # Fallback: try Postmark, then SendGrid, then dev mode
            if self.postmark_server_token:
                self._send_postmark(to_email, subject, html, pdf, sender_email=sender_email, metadata=metadata)
            elif self.sendgrid_api_key:
                self._send_sendgrid(to_email, subject, html, pdf, sender_email=sender_email)
            else:
                DevEmailService._print_dev(to_email, subject, html, pdf)

    def send_consultation_confirmation(self, to_email: str, full_name: str, consultation, clinic_name: str = "", language: str = "es", metadata: dict[str, str] | None = None):
        from app.services import email_templates as et

        scheduled_at = getattr(consultation, "scheduled_at", "")
        specialty = getattr(consultation, "specialty", "")
        room_url = _patient_room_link(consultation)
        cn = clinic_name or self.from_name
        language = normalize_language(language)
        html = et.consultation_confirmation(cn, full_name, specialty, str(scheduled_at), room_url, language=language)
        self._send(to_email, f"{translate('Consulta confirmada', language)} - {specialty}", html, metadata=metadata)
        return {"success": True}

    def send_demo_request_notification(self, to_email: str, name: str, clinic: str | None, email: str, phone: str | None, message: str | None):
        from html import escape

        rows = "".join(f"<tr><td><b>{k}</b></td><td>{escape(v or '-')}</td></tr>" for k, v in
                       [("Nombre", name), ("Clínica", clinic), ("Email", email), ("Teléfono", phone), ("Mensaje", message)])
        self._send(to_email, "Nueva solicitud de demo", f"<h3>Nueva solicitud de demo</h3><table>{rows}</table>")
        return {"success": True}

    def send_booking_verification(self, to_email: str, full_name: str, consultation, verify_url: str, clinic_name: str = "", language: str = "es", metadata: dict[str, str] | None = None):
        from app.services import email_templates as et

        cn = clinic_name or self.from_name
        language = normalize_language(language)
        html = et.booking_verification(cn, full_name, getattr(consultation, "specialty", ""), str(getattr(consultation, "scheduled_at", "")), verify_url, language=language)
        self._send(to_email, translate("Confirma tu cita", language), html, metadata=metadata)
        return {"success": True}

    def send_temporary_password_email(self, to_email: str, full_name: str, temporary_password: str, clinic_name: str = "", language: str = "es"):
        from app.services import email_templates as et

        cn = clinic_name or self.from_name
        language = normalize_language(language)
        html = et.temporary_password(cn, full_name, temporary_password, language=language)
        self._send(to_email, translate("Tu contraseña temporal", language), html)
        return {"success": True}

    def send_password_reset_email(self, to_email: str, full_name: str, reset_token: str, clinic_name: str = "", language: str = "es"):
        from app.services import email_templates as et

        from app.core.config import get_settings

        reset_url = f"{get_settings().PUBLIC_APP_URL}/reset-password?token={reset_token}"
        cn = clinic_name or self.from_name
        language = normalize_language(language)
        html = et.password_reset(cn, full_name, reset_url, language=language)
        self._send(to_email, translate("Restablecer contraseña", language), html)
        return {"success": True}

    def send_email_verification_email(self, to_email: str, full_name: str, verification_token: str, language: str = "es"):
        from app.services import email_templates as et

        from app.core.config import get_settings

        verification_url = f"{get_settings().PUBLIC_APP_URL}/verify-email?token={verification_token}"
        language = normalize_language(language)
        html = et.email_verification(self.from_name, full_name, verification_url, language=language)
        self._send(to_email, translate("Verifica tu correo", language), html)
        return {"success": True}

    def send_patient_invoice(self, to_email: str, full_name: str, clinic_name: str, number: str, total: float, pdf: bytes, language: str = "es", metadata: dict[str, str] | None = None):
        from app.services import email_templates as et

        language = normalize_language(language)
        html = et.patient_invoice(clinic_name, full_name, number, total, language=language)
        self._send(
            to_email,
            f"{translate('Factura', language)} {number} — {clinic_name}",
            html,
            pdf,
            sender_email=self.billing_from_email,
            metadata=metadata,
        )

    def send_clinic_invitation(self, to_email: str, clinic_name: str, inviter_name: str, role: str, invite_url: str, language: str = "es"):
        from app.services import email_templates as et

        language = normalize_language(language)
        html = et.clinic_invitation(clinic_name, inviter_name, role, invite_url, language=language)
        self._send(to_email, f"{translate('Invitación a la clínica', language)} {clinic_name}", html)

    def send_dunning_email(self, to_email: str, full_name: str, d: dict):
        from app.services import email_templates as et

        locked = d["stage"] == "locked"
        read_only = d["stage"] == "read_only"
        language = normalize_language(d.get("preferred_language"))
        subject_prefix = translate("Cuenta bloqueada" if locked else (
            "Acceso de solo lectura" if read_only else "Cobro fallido"
        ), language)
        subject = f"{subject_prefix} {d['invoice_number']}"
        cn = d.get("clinic_name", self.from_name)
        html = et.dunning(
            cn, full_name, d["invoice_number"], d["amount"], d["reason"], d["attempts"], locked,
            read_only=read_only, language=language,
        )
        self._send(to_email, subject, html, sender_email=self.billing_from_email)

    def send_portal_link(self, to_email: str, full_name: str, url: str, clinic_name: str, language: str = "es", metadata: dict[str, str] | None = None):
        from app.services import email_templates as et

        language = normalize_language(language)
        html = et.portal_link(clinic_name, full_name or "", url, language=language)
        self._send(to_email, translate("Tu acceso al portal del paciente", language), html, metadata=metadata)

    def send_welcome_email(self, to_email: str, full_name: str, clinic_name: str = "", language: str = "es"):
        from app.services import email_templates as et

        cn = clinic_name or self.from_name
        language = normalize_language(language)
        html = et.welcome(cn, full_name, language=language)
        self._send(to_email, translate("Bienvenido a {brand}", language).format(brand=self.from_name), html)
        return {"success": True}

    def send_reminder_24h(self, to_email: str, full_name: str, consultation, clinic_name: str = "", language: str = "es", metadata: dict[str, str] | None = None):
        from app.services import email_templates as et

        scheduled_at = getattr(consultation, "scheduled_at", "")
        specialty = getattr(consultation, "specialty", "")
        room_url = _patient_room_link(consultation)
        cn = clinic_name or self.from_name
        language = normalize_language(language)
        html = et.reminder_24h(cn, full_name, specialty, str(scheduled_at), room_url, language=language)
        subject = translate("Recordatorio: consulta mañana", language)
        self._send(to_email, subject, html, metadata=metadata)
        return {"success": True}

    def send_notification_update(
        self,
        to_email: str,
        full_name: str,
        clinic_name: str,
        subject: str,
        title: str,
        summary: str,
        details: list[tuple[str, str]],
        language: str = "es",
        metadata: dict[str, str] | None = None,
    ):
        from app.services import email_templates as et

        language = normalize_language(language)
        html = et.notification_update(clinic_name, full_name, title, summary, details, language=language)
        self._send(to_email, translate(subject, language), html, metadata=metadata)
        return {"success": True}

    def send_doctor_notification(
        self,
        to_email: str,
        doctor_name: str,
        patient_name: str,
        consultation,
        clinic_name: str = "",
        language: str = "es",
    ):
        from app.services import email_templates as et

        scheduled_at = getattr(consultation, "scheduled_at", "")
        specialty = getattr(consultation, "specialty", "consulta")
        language = normalize_language(language)
        html = et.doctor_notification(
            clinic_name or self.from_name,
            doctor_name,
            patient_name,
            specialty,
            str(scheduled_at),
            language=language,
        )
        self._send(to_email, translate("Nueva cita confirmada", language), html)
        return {"success": True}

    def send_invoice_email(self, to_email: str, full_name: str, invoice_data: dict):
        from app.services import email_templates as et

        cn = invoice_data.get("clinic_name", self.from_name)
        amount = float(invoice_data.get("amount", 0))
        pdf = invoice_data.get("pdf")
        language = normalize_language(invoice_data.get("preferred_language"))
        html = et.invoice_saaS(
            cn,
            full_name,
            invoice_data.get("invoice_number", ""),
            amount,
            pdf_attached=bool(pdf),
            language=language,
        )
        self._send(
            to_email,
            f"{translate('Factura', language)} {invoice_data.get('invoice_number', '')}",
            html,
            pdf=pdf,
            sender_email=self.billing_from_email,
        )
        return {"success": True}

    def send_trial_reminder_email(self, to_email: str, full_name: str, days_left: int, clinic_name: str = "", language: str = "es"):
        """Send trial reminder email based on days remaining.
        
        days_left: 4 (day 10), 2 (day 12), or 0 (day 14 — last day).
        """
        from app.services import email_templates as et

        cn = clinic_name or self.from_name
        language = normalize_language(language)
        if days_left <= 0:
            subject = f"⚠️ {translate('Tu prueba gratuita termina hoy', language)}"
        elif days_left == 2:
            subject = translate("Quedan 2 días en tu prueba", language)
        else:
            subject = translate("Tu prueba termina pronto", language)
        html = et.trial_reminder(cn, full_name, days_left, language=language)
        self._send(to_email, subject, html)
        return {"success": True}


# Dev email log stored in RedisStore (shared across replicas) with fallback to memory.
_DEV_EMAIL_LIST_KEY = "dev_emails"


# Dev mode — prints emails to stdout AND stores them in memory for the admin panel
class DevEmailService:
    @staticmethod
    def _print_dev(to_email: str, subject: str, html: str, pdf: bytes = None):
        """Print email to stdout for development and store in memory log."""
        entry = {
            "to": to_email,
            "subject": subject,
            "html": html,
            "has_attachment": pdf is not None,
            "attachment_size": len(pdf) if pdf else None,
            "sent_at": datetime.utcnow().isoformat(),
        }
        from app.services.redis_store import store

        store.append_to_list(_DEV_EMAIL_LIST_KEY, entry, max_len=500)
        print(f"\n--- DEV EMAIL ---")
        print(f"To: {to_email}")
        print(f"Subject: {subject}")
        if pdf:
            print(f"Attachment: PDF ({len(pdf)} bytes)")
        print(html[:200])
        print("--- END DEV EMAIL ---\n")

    @staticmethod
    def send_notification_update(
        to_email: str,
        full_name: str,
        clinic_name: str,
        subject: str,
        title: str,
        summary: str,
        details: list[tuple[str, str]],
        language: str = "es",
        metadata: dict[str, str] | None = None,
    ):
        language = normalize_language(language)
        DevEmailService._print_dev(to_email, translate(subject, language), f"{translate(title, language)}: {translate(summary, language)}")
        return {"success": True}

    @staticmethod
    def send_doctor_notification(
        to_email: str,
        doctor_name: str,
        patient_name: str,
        consultation,
        clinic_name: str = "",
        language: str = "es",
    ):
        language = normalize_language(language)
        DevEmailService._print_dev(
            to_email,
            translate("Nueva cita confirmada", language),
            f"{clinic_name}: {patient_name} · {consultation.scheduled_at}",
        )
        return {"success": True}

    @staticmethod
    def send_consultation_confirmation(to_email: str, full_name: str, consultation, clinic_name: str = "", language: str = "es", metadata: dict[str, str] | None = None):
        DevEmailService._print_dev(to_email, translate("Consulta confirmada", language), "")
        return {"success": True}

    @staticmethod
    def send_demo_request_notification(to_email, name, clinic, email, phone, message):
        DevEmailService._print_dev(to_email, "Nueva solicitud de demo", f"{name} <{email}> {clinic or ''}")
        return {"success": True}

    @staticmethod
    def send_booking_verification(to_email: str, full_name: str, consultation, verify_url: str, clinic_name: str = "", language: str = "es", metadata: dict[str, str] | None = None):
        DevEmailService._print_dev(to_email, translate("Confirma tu cita", language), f"Verify: {verify_url}")
        return {"success": True}

    @staticmethod
    def send_temporary_password_email(to_email: str, full_name: str, temporary_password: str, language: str = "es"):
        DevEmailService._print_dev(to_email, translate("Tu contraseña temporal", language), f"Password: {temporary_password}")
        return {"success": True}

    @staticmethod
    def send_password_reset_email(to_email: str, full_name: str, reset_token: str, language: str = "es"):
        DevEmailService._print_dev(to_email, translate("Restablecer contraseña", language), f"Token: {reset_token}")
        return {"success": True}

    @staticmethod
    def send_email_verification_email(to_email: str, full_name: str, verification_token: str, language: str = "es"):
        from app.core.config import get_settings

        url = f"{get_settings().PUBLIC_APP_URL}/verify-email?token={verification_token}"
        DevEmailService._print_dev(to_email, translate("Verifica tu correo", language), url)
        return {"success": True}

    @staticmethod
    def send_reminder_24h(to_email: str, full_name: str, consultation, clinic_name: str = "", language: str = "es", metadata: dict[str, str] | None = None):
        DevEmailService._print_dev(to_email, translate("Recordatorio: consulta mañana", language), "")
        return {"success": True}

    @staticmethod
    def send_patient_invoice(to_email: str, full_name: str, clinic_name: str, number: str, total: float, pdf: bytes, language: str = "es", metadata: dict[str, str] | None = None):
        DevEmailService._print_dev(to_email, f"{translate('Factura', language)} {number}", f"{clinic_name} · {total:.2f}", pdf)

    @staticmethod
    def send_dunning_email(to_email: str, full_name: str, d: dict):
        language = normalize_language(d.get("preferred_language"))
        DevEmailService._print_dev(to_email, translate("Cobro fallido", language), f"{translate('Factura', language)} {d['invoice_number']}")

    @staticmethod
    def send_invoice_email(to_email: str, full_name: str, invoice_data: dict):
        from app.services import email_templates as et

        invoice_number = invoice_data.get("invoice_number", "")
        amount = float(invoice_data.get("amount", 0))
        clinic_name = invoice_data.get("clinic_name", os.getenv("APP_BRAND_NAME", DEFAULT_APP_BRAND_NAME))
        pdf = invoice_data.get("pdf")
        language = normalize_language(invoice_data.get("preferred_language"))
        html = et.invoice_saaS(
            clinic_name,
            full_name,
            invoice_number,
            amount,
            pdf_attached=bool(pdf),
            language=language,
        )
        DevEmailService._print_dev(
            to_email,
            f"{translate('Factura', language)} {invoice_number}",
            html,
            pdf,
        )
        return {"success": True}

    @staticmethod
    def send_portal_link(to_email: str, full_name: str, url: str, clinic_name: str, language: str = "es", metadata: dict[str, str] | None = None):
        DevEmailService._print_dev(to_email, translate("Tu acceso al portal del paciente", language), url)

    @staticmethod
    def send_welcome_email(to_email: str, full_name: str, clinic_name: str = "", language: str = "es"):
        DevEmailService._print_dev(to_email, translate("Bienvenido a {brand}", language).format(brand=DEFAULT_APP_BRAND_NAME), "")
        return {"success": True}

    @staticmethod
    def send_clinic_invitation(to_email: str, clinic_name: str, inviter_name: str, role: str, invite_url: str, language: str = "es"):
        DevEmailService._print_dev(
            to_email,
            f"{translate('Invitación a la clínica', language)} {clinic_name}",
            f"{inviter_name} · {role} · {invite_url}",
        )
        return {"success": True}

    @staticmethod
    def send_trial_reminder_email(to_email: str, full_name: str, days_left: int, clinic_name: str = "", language: str = "es"):
        if days_left <= 0:
            DevEmailService._print_dev(to_email, f"[TRIAL] {translate('Tu prueba gratuita termina hoy', language)}", f"{full_name}: {translate('Tu prueba gratuita termina hoy', language)}")
        elif days_left == 2:
            DevEmailService._print_dev(to_email, f"[TRIAL] {translate('Quedan 2 días en tu prueba', language)}", f"{full_name}: {translate('Quedan 2 días en tu prueba', language)}")
        else:
            DevEmailService._print_dev(to_email, f"[TRIAL] {translate('Tu prueba termina pronto', language)}", f"{full_name}: {translate('Te escribimos para recordarte que quedan 4 días en tu prueba gratuita de {brand}.', language).format(brand=DEFAULT_APP_BRAND_NAME)}")
        return {"success": True}


def get_email_service():
    """Get appropriate email service based on EMAIL_PROVIDER env var.

    Providers:
    - 'postmark': Postmark API (central infrastructure, recommended)
    - 'smtp': SMTP genérico (Gmail, Brevo, Mailtrap, etc.)
    - 'sendgrid': SendGrid API (legacy)
    - 'dev' (default): Imprime en consola (modo desarrollo)
    """
    provider = os.getenv("EMAIL_PROVIDER", "dev").lower()
    production = os.getenv("ENV", "development").lower() == "production"

    if production:
        if not email_provider_ready():
            if provider == "postmark":
                raise RuntimeError("Postmark is selected but its server token or sender address is missing.")
            raise RuntimeError("A real, explicitly selected email provider is required in production.")
        return EmailService()

    if provider == "postmark":
        svc = EmailService()
        if svc.postmark_server_token:
            return svc
        print("WARNING: EMAIL_PROVIDER=postmark but POSTMARK_SERVER_TOKEN not set. Falling back to dev mode.")
        return DevEmailService()

    if provider == "smtp":
        svc = EmailService()
        if svc.smtp_user and svc.smtp_password:
            return svc
        print("WARNING: EMAIL_PROVIDER=smtp but SMTP_USER/SMTP_PASSWORD not set. Falling back to dev mode.")
        return DevEmailService()

    if provider == "sendgrid":
        svc = EmailService()
        if svc.sendgrid_api_key:
            return svc
        print("WARNING: EMAIL_PROVIDER=sendgrid but SENDGRID_API_KEY not set. Falling back to dev mode.")
        return DevEmailService()

    # Default: dev mode (or auto-detect if credentials exist)
    postmark_token = os.getenv("POSTMARK_SERVER_TOKEN", "")
    smtp_user = os.getenv("SMTP_USER", "")
    sendgrid_key = os.getenv("SENDGRID_API_KEY", "")
    if postmark_token:
        print("INFO: POSTMARK_SERVER_TOKEN detected, using Postmark provider.")
        return EmailService()
    if smtp_user:
        print("INFO: SMTP_USER detected, using SMTP provider.")
        return EmailService()
    if sendgrid_key:
        print("INFO: SENDGRID_API_KEY detected, using SendGrid provider.")
        return EmailService()
    return DevEmailService()


def email_provider_ready() -> bool:
    """Whether the explicitly selected provider has credentials and a sender configured."""
    provider = os.getenv("EMAIL_PROVIDER", "dev").lower()
    token = os.getenv("POSTMARK_SERVER_TOKEN", "").strip()
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    sendgrid = os.getenv("SENDGRID_API_KEY", "").strip()
    sender = os.getenv("SENDGRID_FROM_EMAIL", "").strip()
    info_sender = (os.getenv("PLATFORM_INFO_EMAIL") or DEFAULT_PLATFORM_INFO_EMAIL).strip()
    billing_sender = (
        os.getenv("PLATFORM_BILLING_EMAIL")
        or os.getenv("SENDGRID_FROM_EMAIL")
        or DEFAULT_PLATFORM_BILLING_EMAIL
    ).strip()
    placeholders = ("change_me", "your_", "example.", "yourdomain", "tuclinica.com")
    sender_configured = "@" in sender and not any(value in sender.lower() for value in placeholders)
    platform_senders_configured = all(
        "@" in value and not any(marker in value.lower() for marker in placeholders)
        for value in (info_sender, billing_sender)
    )
    postmark_configured = bool(token and not any(value in token.lower() for value in placeholders))
    if provider == "postmark":
        return postmark_configured and platform_senders_configured
    if provider == "smtp":
        return bool(smtp_user and smtp_password and sender_configured)
    if provider == "sendgrid":
        return bool(sendgrid and sender_configured)
    return False


def get_dev_email_log() -> list[dict]:
    """Return the log of dev emails (newest first)."""
    from app.services.redis_store import store

    return store.get_list(_DEV_EMAIL_LIST_KEY, max_count=100)


def clear_dev_email_log() -> int:
    """Clear the dev email log. Returns count of cleared entries."""
    from app.services.redis_store import store

    return store.clear_list(_DEV_EMAIL_LIST_KEY)
