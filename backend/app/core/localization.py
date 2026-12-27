"""Shared, deliberately small language helpers for patient-facing output."""

from datetime import date, datetime
from decimal import Decimal


_ENGLISH = {
    "Hola": "Hello",
    "Consulta confirmada": "Appointment confirmed",
    "Tu cita ha sido confirmada. Aquí tienes los detalles:": "Your appointment has been confirmed. Here are the details:",
    "Especialidad": "Specialty",
    "Motivo de consulta": "Reason for consultation",
    "Antecedentes": "Background",
    "Valoración": "Assessment",
    "Plan de tratamiento": "Treatment plan",
    "Alergias": "Allergies",
    "Medicación": "Medication",
    "Historia Clínica Completa": "Complete clinical record",
    "Historia por Motivo": "Clinical record for reason",
    "Notas Clínicas": "Clinical notes",
    "Sin notas clínicas.": "No clinical notes.",
    "notas": "notes",
    "Detalles de la Consulta": "Appointment details",
    "Diagnóstico y Tratamiento": "Diagnosis and treatment",
    "Diagnóstico": "Diagnosis",
    "Tratamiento": "Treatment",
    "Seguimiento": "Follow-up",
    "Requiere seguimiento": "Follow-up required",
    "Notas de seguimiento": "Follow-up notes",
    "Informe de Consulta Médica": "Medical consultation report",
    "Médico": "Practitioner",
    "Email:": "Email:",
    "Registro:": "Registered:",
    "Teléfono secundario:": "Secondary phone:",
    "Sí": "Yes",
    "Clínica": "Clinic",
    "Teléfono": "Phone",
    "Generado el": "Generated on",
    "Nº colegiado:": "Professional licence:",
    "Paciente:": "Patient:",
    "Facturado a": "Billed to",
    "Paciente asegurado:": "Insured patient:",
    "Pagada el": "Paid on",
    "Concepto": "Description",
    "Cant.": "Qty",
    "vence": "due",
    "ANULADA": "VOID",
    "Servicios sanitarios. Operación exenta de IVA según art. 20.Uno.3º LIVA cuando el IVA indicado es 0%. Huella:": "Healthcare services. VAT-exempt under Article 20.One.3 of the Spanish VAT Act when VAT is 0%. Record hash:",
    "Fecha y hora": "Date and time",
    "Si necesitas cancelar o reprogramar, contacta con tu clínica lo antes posible.": "If you need to cancel or reschedule, contact your clinic as soon as possible.",
    "Nueva cita confirmada": "New appointment confirmed",
    "Se ha confirmado una nueva cita en tu agenda.": "A new appointment has been confirmed in your schedule.",
    "Tu cita ha sido cancelada": "Your appointment has been cancelled",
    "Cita cancelada": "Appointment cancelled",
    "La clínica ha cancelado la cita indicada.": "The clinic cancelled the appointment shown below.",
    "Tu cita ha sido reprogramada": "Your appointment has been rescheduled",
    "Cambio en tu cita": "Appointment update",
    "La clínica ha actualizado los detalles de tu cita.": "The clinic has updated your appointment details.",
    "Fecha anterior": "Previous date",
    "Nueva fecha": "New date",
    "Profesional anterior": "Previous practitioner",
    "Nuevo profesional": "New practitioner",
    "Paciente": "Patient",
    "Confirma tu cita": "Confirm your appointment",
    "Hemos recibido tu solicitud de cita. Para reservarla, confírmala con el botón de abajo:": "We received your appointment request. Confirm it using the button below to reserve the time:",
    "Confirmar mi cita": "Confirm my appointment",
    "Si no la confirmas en {minutes} minutos, la reserva se libera. Si no la has pedido tú, ignora este email.": "If you do not confirm within {minutes} minutes, the slot will be released. If you did not request it, ignore this email.",
    "Tu contraseña temporal": "Your temporary password",
    "Se ha creado tu cuenta en {clinic}. Tu contraseña temporal es:": "Your account at {clinic} has been created. Your temporary password is:",
    "Iniciar sesión": "Sign in",
    "Importante: cambia esta contraseña inmediatamente tras el primer acceso.": "Important: change this password immediately after your first sign-in.",
    "Restablecer contraseña": "Reset your password",
    "Verifica tu correo": "Verify your email",
    "Verificar correo": "Verify email",
    "Confirma esta dirección para activar tu cuenta en {clinic}.": "Confirm this address to activate your account at {clinic}.",
    "El enlace expira en 24 horas. Si no has creado esta cuenta, ignora este correo.": "This link expires in 24 hours. If you did not create this account, ignore this email.",
    "Has solicitado restablecer tu contraseña en {clinic}. Haz clic en el botón de abajo para elegir una nueva:": "You requested a password reset for {clinic}. Click the button below to choose a new password:",
    "El enlace expira en 1 hora. Si no has solicitado este cambio, ignora este email.": "This link expires in 1 hour. If you did not request this change, ignore this email.",
    "Factura {invoice_number}": "Invoice {invoice_number}",
    "Adjuntamos tu factura de {clinic}:": "Your invoice from {clinic} is attached:",
    "Número de factura": "Invoice number",
    "Adjunto a este correo encontrará la factura": "Attached is your invoice",
    "correspondiente a una consulta médica reciente.": "for a recent medical consultation.",
    "Importe total": "Total amount",
    "Atentamente,": "Kind regards,",
    "Equipo de facturación de": "Billing team at",
    "Este correo ha sido enviado automáticamente por": "This email was sent automatically by",
    "Por favor, no responda a este mensaje.": "Please do not reply to this message.",
    "Consulta médica": "Medical consultation",
    "Importe": "Amount",
    "El PDF de la factura está adjunto a este email.": "The invoice PDF is attached to this email.",
    "Factura": "Invoice",
    "Motivo": "Reason",
    "Cuenta bloqueada": "Account suspended",
    "Acceso de solo lectura": "Read-only access",
    "Cobro fallido": "Payment failed",
    "Tu clínica ha quedado bloqueada tras cuatro intentos de cobro fallidos. Regulariza la factura para solicitar la reactivación.": "Your clinic account was suspended after four failed payment attempts. Pay the invoice to request reactivation.",
    "Actualizar método de pago": "Update payment method",
    "El acceso de la clínica está limitado por una factura impagada bajo la política de cobros anterior. Actualiza el método de pago y regulariza la factura.": "Clinic access is limited because an invoice remains unpaid under the previous collections policy. Update the payment method and settle the invoice.",
    "Regularizar el pago": "Settle payment",
    "No hemos podido cobrar tu factura. Intento {attempts}. Volveremos a intentarlo pronto.": "We could not collect your invoice. Attempt {attempts}. We will try again soon.",
    "Actualizar tarjeta": "Update card",
    "Tu acceso al portal del paciente": "Your patient portal access",
    "Hola,": "Hello,",
    "Has solicitado un enlace para consultar la información disponible en las clínicas que ofrecen el portal:": "You requested a link to view information available from clinics that offer the patient portal:",
    "Acceder al portal": "Open patient portal",
    "El enlace caduca en 30 minutos y solo funciona una vez por razones de seguridad.": "For security, this link expires in 30 minutes and can only be used once.",
    "Bienvenido a {brand}": "Welcome to {brand}",
    "Tu cuenta en {clinic} está lista. Con {brand} podrás:": "Your account at {clinic} is ready. With {brand} you can:",
    "Gestionar la agenda y citas de tu clínica": "Manage your clinic schedule and appointments",
    "Llevar la historia clínica electrónica": "Manage electronic clinical records",
    "Facturar y gestionar pagos": "Issue invoices and manage payments",
    "Ir al dashboard": "Go to dashboard",
    "Si necesitas ayuda, consulta nuestra guía de inicio.": "If you need help, see our getting started guide.",
    "Recordatorio: consulta mañana": "Reminder: appointment tomorrow",
    "Te recordamos que tienes una cita programada para mañana:": "This is a reminder that you have an appointment scheduled for tomorrow:",
    "Si necesitas cancelar o reprogramar, contacta con tu clínica.": "If you need to cancel or reschedule, contact your clinic.",
    "Factura de suscripción": "Subscription invoice",
    "Se ha generado tu factura de suscripción a {brand}:": "Your subscription invoice for {brand} is ready:",
    "Suscripción": "Subscription",
    "Puedes consultar y descargar la factura desde Facturación en tu cuenta de {brand}.": "You can view and download the invoice from Billing in your {brand} account.",
    "Tu prueba gratuita termina hoy": "Your free trial ends today",
    "Hoy es el último día de tu prueba gratuita de {brand}.": "Today is the last day of your {brand} free trial.",
    "Para no perder el acceso a tu clínica y todos tus datos, añade una tarjeta de pago:": "To keep access to your clinic and all its data, add a payment card:",
    "Añadir tarjeta y continuar": "Add card and continue",
    "Tras la prueba, tienes 7 días de gracia antes de que la cuenta se suspenda.": "After the trial, you have a 7-day grace period before the account is suspended.",
    "Quedan 2 días en tu prueba": "2 days left in your trial",
    "Quedan solo 2 días en tu prueba gratuita de {brand}.": "There are only 2 days left in your {brand} free trial.",
    "Quedan solo {days} días en tu prueba gratuita de {brand}.": "There are only {days} days left in your {brand} free trial.",
    "Si estás satisfecho con la plataforma, añade tu tarjeta para continuar sin interrupciones:": "If you are happy with the platform, add your card to continue without interruption:",
    "Quedan 4 días en tu prueba": "4 days left in your trial",
    "Tu prueba termina pronto": "Your trial ends soon",
    "Te escribimos para recordarte que quedan 4 días en tu prueba gratuita de {brand}.": "This is a reminder that 4 days remain in your {brand} free trial.",
    "Aprovecha para explorar todas las funciones:": "Take the time to explore all the features:",
    "Cuando estés listo, añade una tarjeta para pasar a un plan de pago.": "When you are ready, add a card to move to a paid plan.",
    "Configurar pago": "Set up payment",
    "Invitación a {clinic}": "Invitation to {clinic}",
    "{inviter} te invita a colaborar en su clínica como {role}.": "{inviter} invited you to join their clinic as {role}.",
    "Aceptar invitación": "Accept invitation",
    "Invitación a la clínica": "Invitation to join the clinic",
    "El enlace es de un solo uso y caduca en 7 días.": "This link can only be used once and expires in 7 days.",
    "Quedan solo <b>{days} días</b> en tu prueba gratuita de {brand}.": "Only <b>{days} days</b> remain in your {brand} free trial.",
    "Agenda y gestión de citas": "Scheduling and appointment management",
    "Añadir tarjeta de pago": "Add payment card",
    "Este email se envió automáticamente. Si no deseas recibir más avisos, contacta con la clínica.": "This email was sent automatically. To stop receiving notices, contact the clinic.",
    "Todos los derechos reservados.": "All rights reserved.",
    "Página": "Page",
    "Historia por Motivo: {complaint}": "Clinical record for reason: {complaint}",
    "No se registraron notas clínicas para este paciente.": "No clinical notes have been recorded for this patient.",
    "Nota {number}": "Note {number}",
    "Nacimiento:": "Date of birth:",
    "NIF": "Tax ID",
    "CIF": "Company tax ID",
    "Autofactura": "Self-billing invoice",
    "emitida por el destinatario en nombre del profesional (art. 5 RD 1619/2012)": "issued by the recipient on behalf of the practitioner (Article 5 of Royal Decree 1619/2012)",
    "Emisor (profesional)": "Issuer (practitioner)",
    "Destinatario": "Recipient",
    "Retención IRPF": "Personal income tax withholding",
    "Total a pagar": "Total due",
    "Método no especificado": "Payment method not specified",
    "Receta médica": "Prescription",
    "Diagnóstico:": "Diagnosis:",
    "Medicamento": "Medication",
    "Dosis": "Dose",
    "Pauta": "Schedule",
    "Duración": "Duration",
    "Indicaciones": "Instructions",
    "RECETA ANULADA": "PRESCRIPTION CANCELLED",
    "Firma del paciente": "Patient signature",
    "DOCUMENTO ANULADO": "DOCUMENT CANCELLED",
    "Documento generado por": "Document generated by",
    "Informe clínico": "Clinical report",
    "Parte de baja": "Sick leave certificate",
    "Certificado de asistencia": "Attendance certificate",
    "Informe médico": "Medical report",
    "Documento": "Document",
    "Número": "Number",
    "Fecha": "Date",
    "Estado": "Status",
    "Anulado": "Cancelled",
    "FACTURA": "INVOICE",
    "ABONO": "CREDIT NOTE",
    "RECIBO / FACTURA": "RECEIPT / INVOICE",
    "Periodo": "Period",
    "Emisor": "Issuer",
    "Cliente": "Customer",
    "con tarjeta.": "by card.",
    "Pago con tarjeta. Vencimiento:": "Card payment. Due date:",
}

