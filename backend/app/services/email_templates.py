"""Professional email templates with table-based layout for Gmail/Outlook compatibility.

Each template returns a complete HTML string ready to be sent via any provider
(Postmark, SMTP, SendGrid). Templates use inline styles and table layouts
because email clients strip external CSS and have limited support for modern CSS.

Brand colors:
- Primary: #2563eb (blue)
- Primary dark: #1d4ed8
- Background: #f3f4f6
- Text: #1f2937
- Muted: #6b7280
- Success: #059669
- Warning: #d97706
- Danger: #dc2626
"""

from datetime import datetime
from html import escape

from app.core.config import get_settings


# ---------------------------------------------------------------------------
# Brand constants — change these to rebrand all emails at once
# ---------------------------------------------------------------------------

BRAND_NAME = get_settings().APP_BRAND_NAME
BRAND_COLOR = "#2563eb"
BRAND_COLOR_DARK = "#1d4ed8"
def _app_url() -> str:
    return get_settings().PUBLIC_APP_URL


BRAND_URL = _app_url()

BG_COLOR = "#f3f4f6"
CARD_BG = "#ffffff"
TEXT_COLOR = "#1f2937"
MUTED_COLOR = "#6b7280"
BORDER_COLOR = "#e5e7eb"

SUCCESS_COLOR = "#059669"
WARNING_COLOR = "#d97706"
DANGER_COLOR = "#dc2626"


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------

def _header(clinic_name: str) -> str:
    """Top banner with brand name and clinic name."""
    return f"""<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:{BRAND_COLOR};margin:0;">
  <tr>
    <td align="center" style="padding:24px 16px;font-family:Arial,sans-serif;">
      <table role="presentation" cellpadding="0" cellspacing="0">
        <tr>
          <td style="font-size:24px;font-weight:bold;color:#ffffff;padding-right:12px;">
            &#128132; {BRAND_NAME}
          </td>
          <td style="font-size:14px;color:rgba(255,255,255,0.8);font-family:Arial,sans-serif;vertical-align:middle;">
            &nbsp;·&nbsp;{clinic_name}
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>"""


def _button(url: str, label: str, bg_color: str = BRAND_COLOR) -> str:
    """CTA button compatible with Gmail/Outlook."""
    return f"""<table role="presentation" cellpadding="0" cellspacing="0" style="margin:16px 0;">
  <tr>
    <td align="center" style="border-radius:6px;background-color:{bg_color};">
      <a href="{url}" target="_blank" style="display:inline-block;padding:12px 32px;font-size:16px;font-weight:bold;color:#ffffff;text-decoration:none;font-family:Arial,sans-serif;border-radius:6px;">
        {label}
      </a>
    </td>
  </tr>
</table>"""


def _info_table(rows: list[tuple[str, str]]) -> str:
    """Key-value info table."""
    cells = ""
    for label, value in rows:
        cells += f"""<tr>
      <td style="padding:8px 16px;font-size:14px;color:{MUTED_COLOR};font-family:Arial,sans-serif;border-bottom:1px solid {BORDER_COLOR};">{label}</td>
      <td style="padding:8px 16px;font-size:14px;color:{TEXT_COLOR};font-family:Arial,sans-serif;border-bottom:1px solid {BORDER_COLOR};">{value}</td>
    </tr>"""
    return f"""<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:16px 0;">
  <tr>{cells}
  </tr>
</table>"""


def _alert(message: str, level: str = "info") -> str:
    """Colored alert banner. Levels: info, success, warning, danger."""
    colors = {
        "info": (BRAND_COLOR, "#dbeafe"),
        "success": (SUCCESS_COLOR, "#d1fae5"),
        "warning": (WARNING_COLOR, "#fef3c7"),
        "danger": (DANGER_COLOR, "#fee2e2"),
    }
    text_color, bg = colors.get(level, colors["info"])
    icons = {"info": "&#8505;", "success": "&#9989;", "warning": "&#9888;", "danger": "&#9888;"}
    icon = icons.get(level, "&#8505;")
    return f"""<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:12px 0;border-radius:6px;background-color:{bg};">
  <tr>
    <td style="padding:12px 16px;font-size:14px;color:{text_color};font-family:Arial,sans-serif;">
      {icon} {message}
    </td>
  </tr>
</table>"""


