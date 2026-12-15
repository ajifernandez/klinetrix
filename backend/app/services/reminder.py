"""Automatic consultation reminders.

* Email 24h before: every clinic.
* WhatsApp (24h + 1h): ONLY clinics with the `whatsapp_reminders` add-on enabled.
  The add-on talks to the internal multi-session manager. Every send includes
  the trusted clinic ID and never falls back to a shared or clinic-provided URL.
"""
import json
import urllib.request
from datetime import datetime, timedelta
import re
from uuid import uuid4

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.localization import format_date, normalize_language, translate
from app.core.permissions import clinic_has_addon
from app.features.notifications.adapters.whatsapp import (
    WhatsAppServiceError,
    send_whatsapp,
    send_whatsapp_result,
    whatsapp_service_request,
)
from app.messaging.events import create_event, event_timestamp
from app.messaging.outbox import enqueue_event
from app.models.addon import ClinicAddon
from app.models.consultation import Consultation, ConsultationStatus

WHATSAPP_ADDON = "whatsapp_reminders"
ACTIVE = [ConsultationStatus.CONFIRMED, ConsultationStatus.PENDING]

DEFAULT_TEMPLATE = (
    "Hola {nombre}, te recordamos tu cita de {especialidad} {cuando} a las {hora}. "
    "{enlace}Si no puedes asistir, avísanos. ¡Gracias!"
)
DEFAULT_TEMPLATE_EN = (
    "Hi {nombre}, reminder: you have a {especialidad} appointment {cuando} at {hora}. "
    "{enlace}If you cannot attend, please let us know. Thank you!"
)


def whatsapp_config(db: Session, clinic_id: int | None) -> dict:
    row = (
        db.query(ClinicAddon)
        .filter(ClinicAddon.clinic_id == clinic_id, ClinicAddon.addon_code == WHATSAPP_ADDON)
        .first()
    )
    cfg = json.loads(row.config) if row and row.config else {}
    return {"template": cfg.get("template") or DEFAULT_TEMPLATE}


def render_message(template: str, consultation: Consultation, when: str, language: str = "es") -> str:
    language = normalize_language(language)
    patient = consultation.patient
    brand_name = get_settings().APP_BRAND_NAME
    if language == "en" and template == DEFAULT_TEMPLATE:
        template = DEFAULT_TEMPLATE_EN
    message = template.format_map(_Safe(
        nombre=(patient.full_name if patient else "") or "",
        especialidad=consultation.specialty or translate("consulta", language),
        cuando=when,
        hora=consultation.scheduled_at.strftime("%H:%M") if consultation.scheduled_at else "",
        fecha=format_date(consultation.scheduled_at, language) if consultation.scheduled_at else "",
        enlace="",
        plataforma=brand_name,
    ))
    signature = f"{translate('Gestionado con', language)} {brand_name}"
    if signature.casefold() not in message.casefold():
        message = f"{message.rstrip()}\n\n{signature}"
    return message


class _Safe(dict):
    def __missing__(self, key):  # unknown {placeholders} stay visible instead of crashing
        return "{" + key + "}"


def send_reminder_24h(db: Session) -> int:
    """Write due reminder events atomically with their appointment enqueue markers."""
    now = datetime.utcnow()
    rows = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at > now,
            Consultation.scheduled_at <= now + timedelta(hours=24),
            Consultation.status.in_(ACTIVE),
            Consultation.consultation_type != "video",
            or_(
                and_(
                    Consultation.email_reminder_24h_sent_at.is_(None),
                    Consultation.email_reminder_24h_queued_at.is_(None),
                ),
                and_(
                    Consultation.remind_whatsapp.is_(True),
                    Consultation.reminder_24h_sent_at.is_(None),
                    Consultation.reminder_24h_queued_at.is_(None),
                ),
            ),
        )
        .with_for_update(skip_locked=True)
        .all()
    )
    count = 0
    for c in rows:
        patient = c.patient
        if not patient:
            continue
        booked_late = bool(c.created_at and (c.scheduled_at - c.created_at) < timedelta(hours=24))
        if booked_late:
            if c.email_reminder_24h_sent_at is None:
                c.email_reminder_24h_sent_at = now
            if c.reminder_24h_sent_at is None:
                c.reminder_24h_sent_at = now
            continue

        clinic = c.clinic
        timezone_name = getattr(clinic, "timezone", None) or "Europe/Madrid"
        clinic_name = getattr(clinic, "name", None) or get_settings().APP_BRAND_NAME
        common_payload = {
            "appointment_id": str(c.id),
            "clinic_name": clinic_name,
            "appointment_start_at": event_timestamp(c.scheduled_at),
            "timezone": timezone_name,
            "locale": patient.preferred_language,
        }
        if c.email_reminder_24h_sent_at is None and c.email_reminder_24h_queued_at is None:
            if patient.email:
                enqueue_event(
                    db,
                    create_event(
                        event_type="AppointmentReminderDue",
                        tenant_id=str(c.clinic_id),
                        request_id=str(uuid4()),
                        producer="clinical_management",
                        payload={
                            **common_payload,
                            "reminder_kind": "24h",
                            "channel": "email",
                            "recipient": {
                                "email": patient.email,
                                "display_name": patient.full_name,
                                "preferred_language": patient.preferred_language,
                            },
                            "template_key": "appointment_reminder",
                        },
                    ),
                )
                c.email_reminder_24h_queued_at = now
                count += 1
            else:
                c.email_reminder_24h_sent_at = now

        whatsapp_due = (
            c.remind_whatsapp
            and c.reminder_24h_sent_at is None
            and c.reminder_24h_queued_at is None
            and clinic_has_addon(db, c.clinic_id, WHATSAPP_ADDON)
        )
        if whatsapp_due:
            phone = _normalize_e164(patient.phone)
            if phone:
                cfg = whatsapp_config(db, c.clinic_id)
                enqueue_event(
                    db,
                    create_event(
                        event_type="AppointmentReminderDue",
                        tenant_id=str(c.clinic_id),
                        request_id=str(uuid4()),
                        producer="clinical_management",
                        payload={
                            **common_payload,
                            "reminder_kind": "24h",
                            "channel": "whatsapp",
                            "recipient": {
                                "phone": phone,
                                "display_name": patient.full_name,
                                "preferred_language": patient.preferred_language,
                            },
                            "template_key": "appointment_reminder",
                            "message": render_message(
                                cfg["template"], c,
                                "tomorrow" if patient.preferred_language == "en" else "mañana",
                                patient.preferred_language,
                            ),
                        },
                    ),
                )
                c.reminder_24h_queued_at = now
                count += 1
            else:
                c.reminder_24h_sent_at = now
        elif not c.remind_whatsapp or not clinic_has_addon(db, c.clinic_id, WHATSAPP_ADDON):
            c.reminder_24h_sent_at = c.reminder_24h_sent_at or now
    db.commit()
    return count


