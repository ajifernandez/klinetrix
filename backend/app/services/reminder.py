"""Automatic consultation reminders.

* Email 24h before: every clinic.
* WhatsApp (24h + 1h): ONLY clinics with the `whatsapp_reminders` add-on enabled.
  The add-on talks to the internal multi-session manager. Every send includes
  the trusted clinic ID and never falls back to a shared or clinic-provided URL.
"""
import json
import urllib.request
from datetime import datetime, timedelta

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.permissions import clinic_has_addon
from app.features.notifications.adapters.whatsapp import (
    WhatsAppServiceError,
    send_whatsapp,
    send_whatsapp_result,
    whatsapp_service_request,
)
from app.models.addon import ClinicAddon
from app.models.consultation import Consultation, ConsultationStatus
from app.services.email import get_email_service

WHATSAPP_ADDON = "whatsapp_reminders"
ACTIVE = [ConsultationStatus.CONFIRMED, ConsultationStatus.PENDING]

DEFAULT_TEMPLATE = (
    "Hola {nombre}, te recordamos tu cita de {especialidad} {cuando} a las {hora}. "
    "{enlace}Si no puedes asistir, avísanos. ¡Gracias!"
)


def whatsapp_config(db: Session, clinic_id: int | None) -> dict:
    row = (
        db.query(ClinicAddon)
        .filter(ClinicAddon.clinic_id == clinic_id, ClinicAddon.addon_code == WHATSAPP_ADDON)
        .first()
    )
    cfg = json.loads(row.config) if row and row.config else {}
    return {"template": cfg.get("template") or DEFAULT_TEMPLATE}


def render_message(template: str, consultation: Consultation, when: str) -> str:
    patient = consultation.patient
    return template.format_map(_Safe(
        nombre=(patient.full_name if patient else "") or "",
        especialidad=consultation.specialty or "consulta",
        cuando=when,
        hora=consultation.scheduled_at.strftime("%H:%M") if consultation.scheduled_at else "",
        fecha=consultation.scheduled_at.strftime("%d/%m/%Y") if consultation.scheduled_at else "",
        enlace="",
    ))


class _Safe(dict):
    def __missing__(self, key):  # unknown {placeholders} stay visible instead of crashing
        return "{" + key + "}"


def send_reminder_24h(db: Session) -> int:
    """Send email once and enqueue opted-in WhatsApp reminders for the next 24h."""
    now = datetime.utcnow()
    rows = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at > now,
            Consultation.scheduled_at <= now + timedelta(hours=24),
            Consultation.status.in_(ACTIVE),
            Consultation.consultation_type != "video",
            or_(
                Consultation.email_reminder_24h_sent_at.is_(None),
                and_(Consultation.remind_whatsapp.is_(True), Consultation.reminder_24h_sent_at.is_(None)),
            ),
        )
        .all()
    )
    email_service = get_email_service()
    count = 0
    for c in rows:
        patient = c.patient
        if not patient:
            continue
        did_work = False
        # A booking made less than 24h ahead gets the 1h WhatsApp reminder only.
        booked_late = bool(c.created_at and (c.scheduled_at - c.created_at) < timedelta(hours=24))
        if c.email_reminder_24h_sent_at is None and booked_late:
            c.email_reminder_24h_sent_at = now
            c.reminder_24h_sent_at = now
            count += 1
            continue
        if c.email_reminder_24h_sent_at is None:
            if patient.email and hasattr(email_service, "send_reminder_24h"):
                try:
                    email_service.send_reminder_24h(
                        to_email=patient.email, full_name=patient.full_name, consultation=c,
                        clinic_name=getattr(getattr(c, "clinic", None), "name", "") or "",
                    )
                    c.email_reminder_24h_sent_at = now
                    did_work = True
                except Exception as exc:  # noqa: BLE001
                    # Not marked as sent: retried on the next run
                    print(f"Reminder email failed for consultation {c.id}: {exc}")
            else:
                c.email_reminder_24h_sent_at = now
                did_work = True
        if c.remind_whatsapp and clinic_has_addon(db, c.clinic_id, WHATSAPP_ADDON):
            if patient.phone:
                from app.services.whatsapp_queue import enqueue_message

                cfg = whatsapp_config(db, c.clinic_id)
                _, created = enqueue_message(
                    db,
                    clinic_id=c.clinic_id,
                    phone=patient.phone,
                    message=render_message(cfg["template"], c, "mañana"),
                    message_type="auto_24h",
                    consultation_id=c.id,
                    dedupe_key=f"auto24:{c.id}",
                )
                did_work = did_work or created
            else:
                c.reminder_24h_sent_at = now
                did_work = True
        else:
            c.reminder_24h_sent_at = now
            did_work = True
        count += int(did_work)
    db.commit()
    return count


def send_reminder_1h(db: Session) -> int:
    """Queue the urgent WhatsApp reminder; the sent timestamp is set on delivery."""
    now = datetime.utcnow()
    rows = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at > now,
            Consultation.scheduled_at <= now + timedelta(hours=1),
            Consultation.status.in_(ACTIVE + [ConsultationStatus.WAITING]),
            Consultation.consultation_type != "video",
            Consultation.reminder_1h_sent_at.is_(None),
        )
        .all()
    )
    count = 0
    for c in rows:
        if not c.patient or not c.remind_whatsapp or not clinic_has_addon(db, c.clinic_id, WHATSAPP_ADDON):
            c.reminder_1h_sent_at = now
            continue
        if not c.patient.phone:
            c.reminder_1h_sent_at = now
            continue
        cfg = whatsapp_config(db, c.clinic_id)
        from app.services.whatsapp_queue import enqueue_message

        _, created = enqueue_message(
            db,
            clinic_id=c.clinic_id,
            phone=c.patient.phone,
            message="⚠️ " + render_message(cfg["template"], c, "en 1 hora"),
            message_type="auto_1h",
            consultation_id=c.id,
            dedupe_key=f"auto1h:{c.id}",
        )
        count += int(created)
    db.commit()
    return count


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