def _footer(clinic_name: str, clinic_address: str = "") -> str:
    """Footer with clinic info and copyright (transactional emails: no unsubscribe page exists)."""
    year = datetime.utcnow().year
    lines = f"""<p style="font-size:12px;color:{MUTED_COLOR};font-family:Arial,sans-serif;margin:0 0 4px;">{clinic_name}</p>"""
    if clinic_address:
        lines += f"""<p style="font-size:12px;color:{MUTED_COLOR};font-family:Arial,sans-serif;margin:0 0 8px;">{clinic_address}</p>"""
    lines += f"""<p style="font-size:11px;color:{MUTED_COLOR};font-family:Arial,sans-serif;margin:0 0 4px;">
      Este email fue enviado automáticamente. Si no deseas recibir más avisos, contacta con la clínica.
    </p>"""
    lines += f"""<p style="font-size:11px;color:{MUTED_COLOR};font-family:Arial,sans-serif;margin:8px 0 0;">
      &copy; {year} {BRAND_NAME}. Todos los derechos reservados.
    </p>"""
    return f"""<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:{BG_COLOR};margin-top:24px;">
  <tr>
    <td align="center" style="padding:20px 16px;border-top:1px solid {BORDER_COLOR};">
      {lines}
    </td>
  </tr>
</table>"""


def _wrap(clinic_name: str, body_html: str, clinic_address: str = "") -> str:
    """Wrap content in the full email layout."""
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="X-UA-Compatible" content="IE=edge">
</head>
<body style="margin:0;padding:0;background-color:{BG_COLOR};font-family:Arial,sans-serif;">
  <table role="presentation" width="600" cellpadding="0" cellspacing="0" align="center" style="max-width:600px;margin:0 auto;background-color:{CARD_BG};">
    <tr>
      <td>
        {_header(clinic_name)}
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
          <tr>
            <td style="padding:24px 24px 8px;font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">
              {body_html}
            </td>
          </tr>
        </table>
        {_footer(clinic_name, clinic_address)}
      </td>
    </tr>
  </table>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------

def consultation_confirmation(clinic_name: str, full_name: str, specialty: str, scheduled_at: str, room_url: str = "", clinic_address: str = "") -> str:
    """Confirmation email after booking a consultation."""
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Consulta confirmada</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Tu cita ha sido confirmada. Aquí tienes los detalles:</p>
{_info_table([("Especialidad", specialty), ("Fecha y hora", scheduled_at)])}"""
    body += _alert("Si necesitas cancelar o reprogramar, contacta con tu clínica lo antes posible.", "warning")
    return _wrap(clinic_name, body, clinic_address)


def notification_update(
    clinic_name: str,
    full_name: str,
    title: str,
    summary: str,
    details: list[tuple[str, str]],
) -> str:
    safe_clinic_name = escape(clinic_name or "")
    safe_name = escape(full_name or "")
    rows = [(escape(label), escape(value)) for label, value in details]
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">{escape(title)}</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {safe_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">{escape(summary)}</p>"""
    if rows:
        body += _info_table(rows)
    return _wrap(safe_clinic_name, body)


def doctor_notification(
    clinic_name: str,
    doctor_name: str,
    patient_name: str,
    specialty: str,
    scheduled_at: str,
) -> str:
    details = _info_table(
        [
            ("Paciente", escape(patient_name)),
            ("Especialidad", escape(specialty)),
            ("Fecha y hora", escape(scheduled_at)),
        ]
    )
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Nueva cita confirmada</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {escape(doctor_name)},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Se ha confirmado una nueva cita en tu agenda.</p>
{details}"""
    return _wrap(escape(clinic_name or ""), body)


def booking_verification(clinic_name: str, full_name: str, specialty: str, scheduled_at: str, verify_url: str, minutes: int = 30, clinic_address: str = "") -> str:
    """Double opt-in: the online booking only counts once the patient clicks the link."""
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Confirma tu cita</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hemos recibido tu solicitud de cita. Para reservarla, confírmala con el botón de abajo:</p>
{_info_table([("Especialidad", specialty), ("Fecha y hora", scheduled_at)])}"""
    body += _button(verify_url, "Confirmar mi cita")
    body += _alert(f"Si no la confirmas en {minutes} minutos, la reserva se libera. Si no la has pedido tú, ignora este email.", "warning")
    return _wrap(clinic_name, body, clinic_address)


