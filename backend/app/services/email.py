import os
import smtplib
import base64
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders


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
        self.from_email = os.getenv("SENDGRID_FROM_EMAIL", "noreply@tuclinica.com")
        self.from_name = os.getenv("FROM_NAME", "Tu Clínica Médica")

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

    def _send_postmark(self, to_email: str, subject: str, html: str, pdf: bytes = None):
        """Send email via Postmark API (central infrastructure)."""
        import postmark

        payload = {
            "sender": f"{self.from_name} <{self.from_email}>",
            "to": to_email,
            "subject": subject,
            "html_body": html,
        }
        if pdf:
            payload["attachments"] = [{
                "name": f"{subject.split()[-1] if subject.split() else 'factura'}.pdf",
                "content": base64.b64encode(pdf).decode(),
                "contentType": "application/pdf",
            }]

        client = postmark.ServerClient(self.postmark_server_token)
        client.outbound.send(payload)

    def _send_smtp(self, to_email: str, subject: str, html: str, pdf: bytes = None):
        """Send email via SMTP (Gmail, Brevo, etc.)."""
        msg = MIMEMultipart()
        msg["From"] = f"{self.from_name} <{self.from_email}>"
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
            server.sendmail(self.from_email, to_email, msg.as_string())

    def _send_sendgrid(self, to_email: str, subject: str, html: str, pdf: bytes = None):
        """Send email via SendGrid API (legacy)."""
        from sendgrid import SendGridAPIClient
        from sendgrid.helpers.mail import Mail, Attachment, Disposition, FileContent, FileName, FileType

        msg = Mail(from_email=(self.from_email, self.from_name), to_emails=to_email, subject=subject, html_content=html)
        if pdf:
            msg.attachment = Attachment(
                FileContent(base64.b64encode(pdf).decode()),
                FileName(f"{subject.split()[-1] if subject.split() else 'factura'}.pdf"),
                FileType("application/pdf"),
                Disposition("attachment"),
            )
        SendGridAPIClient(self.sendgrid_api_key).send(msg)

    def _send(self, to_email: str, subject: str, html: str, pdf: bytes = None):
        """Route to the configured provider."""
        if self.provider == "postmark" and self.postmark_server_token:
            self._send_postmark(to_email, subject, html, pdf)
        elif self.provider == "smtp" and self.smtp_user and self.smtp_password:
            self._send_smtp(to_email, subject, html, pdf)
        elif self.provider == "sendgrid" and self.sendgrid_api_key:
            self._send_sendgrid(to_email, subject, html, pdf)
        else:
            # Fallback: try Postmark, then SendGrid, then dev mode
            if self.postmark_server_token:
                self._send_postmark(to_email, subject, html, pdf)
            elif self.sendgrid_api_key:
                self._send_sendgrid(to_email, subject, html, pdf)
            else:
                DevEmailService._print_dev(to_email, subject, html, pdf)

    def send_consultation_confirmation(self, to_email: str, full_name: str, consultation):
        scheduled_at = getattr(consultation, "scheduled_at", "")
        specialty = getattr(consultation, "specialty", "")
        room_url = getattr(consultation, "jitsi_room_url", "")
        html = f"<p>Hola {full_name},</p><p>Tu consulta ha sido confirmada.</p>"
        html += f"<p>Especialidad: {specialty}<br/>Fecha/Hora: {scheduled_at}</p>"
        if room_url:
            html += f"<p>Enlace de la sala: <a href='{room_url}'>{room_url}</a></p>"
        html += f"<p>{self.from_name}</p>"
        self._send(to_email, f"Consulta confirmada - {specialty}", html)
        return {"success": True}

    def send_temporary_password_email(self, to_email: str, full_name: str, temporary_password: str):
        html = f"<p>Hola {full_name},</p><p>Tu contraseña temporal es: <b>{temporary_password}</b></p>"
        html += f"<p>Inicia sesión y cámbiala inmediatamente.</p><p>{self.from_name}</p>"
        self._send(to_email, "Tu contraseña temporal", html)
        return {"success": True}

    def send_password_reset_email(self, to_email: str, full_name: str, reset_token: str):
        reset_url = f"https://tuclinica.com/reset-password?token={reset_token}"
        html = f"<p>Hola {full_name},</p><p>Haz clic <a href='{reset_url}'>aquí</a> para restablecer tu contraseña.</p>"
        html += f"<p>El enlace expira en 1 hora.</p><p>{self.from_name}</p>"
        self._send(to_email, "Restablecer contraseña", html)
        return {"success": True}

    def send_patient_invoice(self, to_email: str, full_name: str, clinic_name: str, number: str, total: float, pdf: bytes):
        html = f"<p>Hola {full_name},</p><p>Adjuntamos tu factura {number} por {total:.2f} €.</p><p>{clinic_name}</p>"
        self._send(to_email, f"Factura {number} de {clinic_name}", html, pdf)

    def send_dunning_email(self, to_email: str, full_name: str, d: dict):
        locked = d["stage"] == "locked"
        subject = ("Cuenta bloqueada por impago" if locked else "No hemos podido cobrar tu factura") + f" {d['invoice_number']}"
        html = f"<p>Hola {full_name},</p><p>No hemos podido cobrar la factura {d['invoice_number']} ({d['amount']:.2f} €): {d['reason']}.</p>"
        if locked:
            html += "<p><b>Tu cuenta ha sido bloqueada.</b> Actualiza tu tarjeta en Suscripción para reactivarla.</p>"
        else:
            html += f"<p>Intento {d['attempts']}. Volveremos a intentarlo mañana.</p>"
        self._send(to_email, subject, html)

    def send_portal_link(self, to_email: str, full_name: str, url: str, clinic_name: str):
        html = f"<p>Hola {full_name or ''},</p><p>Entra a tu portal: <a href='{url}'>Acceder</a>.</p>"
        html += "<p>El enlace caduca en 15 minutos y solo funciona una vez.</p><p>{clinic_name}</p>"
        self._send(to_email, f"Tu acceso al portal de {clinic_name}", html)

    def send_welcome_email(self, to_email: str, full_name: str):
        html = f"<p>Hola {full_name},</p><p>Bienvenido a {self.from_name}.</p>"
        html += f"<p>Accede a tu dashboard: <a href='https://tuclinica.com/dashboard'>Entrar</a></p>"
        self._send(to_email, "Bienvenido", html)
        return {"success": True}

    def send_reminder_24h(self, to_email: str, full_name: str, consultation):
        scheduled_at = getattr(consultation, "scheduled_at", "")
        specialty = getattr(consultation, "specialty", "")
        room_url = getattr(consultation, "jitsi_room_url", "")
        html = f"<p>Hola {full_name},</p><p>Recordatorio: tu consulta de {specialty} es mañana.</p>"
        html += f"<p>Fecha/Hora: {scheduled_at}</p>"
        if room_url:
            html += f"<p>Enlace de la sala: <a href='{room_url}'>{room_url}</a></p>"
        html += f"<p>{self.from_name}</p>"
        self._send(to_email, f"Recordatorio: consulta de {specialty}", html)
        return {"success": True}

    def send_invoice_email(self, to_email: str, full_name: str, invoice_data: dict):
        html = f"<p>Hola {full_name},</p><p>Tu factura ha sido generada.</p>"
        html += f"<p>Número: {invoice_data.get('invoice_number', '')}<br/>Importe: {invoice_data.get('amount', '')}€</p>"
        html += f"<p>{self.from_name}</p>"
        self._send(to_email, f"Factura {invoice_data.get('invoice_number', '')}", html)
        return {"success": True}

    def send_trial_reminder_email(self, to_email: str, full_name: str, days_left: int):
        """Send trial reminder email based on days remaining.
        
        days_left: 4 (day 10), 2 (day 12), or 0 (day 14 — last day).
        """
        if days_left <= 0:
            subject = "⚠️ Tu prueba de Telemed termina hoy"
            html = f"<p>Hola {full_name},</p>"
            html += "<p><b>Hoy es el último día de tu prueba gratuita.</b></p>"
            html += "<p>Para no perder el acceso a tu clínica, añade una tarjeta de pago en menos de 7 días.</p>"
            html += "<p><a href='https://tuclinica.com/admin/subscription' style='background:#2563eb;color:#fff;padding:10px 20px;text-decoration:none;border-radius:6px;display:inline-block;'>Añadir tarjeta y continuar</a></p>"
            html += "<p>Tras la prueba, tienes 7 días de gracia antes de que la cuenta se suspenda.</p>"
        elif days_left == 2:
            subject = "Quedan 2 días en tu prueba de Telemed"
            html = f"<p>Hola {full_name},</p>"
            html += "<p><b>Quedan solo 2 días</b> en tu prueba gratuita de Telemed.</p>"
            html += "<p>Si estás satisfecho con la plataforma, añade tu tarjeta para continuar sin interrupciones.</p>"
            html += "<p><a href='https://tuclinica.com/admin/subscription' style='background:#2563eb;color:#fff;padding:10px 20px;text-decoration:none;border-radius:6px;display:inline-block;'>Configurar pago</a></p>"
        else:  # days_left == 4
            subject = "Tu prueba de Telemed termina pronto"
            html = f"<p>Hola {full_name},</p>"
            html += "<p>Te escribimos para recordarte que <b>quedan 4 días</b> en tu prueba gratuita.</p>"
            html += "<p>Aprovecha para explorar todas las funciones: agenda, historia clínica, recetas electrónicas y videoconsultas.</p>"
            html += "<p>Cuando estés listo, añade una tarjeta para pasar a un plan de pago.</p>"
        html += f"<p>Saludos,<br/>El equipo de {self.from_name}</p>"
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
    def send_consultation_confirmation(to_email: str, full_name: str, consultation):
        DevEmailService._print_dev(to_email, "Consulta confirmada", "")
        return {"success": True}

    @staticmethod
    def send_temporary_password_email(to_email: str, full_name: str, temporary_password: str):
        DevEmailService._print_dev(to_email, "Contraseña temporal", f"Password: {temporary_password}")
        return {"success": True}

    @staticmethod
    def send_password_reset_email(to_email: str, full_name: str, reset_token: str):
        DevEmailService._print_dev(to_email, "Restablecer contraseña", f"Token: {reset_token}")
        return {"success": True}

    @staticmethod
    def send_reminder_24h(to_email: str, full_name: str, consultation):
        DevEmailService._print_dev(to_email, "Recordatorio 24h", "")
        return {"success": True}

    @staticmethod
    def send_patient_invoice(to_email: str, full_name: str, clinic_name: str, number: str, total: float, pdf: bytes):
        DevEmailService._print_dev(to_email, f"Factura {number}", f"{clinic_name} · {total:.2f} €", pdf)

    @staticmethod
    def send_dunning_email(to_email: str, full_name: str, d: dict):
        DevEmailService._print_dev(to_email, "Recordatorio de pago", f"Factura {d['invoice_number']}")

    @staticmethod
    def send_portal_link(to_email: str, full_name: str, url: str, clinic_name: str):
        DevEmailService._print_dev(to_email, "Portal de paciente", f"{clinic_name}: {url}")

    @staticmethod
    def send_welcome_email(to_email: str, full_name: str):
        DevEmailService._print_dev(to_email, "Bienvenido", "")
        return {"success": True}

    @staticmethod
    def send_invoice_email(to_email: str, full_name: str, invoice_data: dict):
        DevEmailService._print_dev(to_email, "Factura", str(invoice_data))
        return {"success": True}

    @staticmethod
    def send_trial_reminder_email(to_email: str, full_name: str, days_left: int):
        if days_left <= 0:
            DevEmailService._print_dev(to_email, "[TRIAL] Último día", f"{full_name}: prueba termina hoy")
        elif days_left == 2:
            DevEmailService._print_dev(to_email, "[TRIAL] 2 días restantes", f"{full_name}: quedan 2 días")
        else:
            DevEmailService._print_dev(to_email, "[TRIAL] 4 días restantes", f"{full_name}: quedan 4 días")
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


def get_dev_email_log() -> list[dict]:
    """Return the log of dev emails (newest first)."""
    from app.services.redis_store import store

    return store.get_list(_DEV_EMAIL_LIST_KEY, max_count=100)


def clear_dev_email_log() -> int:
    """Clear the dev email log. Returns count of cleared entries."""
    from app.services.redis_store import store

    return store.clear_list(_DEV_EMAIL_LIST_KEY)
