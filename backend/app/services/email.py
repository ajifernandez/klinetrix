import os

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail


class EmailService:
    def __init__(self):
        self.api_key = os.getenv("SENDGRID_API_KEY")
        self.from_email = os.getenv("SENDGRID_FROM_EMAIL", "noreply@tuclinica.com")
        self.from_name = os.getenv("FROM_NAME", "Tu Clínica Médica")

    def send_consultation_confirmation(self, to_email: str, full_name: str, consultation):
        message = Mail(from_email=(self.from_email, self.from_name), to_emails=to_email)
        message.template_id = "d-consultation-confirmation-template"
        message.dynamic_template_data = {
            "full_name": full_name,
            "scheduled_at": getattr(consultation, "scheduled_at", None),
            "specialty": getattr(consultation, "specialty", ""),
            "jitsi_room_url": getattr(consultation, "jitsi_room_url", ""),
            "support_email": "soporte@tuclinica.com",
        }

        try:
            sg = SendGridAPIClient(self.api_key)
            response = sg.send(message)
            return {"success": True, "status_code": response.status_code}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_temporary_password_email(
        self, to_email: str, full_name: str, temporary_password: str
    ):
        """Send temporary password email to new medical professional"""
        message = Mail(from_email=(self.from_email, self.from_name), to_emails=to_email)

        message.template_id = (
            "d-temp-password-template"  # TODO: Create template in SendGrid
        )

        message.dynamic_template_data = {
            "full_name": full_name,
            "temporary_password": temporary_password,
            "login_url": "https://tuclinica.com/login",
            "support_email": "soporte@tuclinica.com",
        }

        try:
            sg = SendGridAPIClient(self.api_key)
            response = sg.send(message)
            return {"success": True, "status_code": response.status_code}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_password_reset_email(
        self, to_email: str, full_name: str, reset_token: str
    ):
        """Send password reset email"""
        message = Mail(from_email=(self.from_email, self.from_name), to_emails=to_email)

        message.template_id = (
            "d-password-reset-template"  # TODO: Create template in SendGrid
        )

        reset_url = f"https://tuclinica.com/reset-password?token={reset_token}"

        message.dynamic_template_data = {
            "full_name": full_name,
            "reset_url": reset_url,
            "support_email": "soporte@tuclinica.com",
        }

        try:
            sg = SendGridAPIClient(self.api_key)
            response = sg.send(message)
            return {"success": True, "status_code": response.status_code}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_patient_invoice(self, to_email: str, full_name: str, clinic_name: str, number: str, total: float, pdf: bytes):
        import base64

        from sendgrid.helpers.mail import Attachment, Disposition, FileContent, FileName, FileType

        msg = Mail(from_email=(self.from_email, clinic_name or self.from_name), to_emails=to_email,
                   subject=f"Factura {number} de {clinic_name}",
                   html_content=f"<p>Hola {full_name},</p><p>Adjuntamos tu factura {number} por {total:.2f} €.</p><p>{clinic_name}</p>")
        msg.attachment = Attachment(FileContent(base64.b64encode(pdf).decode()), FileName(f"{number}.pdf"), FileType("application/pdf"), Disposition("attachment"))
        SendGridAPIClient(self.api_key).send(msg)

    def send_dunning_email(self, to_email: str, full_name: str, d: dict):
        locked = d["stage"] == "locked"
        subject = ("Cuenta bloqueada por impago" if locked else "No hemos podido cobrar tu factura") + f" {d['invoice_number']}"
        body = (f"<p>Hola {full_name},</p><p>No hemos podido cobrar la factura {d['invoice_number']} ({d['amount']:.2f} €): {d['reason']}.</p>"
                + ("<p><b>Tu cuenta ha sido bloqueada.</b> Entra con un administrador, actualiza la tarjeta en Suscripción y paga la factura para reactivarla.</p>"
                   if locked else f"<p>Es el intento {d['attempts']}. Volveremos a intentarlo mañana; puedes actualizar tu tarjeta en Suscripción para evitar el bloqueo.</p>"))
        SendGridAPIClient(self.api_key).send(Mail(from_email=(self.from_email, self.from_name), to_emails=to_email, subject=subject, html_content=body))

    def send_portal_link(self, to_email: str, full_name: str, url: str, clinic_name: str):
        message = Mail(from_email=(self.from_email, self.from_name), to_emails=to_email,
                       subject=f"Tu acceso al portal de {clinic_name}",
                       html_content=f"<p>Hola {full_name or ''},</p><p>Entra a tu portal de paciente pulsando <a href='{url}'>aquí</a>. "
                                    f"El enlace caduca en 15 minutos y solo funciona una vez.</p><p>{clinic_name}</p>")
        SendGridAPIClient(self.api_key).send(message)

    def send_welcome_email(self, to_email: str, full_name: str):
        """Send welcome email after successful registration"""
        message = Mail(from_email=(self.from_email, self.from_name), to_emails=to_email)

        message.template_id = "d-welcome-template"  # TODO: Create template in SendGrid

        message.dynamic_template_data = {
            "full_name": full_name,
            "dashboard_url": "https://tuclinica.com/dashboard",
            "support_email": "soporte@tuclinica.com",
        }

        try:
            sg = SendGridAPIClient(self.api_key)
            response = sg.send(message)
            return {"success": True, "status_code": response.status_code}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_reminder_24h(self, to_email: str, full_name: str, consultation):
        """Send 24h reminder email before consultation"""
        message = Mail(from_email=(self.from_email, self.from_name), to_emails=to_email)
        message.template_id = "d-consultation-reminder-template"

        message.dynamic_template_data = {
            "full_name": full_name,
            "scheduled_at": getattr(consultation, "scheduled_at", None),
            "specialty": getattr(consultation, "specialty", ""),
            "jitsi_room_url": getattr(consultation, "jitsi_room_url", ""),
            "support_email": "soporte@tuclinica.com",
            "reminder_type": "24h",
        }

        try:
            sg = SendGridAPIClient(self.api_key)
            response = sg.send(message)
            return {"success": True, "status_code": response.status_code}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_invoice_email(self, to_email: str, full_name: str, invoice_data: dict):
        """Send invoice email after payment"""
        message = Mail(from_email=(self.from_email, self.from_name), to_emails=to_email)
        message.template_id = "d-invoice-template"

        message.dynamic_template_data = {
            "full_name": full_name,
            "invoice_number": invoice_data.get("invoice_number", ""),
            "amount": invoice_data.get("amount", ""),
            "date": invoice_data.get("date", ""),
            "support_email": "soporte@tuclinica.com",
        }

        try:
            sg = SendGridAPIClient(self.api_key)
            response = sg.send(message)
            return {"success": True, "status_code": response.status_code}
        except Exception as e:
            return {"success": False, "error": str(e)}


