"""Automatic consultation reminders.

* Email 24h before: every clinic.
* WhatsApp (24h + 1h): ONLY clinics with the `whatsapp_reminders` add-on enabled.
  The add-on talks to a whatsapp-reminder instance.
  - If the service runs as a Docker container (telemed_whatsapp), uses /api/mensaje-auth with API key.
  - Otherwise falls back to the clinic's configured URL or WHATSAPP_REMINDER_URL env var.
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.permissions import clinic_has_addon
from app.services.billing import record_addon_usage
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
    cfg.setdefault("url", os.getenv("WHATSAPP_REMINDER_URL", ""))
    cfg.setdefault("template", DEFAULT_TEMPLATE)
    return cfg


def render_message(template: str, consultation: Consultation, when: str) -> str:
    patient = consultation.patient
    link = f"Enlace de la videoconsulta: {consultation.jitsi_room_url}. " if consultation.jitsi_room_url else ""
    return template.format_map(_Safe(
        nombre=(patient.full_name if patient else "") or "",
        especialidad=consultation.specialty or "consulta",
        cuando=when,
        hora=consultation.scheduled_at.strftime("%H:%M") if consultation.scheduled_at else "",
        fecha=consultation.scheduled_at.strftime("%d/%m/%Y") if consultation.scheduled_at else "",
        enlace=link,
    ))


class _Safe(dict):
    def __missing__(self, key):  # unknown {placeholders} stay visible instead of crashing
        return "{" + key + "}"


def send_whatsapp(url: str, phone: str, text: str) -> bool:
    """Send a WhatsApp message via the internal Docker service or an external URL.

    If WHATSAPP_API_KEY is set, uses the internal /api/mensaje-auth endpoint
    on the whatsapp-reminder container. Otherwise falls back to the clinic's
    configured URL using the legacy /api/mensaje endpoint.
    """
    if not phone:
        return False
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) == 9:  # Spanish national number -> international
        digits = "34" + digits
    body = json.dumps({"telefono": digits, "texto": text}).encode()

    # Try internal Docker service first if API key is configured
    api_key = os.getenv("WHATSAPP_API_KEY", "")
    if api_key:
        internal_url = os.getenv("WHATSAPP_REMINDER_URL", "http://whatsapp-reminder:3000")
        try:
            req = urllib.request.Request(
                internal_url.rstrip("/") + "/api/mensaje-auth",
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "X-API-Key": api_key,
                },
                method="POST",
            )
            urllib.request.urlopen(req, timeout=8)
            return True
        except Exception:
            pass  # Fall through to external URL if configured

    # Fallback: external URL configured per clinic (legacy /api/mensaje)
    if not url:
        return False
    try:
        req = urllib.request.Request(
            url.rstrip("/") + "/api/mensaje" if not url.rstrip("/").endswith("/api/mensaje") else url,
            data=body, headers={"Content-Type": "application/json"}, method="POST",
        )
        urllib.request.urlopen(req, timeout=8)
        return True
    except Exception:
        return False  # WhatsApp is best-effort; never break the reminder loop


def send_reminder_24h(db: Session) -> int:
    """Email (all clinics) + WhatsApp (add-on clinics) for consultations in the next 24h."""
    now = datetime.utcnow()
    rows = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at > now,
            Consultation.scheduled_at <= now + timedelta(hours=24),
            Consultation.status.in_(ACTIVE),
            Consultation.reminder_24h_sent_at.is_(None),
        )
        .all()
    )
    email_service = get_email_service()
    count = 0
    for c in rows:
        patient = c.patient
        if not patient:
            continue
        # booked less than 24h ahead: the 1h reminder is enough
        if c.created_at and (c.scheduled_at - c.created_at) < timedelta(hours=24):
            c.reminder_24h_sent_at = now
            continue
        if patient.email and hasattr(email_service, "send_reminder_24h"):
            try:
                email_service.send_reminder_24h(to_email=patient.email, full_name=patient.full_name, consultation=c)
            except Exception as exc:  # noqa: BLE001
                print(f"Reminder email failed for consultation {c.id}: {exc}")
        if c.remind_whatsapp and clinic_has_addon(db, c.clinic_id, WHATSAPP_ADDON):
            cfg = whatsapp_config(db, c.clinic_id)
            if send_whatsapp(cfg["url"], patient.phone, render_message(cfg["template"], c, "mañana")):
                record_addon_usage(db, c.clinic_id, WHATSAPP_ADDON)  # metered: bundle + overage
        c.reminder_24h_sent_at = now
        count += 1
    db.commit()
    return count


def send_reminder_1h(db: Session) -> int:
    """WhatsApp-only urgent reminder (add-on clinics)."""
    now = datetime.utcnow()
    rows = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at > now,
            Consultation.scheduled_at <= now + timedelta(hours=1),
            Consultation.status.in_(ACTIVE + [ConsultationStatus.WAITING]),
            Consultation.reminder_1h_sent_at.is_(None),
        )
        .all()
    )
    count = 0
    for c in rows:
        if not (c.patient and c.remind_whatsapp and clinic_has_addon(db, c.clinic_id, WHATSAPP_ADDON)):
            continue
        cfg = whatsapp_config(db, c.clinic_id)
        if send_whatsapp(cfg["url"], c.patient.phone, "⚠️ " + render_message(cfg["template"], c, "en 1 hora")):
            record_addon_usage(db, c.clinic_id, WHATSAPP_ADDON)
            c.reminder_1h_sent_at = now
            count += 1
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