def temporary_password(clinic_name: str, full_name: str, temporary_password: str, login_url: str = BRAND_URL + "/login", clinic_address: str = "") -> str:
    """Temporary password email sent when an admin creates a user."""
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Tu contraseña temporal</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Se ha creado tu cuenta en {clinic_name}. Tu contraseña temporal es:</p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:16px 0;background-color:{BG_COLOR};border-radius:6px;border:2px dashed {BORDER_COLOR};">
  <tr>
    <td align="center" style="padding:16px;font-size:24px;font-weight:bold;letter-spacing:4px;color:{TEXT_COLOR};font-family:monospace;">
      {temporary_password}
    </td>
  </tr>
</table>"""
    body += _button(login_url, "Iniciar sesión")
    body += _alert("Importante: cambia esta contraseña inmediatamente tras el primer acceso.", "warning")
    return _wrap(clinic_name, body, clinic_address)


def password_reset(clinic_name: str, full_name: str, reset_url: str, clinic_address: str = "") -> str:
    """Password reset email with expiring link."""
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Restablecer contraseña</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Has solicitado restablecer tu contraseña en {clinic_name}. Haz clic en el botón de abajo para elegir una nueva:</p>"""
    body += _button(reset_url, "Restablecer contraseña")
    body += _alert("El enlace expira en 1 hora. Si no has solicitado este cambio, ignora este email.", "info")
    return _wrap(clinic_name, body, clinic_address)


def patient_invoice(clinic_name: str, full_name: str, invoice_number: str, total: float, clinic_address: str = "") -> str:
    """Invoice email for patient payments."""
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Factura {invoice_number}</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Adjuntamos tu factura de {clinic_name}:</p>
{_info_table([("Número de factura", invoice_number), ("Importe", f"{total:.2f} €")])}
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">El PDF de la factura está adjunto a este email.</p>"""
    return _wrap(clinic_name, body, clinic_address)


def dunning(clinic_name: str, full_name: str, invoice_number: str, amount: float, reason: str, attempts: int, locked: bool, subscription_url: str = BRAND_URL + "/admin/subscription", clinic_address: str = "", read_only: bool = False) -> str:
    """Dunning email for failed SaaS payments."""
    if locked:
        subject_prefix = "&#9888; Cuenta bloqueada"
        level = "danger"
        message = "Tu clínica ha quedado bloqueada tras cuatro intentos de cobro fallidos. Regulariza la factura para solicitar la reactivación."
        btn_label = "Actualizar método de pago"
    elif read_only:
        subject_prefix = "Acceso de solo lectura"
        level = "warning"
        message = (
            "El acceso de la clínica está limitado por una factura impagada bajo la política de cobros anterior. "
            "Actualiza el método de pago y regulariza la factura."
        )
        btn_label = "Regularizar el pago"
    else:
        subject_prefix = "Cobro fallido"
        level = "warning"
        message = f"No hemos podido cobrar tu factura. Intento {attempts}. Volveremos a intentarlo pronto."
        btn_label = "Actualizar tarjeta"
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">{subject_prefix} — Factura {invoice_number}</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>"""
    body += _alert(message, level)
    body += _info_table([("Factura", invoice_number), ("Importe", f"{amount:.2f} €"), ("Motivo", reason)])
    body += _button(subscription_url, btn_label)
    return _wrap(clinic_name, body, clinic_address)


def portal_link(clinic_name: str, full_name: str, url: str, clinic_address: str = "") -> str:
    """One-time portal access link for patients."""
    greeting = f"Hola {full_name}," if full_name else "Hola,"
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Tu acceso al portal del paciente</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">{greeting}</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Has solicitado un enlace para consultar la información disponible en las clínicas que ofrecen el portal:</p>"""
    body += _button(url, "Acceder al portal")
    body += _alert("El enlace caduca en 30 minutos y solo funciona una vez por razones de seguridad.", "warning")
    return _wrap(clinic_name, body, clinic_address)


def welcome(clinic_name: str, full_name: str, dashboard_url: str = BRAND_URL + "/admin/dashboard", clinic_address: str = "") -> str:
    """Welcome email for new users."""
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Bienvenido a {BRAND_NAME}</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Tu cuenta en <b>{clinic_name}</b> está lista. Con {BRAND_NAME} podrás:</p>
<ul style="font-size:15px;line-height:1.8;color:{TEXT_COLOR};font-family:Arial,sans-serif;">
  <li>&#128197; Gestionar la agenda y citas de tu clínica</li>
  <li>&#128172; Llevar la historia clínica electrónica</li>
  <li>&#128176; Facturar y gestionar pagos</li>
