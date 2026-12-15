from datetime import datetime, timezone
from html import escape
from types import SimpleNamespace
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import get_settings
from app.core.localization import format_datetime, normalize_language
from app.features.notifications.domain.delivery import DeliveryError, DeliveryReceipt
from app.services.email import get_email_service


def _format_appointment_at(value: str, timezone_name: str, language: str = "es") -> str:
    try:
        appointment_at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return str(value)
    if appointment_at.tzinfo is None:
        appointment_at = appointment_at.replace(tzinfo=timezone.utc)
    try:
        local_timezone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, TypeError, ValueError):
        local_timezone = timezone.utc
    return format_datetime(appointment_at.astimezone(local_timezone), language)


class EmailDeliveryAdapter:
    def send(
        self,
        *,
        tenant_id: str,
        recipient: dict[str, str],
        template_key: str,
        payload: dict,
    ) -> DeliveryReceipt:
        del tenant_id
        email = recipient.get("email")
        if not email:
            raise DeliveryError("recipient_missing", retryable=False)

        language = normalize_language(recipient.get("preferred_language") or payload.get("locale"))
        service = get_email_service()
        full_name = escape(recipient.get("display_name") or "")
        clinic_name = escape(payload.get("clinic_name") or get_settings().APP_BRAND_NAME)
        scheduled_at = (
            payload.get("appointment_start_at")
            or payload.get("new_start_at")
            or payload.get("previous_start_at")
            or ""
        )
        scheduled_at = _format_appointment_at(
            str(scheduled_at), payload.get("timezone") or "UTC", language
        )
        consultation = SimpleNamespace(
            scheduled_at=scheduled_at,
            specialty=escape(payload.get("specialty") or "consulta"),
            consultation_type="in_person",
        )

        if template_key == "BookingVerificationRequested":
            verification_url = payload["verification_url"]
            parsed_url = urlparse(verification_url)
            if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
                raise DeliveryError("verification_url_invalid", retryable=False)
            service.send_booking_verification(
                email,
                full_name,
                consultation,
                escape(verification_url, quote=True),
                clinic_name,
                language=language,
            )
        elif template_key == "AppointmentConfirmed":
            service.send_consultation_confirmation(
                email, full_name, consultation, clinic_name, language=language
            )
        elif template_key == "AppointmentStaffNotificationRequested":
            service.send_doctor_notification(
                email,
                full_name,
                str(payload["patient_display_name"]),
                consultation,
                clinic_name,
                language=language,
            )
        elif template_key == "AppointmentReminderDue":
            service.send_reminder_24h(email, full_name, consultation, clinic_name, language=language)
        elif template_key == "AppointmentCancelled":
            service.send_notification_update(
                email,
                recipient.get("display_name") or "",
                payload.get("clinic_name") or get_settings().APP_BRAND_NAME,
                "Tu cita ha sido cancelada",
                "Cita cancelada",
                "La clínica ha cancelado la cita indicada.",
                [
                    (
                        "Fecha y hora",
                        _format_appointment_at(
                            payload["appointment_start_at"],
                            payload["timezone"],
                            language,
                        ),
                    )
                ],
                language=language,
            )
        elif template_key == "AppointmentRescheduled":
            details = [
                (
                    "Fecha anterior",
                    _format_appointment_at(
                        payload["previous_start_at"], payload["timezone"], language
                    ),
                ),
                (
                    "Nueva fecha",
                    _format_appointment_at(
                        payload["new_start_at"], payload["timezone"], language
                    ),
                ),
            ]
            if payload.get("previous_doctor_name") and payload.get("new_doctor_name"):
                details.extend(
                    [
                        ("Profesional anterior", payload["previous_doctor_name"]),
                        ("Nuevo profesional", payload["new_doctor_name"]),
                    ]
                )
            service.send_notification_update(
                email,
                recipient.get("display_name") or "",
                payload.get("clinic_name") or get_settings().APP_BRAND_NAME,
                "Tu cita ha sido reprogramada",
                "Cambio en tu cita",
                "La clínica ha actualizado los detalles de tu cita.",
                details,
                language=language,
            )
        else:
            raise DeliveryError("template_not_supported", retryable=False)

        return DeliveryReceipt(provider="email")