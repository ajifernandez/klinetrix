"""Automatic reminder service for consultations.

Sends email reminders 24h before consultations and supports
WhatsApp integration via the whatsapp-reminder module.
"""
import os
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.models.consultation import Consultation, ConsultationStatus
from app.models.user import Patient
from app.services.email import get_email_service


def send_reminder_24h(db: Session) -> int:
    """Send email reminders for consultations starting in the next 24 hours."""
    now = datetime.utcnow()
    tomorrow = now + timedelta(hours=24)

    consultations = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at >= now,
            Consultation.scheduled_at <= tomorrow,
            Consultation.status.in_([ConsultationStatus.CONFIRMED, ConsultationStatus.PENDING]),
        )
        .all()
    )

    count = 0
    email_service = get_email_service()

    for consultation in consultations:
        patient = db.query(Patient).filter(Patient.id == consultation.patient_id).first()
        if not patient:
            continue

        # Send email reminder
        if hasattr(email_service, "send_reminder_24h"):
            email_service.send_reminder_24h(
                to_email=patient.email,
                full_name=patient.full_name,
                consultation=consultation,
            )
        elif hasattr(email_service, "send_consultation_confirmation"):
            # Fallback: reuse confirmation template
            email_service.send_consultation_confirmation(
                to_email=patient.email,
                full_name=patient.full_name,
                consultation=consultation,
            )

        # Try WhatsApp reminder if configured
        _send_whatsapp_reminder(patient, consultation)

        count += 1

    return count


def send_reminder_1h(db: Session) -> int:
    """Send reminders for consultations starting in the next hour."""
    now = datetime.utcnow()
    in_one_hour = now + timedelta(hours=1)

    consultations = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at >= now,
            Consultation.scheduled_at <= in_one_hour,
            Consultation.status.in_([ConsultationStatus.CONFIRMED, ConsultationStatus.PENDING, ConsultationStatus.WAITING]),
        )
        .all()
    )

    count = 0
    for consultation in consultations:
        patient = db.query(Patient).filter(Patient.id == consultation.patient_id).first()
        if not patient:
            continue

        # WhatsApp reminder for 1h before
        _send_whatsapp_reminder(patient, consultation, urgent=True)
        count += 1

    return count


def _send_whatsapp_reminder(patient: Patient, consultation: Consultation, urgent: bool = False):
    """Attempt to send WhatsApp reminder via whatsapp-reminder module."""
    whatsapp_phone = os.getenv("WHATSAPP_REMINDER_URL")
    if not whatsapp_phone or not patient.phone:
        return

    try:
        import urllib.request
        import json as json_mod

        data = {
            "phone": patient.phone,
            "message": (
                f"{'⚠️ ' if urgent else ''}Recordatorio: Tu consulta de {consultation.specialty} "
                f"es {'en 1 hora' if urgent else 'mañana'} a las "
                f"{consultation.scheduled_at.strftime('%H:%M') if consultation.scheduled_at else 'horario por confirmar'}. "
                f"Enlace: {consultation.jitsi_room_url or 'por confirmar'}"
            ),
        }
        req = urllib.request.Request(
            whatsapp_phone,
            data=json_mod.dumps(data).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        # WhatsApp is optional; don't fail the reminder
        pass


def get_upcoming_consultations(db: Session, hours: int = 48) -> list[dict]:
    """Get upcoming consultations for reminder scheduling."""
    now = datetime.utcnow()
    future = now + timedelta(hours=hours)

    consultations = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at >= now,
            Consultation.scheduled_at <= future,
            Consultation.status.in_([ConsultationStatus.CONFIRMED, ConsultationStatus.PENDING]),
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