</ul>
{_button(dashboard_url, "Ir al dashboard")}
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Si necesitas ayuda, consulta nuestra <a href="{BRAND_URL}/onboarding" style="color:{BRAND_COLOR};">guía de inicio</a>.</p>"""
    return _wrap(clinic_name, body, clinic_address)


def reminder_24h(clinic_name: str, full_name: str, specialty: str, scheduled_at: str, room_url: str = "", clinic_address: str = "") -> str:
    """24-hour reminder before a consultation."""
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Recordatorio: consulta mañana</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Te recordamos que tienes una cita programada para mañana:</p>
{_info_table([("Especialidad", specialty), ("Fecha y hora", scheduled_at)])}"""
    body += _alert("Si necesitas cancelar o reprogramar, contacta con tu clínica.", "warning")
    return _wrap(clinic_name, body, clinic_address)


def invoice_saaS(
    clinic_name: str,
    full_name: str,
    invoice_number: str,
    amount: float,
    clinic_address: str = "",
    pdf_attached: bool = False,
) -> str:
    """SaaS invoice email for clinic subscription."""
    document_notice = (
        "El PDF de la factura está adjunto a este email."
        if pdf_attached
        else f"Puedes consultar y descargar la factura desde Facturación en tu cuenta de {BRAND_NAME}."
    )
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Factura de suscripción</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Se ha generado tu factura de suscripción a {BRAND_NAME}:</p>
{_info_table([("Factura", invoice_number), ("Importe", f"{amount:.2f} €"), ("Suscripción", f"{clinic_name} — {BRAND_NAME}")])}
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">{document_notice}</p>"""
    return _wrap(clinic_name, body, clinic_address)


def trial_reminder(clinic_name: str, full_name: str, days_left: int, subscription_url: str = BRAND_URL + "/admin/subscription", clinic_address: str = "") -> str:
    """Trial reminder email. days_left: 4 (day 10), 2 (day 12), or 0 (day 14)."""
    if days_left <= 0:
        body = f"""<h2 style="font-size:20px;color:{DANGER_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Tu prueba gratuita termina hoy</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>"""
        body += _alert(f"Hoy es el último día de tu prueba gratuita de {BRAND_NAME}.", "danger")
        body += f"""<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Para no perder el acceso a tu clínica y todos tus datos, añade una tarjeta de pago:</p>"""
        body += _button(subscription_url, "Añadir tarjeta y continuar")
        body += _alert("Tras la prueba, tienes 7 días de gracia antes de que la cuenta se suspenda.", "info")

    elif days_left == 2:
        body = f"""<h2 style="font-size:20px;color:{WARNING_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Quedan 2 días en tu prueba</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>"""
        body += _alert(f"Quedan solo <b>2 días</b> en tu prueba gratuita de {BRAND_NAME}.", "warning")
        body += f"""<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Si estás satisfecho con la plataforma, añade tu tarjeta para continuar sin interrupciones:</p>"""
        body += _button(subscription_url, "Configurar pago")

    else:  # days_left == 4
        body = f"""<h2 style="font-size:20px;color:{BRAND_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Tu prueba termina pronto</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Hola {full_name},</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Te escribimos para recordarte que <b>quedan 4 días</b> en tu prueba gratuita de {BRAND_NAME}.</p>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Aprovecha para explorar todas las funciones:</p>
<ul style="font-size:15px;line-height:1.8;color:{TEXT_COLOR};font-family:Arial,sans-serif;">
  <li>&#128197; Agenda y gestión de citas</li>
  <li>&#128172; Historia clínica electrónica</li>
</ul>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">Cuando estés listo, añade una tarjeta para pasar a un plan de pago.</p>"""
    return _wrap(clinic_name, body, clinic_address)


def clinic_invitation(clinic_name: str, inviter_name: str, role: str, invite_url: str) -> str:
    """Invitation to join a clinic using a single-use, expiring link."""
    safe_clinic = escape(clinic_name)
    safe_inviter = escape(inviter_name)
    safe_role = escape(role)
    safe_url = escape(invite_url, quote=True)
    body = f"""<h2 style="font-size:20px;color:{TEXT_COLOR};margin:0 0 12px;font-family:Arial,sans-serif;">Invitación a {safe_clinic}</h2>
<p style="font-size:15px;line-height:1.6;color:{TEXT_COLOR};font-family:Arial,sans-serif;">{safe_inviter} te invita a colaborar en su clínica como <b>{safe_role}</b>.</p>
{_button(safe_url, "Aceptar invitación")}
{_alert("El enlace es de un solo uso y caduca en 7 días.", "warning")}"""
    return _wrap(safe_clinic, body)