_MONTHS = {
    "es": ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"),
}


def normalize_language(language: str | None) -> str:
    return "en" if language == "en" else "es"


def translate(text: str, language: str | None = "es") -> str:
    if normalize_language(language) == "en":
        return _ENGLISH.get(text, text)
    return text


def format_date(value: date | datetime, language: str | None = "es") -> str:
    language = normalize_language(language)
    month = _MONTHS[language][value.month - 1]
    if language == "en":
        return f"{value.day} {month} {value.year}"
    return f"{value.day} de {month} de {value.year}"


def format_datetime(value: datetime, language: str | None = "es") -> str:
    language = normalize_language(language)
    time_value = value.strftime("%H:%M")
    if language == "en":
        return f"{format_date(value, language)} at {time_value}"
    return f"{format_date(value, language)} a las {time_value}"


def format_number(value: Decimal | float | int, language: str | None = "es", max_decimals: int = 2) -> str:
    language = normalize_language(language)
    rendered = f"{Decimal(str(value)):.{max_decimals}f}"
    whole, _, fraction = rendered.partition(".")
    whole = f"{int(whole):,}"
    rendered = f"{whole}.{fraction}" if fraction else whole
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    if language == "es":
        return rendered.replace(",", "X").replace(".", ",").replace("X", ".")
    return rendered


def format_currency(value: Decimal | float | int, currency: str = "EUR", language: str | None = "es") -> str:
    language = normalize_language(language)
    amount = Decimal(str(value)).quantize(Decimal("0.01"))
    rendered = f"{abs(amount):,.2f}"
    if language == "es":
        rendered = rendered.replace(",", "X").replace(".", ",").replace("X", ".")
        symbol = {"EUR": "€", "USD": "$", "GBP": "£"}.get(currency, currency)
        rendered = f"{rendered} {symbol}"
    else:
        symbol = {"EUR": "€", "USD": "$", "GBP": "£"}.get(currency, currency + " ")
        rendered = f"{symbol}{rendered}"
    return f"-{rendered}" if amount < 0 else rendered