def send_reminder_1h(db: Session) -> int:
    """Write due urgent WhatsApp events and queued markers atomically."""
    now = datetime.utcnow()
    rows = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at > now,
            Consultation.scheduled_at <= now + timedelta(hours=1),
            Consultation.status.in_(ACTIVE + [ConsultationStatus.WAITING]),
            Consultation.consultation_type != "video",
            Consultation.reminder_1h_sent_at.is_(None),
            Consultation.reminder_1h_queued_at.is_(None),
            Consultation.remind_whatsapp.is_(True),
        )
        .with_for_update(skip_locked=True)
        .all()
    )
    count = 0
    for c in rows:
        if not c.patient or not clinic_has_addon(db, c.clinic_id, WHATSAPP_ADDON):
            c.reminder_1h_sent_at = now
            continue
        phone = _normalize_e164(c.patient.phone)
        if not phone:
            c.reminder_1h_sent_at = now
            continue
        cfg = whatsapp_config(db, c.clinic_id)
        clinic = c.clinic
        enqueue_event(
            db,
            create_event(
                event_type="AppointmentReminderDue",
                tenant_id=str(c.clinic_id),
                request_id=str(uuid4()),
                producer="clinical_management",
                payload={
                    "appointment_id": str(c.id),
                    "reminder_kind": "1h",
                    "channel": "whatsapp",
                    "recipient": {
                        "phone": phone,
                        "display_name": c.patient.full_name,
                        "preferred_language": c.patient.preferred_language,
                    },
                    "template_key": "appointment_reminder",
                    "message": "⚠️ " + render_message(
                        cfg["template"], c,
                        "in 1 hour" if c.patient.preferred_language == "en" else "en 1 hora",
                        c.patient.preferred_language,
                    ),
                    "clinic_name": getattr(clinic, "name", None) or get_settings().APP_BRAND_NAME,
                    "appointment_start_at": event_timestamp(c.scheduled_at),
                    "timezone": getattr(clinic, "timezone", None) or "Europe/Madrid",
                    "locale": c.patient.preferred_language,
                },
            ),
        )
        c.reminder_1h_queued_at = now
        count += 1
    db.commit()
    return count


def _normalize_e164(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 9:
        digits = "34" + digits
    if not 8 <= len(digits) <= 15 or digits.startswith("0"):
        return None
    return f"+{digits}"


def get_upcoming_consultations(db: Session, hours: int = 48) -> list[dict]:
    """Get upcoming consultations for reminder scheduling."""
    now = datetime.utcnow()
    consultations = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at >= now,
            Consultation.scheduled_at <= now + timedelta(hours=hours),
            Consultation.status.in_(ACTIVE),
            Consultation.consultation_type != "video",
        )
        .order_by(Consultation.scheduled_at.asc())
        .all()
    )
    return [
        {
            "id": c.id,
            "patient_id": c.patient_id,
            "patient_name": c.patient.full_name if c.patient else "Unknown",
            "doctor_id": c.doctor_id,
            "doctor_name": c.doctor.full_name if c.doctor else "Unknown",
            "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None,
            "specialty": c.specialty,
            "status": c.status,
            "jitsi_room_url": c.jitsi_room_url,
        }
        for c in consultations
    ]