# Email templates for development (when SendGrid is not configured)
class DevEmailService:
    @staticmethod
    def send_consultation_confirmation(to_email: str, full_name: str, consultation):
        body = DevEmailService.get_consultation_confirmation_template(full_name, consultation)
        print("\n--- DEV EMAIL (consultation confirmation) ---")
        print(f"To: {to_email}")
        print(body)
        print("--- END DEV EMAIL ---\n")

    @staticmethod
    def get_temporary_password_template(full_name: str, temporary_password: str) -> str:
        return f"""
        Hola {full_name},

        Bienvenido a Tu Clínica Médica. Tu cuenta ha sido creada exitosamente.

        Tu contraseña temporal es: {temporary_password}

        Por favor, inicia sesión y cambia tu contraseña inmediatamente por seguridad.

        URL de acceso: https://tuclinica.com/login

        Esta contraseña temporal expirará en 24 horas.

        Si tienes alguna pregunta, contacta a soporte@tuclinica.com

        Saludos,
        El equipo de Tu Clínica Médica
        """

    @staticmethod
    def get_consultation_confirmation_template(full_name: str, consultation) -> str:
        scheduled_at = getattr(consultation, "scheduled_at", None)
        specialty = getattr(consultation, "specialty", "")
        room_url = getattr(consultation, "jitsi_room_url", "")

        return f"""
        Hola {full_name},

        Tu videoconsulta ha sido confirmada.

        Especialidad: {specialty}
        Fecha/Hora: {scheduled_at}

        Enlace de la sala (Jitsi):
        {room_url}

        Saludos,
        El equipo de Tu Clínica Médica
        """

    @staticmethod
    def get_password_reset_template(full_name: str, reset_url: str) -> str:
        return f"""
        Hola {full_name},

        Has solicitado restablecer tu contraseña.

        Haz clic en el siguiente enlace para crear una nueva contraseña:
        {reset_url}

        Este enlace expirará en 1 hora por seguridad.

        Si no solicitaste restablecer tu contraseña, ignora este correo.

        Si tienes alguna pregunta, contacta a soporte@tuclinica.com

        Saludos,
        El equipo de Tu Clínica Médica
        """

    @staticmethod
    def send_reminder_24h(to_email: str, full_name: str, consultation):
        """Dev mode: print reminder email"""
        scheduled_at = getattr(consultation, "scheduled_at", None)
        specialty = getattr(consultation, "specialty", "")
        room_url = getattr(consultation, "jitsi_room_url", "")

        body = f"""
        Hola {full_name},

        Recordatorio: Tu videoconsulta de {specialty} es mañana.

        Fecha/Hora: {scheduled_at}
        Enlace de la sala (Jitsi): {room_url}

        Saludos,
        El equipo de Tu Clínica Médica
        """
        print("\n--- DEV EMAIL (24h reminder) ---")
        print(f"To: {to_email}")
        print(body)
        print("--- END DEV EMAIL ---\n")

    @staticmethod
    def send_patient_invoice(to_email: str, full_name: str, clinic_name: str, number: str, total: float, pdf: bytes):
        print("\n--- DEV EMAIL (patient invoice) ---")
        print(f"To: {to_email} · {clinic_name} · factura {number} · {total:.2f} € · PDF {len(pdf)} bytes")
        print("--- END DEV EMAIL ---\n")

    @staticmethod
    def send_dunning_email(to_email: str, full_name: str, d: dict):
        print("\n--- DEV EMAIL (dunning) ---")
        print(f"To: {to_email} · {d['stage']} · factura {d['invoice_number']} · intento {d['attempts']} · {d['reason']}")
        print("--- END DEV EMAIL ---\n")

    @staticmethod
    def send_portal_link(to_email: str, full_name: str, url: str, clinic_name: str):
        print("\n--- DEV EMAIL (portal link) ---")
        print(f"To: {to_email}\n{clinic_name}: {url}")
        print("--- END DEV EMAIL ---\n")

    @staticmethod
    def send_invoice_email(to_email: str, full_name: str, invoice_data: dict):
        """Dev mode: print invoice email"""
        body = f"""
        Hola {full_name},

        Tu factura ha sido generada.

        Número: {invoice_data.get('invoice_number', '')}
        Importe: {invoice_data.get('amount', '')}€
        Fecha: {invoice_data.get('date', '')}

        Saludos,
        El equipo de Tu Clínica Médica
        """
        print("\n--- DEV EMAIL (invoice) ---")
        print(f"To: {to_email}")
        print(body)
        print("--- END DEV EMAIL ---\n")


def get_email_service():
    """Get appropriate email service based on configuration"""
    if os.getenv("SENDGRID_API_KEY"):
        return EmailService()
    else:
        return DevEmailService()
