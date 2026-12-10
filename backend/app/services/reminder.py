"""Automatic consultation reminders.

* Email 24h before: every clinic.
* WhatsApp (24h + 1h): ONLY clinics with the `whatsapp_reminders` add-on enabled.
  The add-on talks to the internal multi-session manager. Every send includes
  the trusted clinic ID and never falls back to a shared or clinic-provided URL.
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.permissions import clinic_has_addon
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
    from app.services.patient_access import waiting_room_url

    from app.services.video_rooms import consultation_video_url

    link = f"Enlace de la videoconsulta: {waiting_room_url(consultation.id)}. " if consultation_video_url(consultation) else ""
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


class WhatsAppServiceError(RuntimeError):
    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


_WHATSAPP_OPERATIONS = {
    "connect": ("connect", "POST"),
    "status": ("status", "GET"),
    "session": ("session", "DELETE"),
    "send": ("send", "POST"),
}


def whatsapp_service_request(
    clinic_id: int, operation: str, method: str | None = None,
    payload: dict | None = None, timeout: int = 5,
) -> dict:
    """Call the internal manager for one clinic; never accept an external URL."""
    if not isinstance(clinic_id, int) or clinic_id <= 0:
        raise WhatsAppServiceError("Clínica no válida", 400)
    if operation not in _WHATSAPP_OPERATIONS:
        raise WhatsAppServiceError("Operación WhatsApp no válida", 400)

    route, expected_method = _WHATSAPP_OPERATIONS[operation]
    method = method or expected_method
    if method != expected_method:
        raise WhatsAppServiceError("Método WhatsApp no válido", 405)
    api_key = os.getenv("WHATSAPP_API_KEY", "")
    if not api_key:
        raise WhatsAppServiceError("WhatsApp API key no configurada", 503)

    internal_url = os.getenv("WHATSAPP_REMINDER_URL", "http://whatsapp-reminder:3000").rstrip("/")
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"X-API-Key": api_key}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        f"{internal_url}/api/clinics/{clinic_id}/{route}",
        data=body,
        headers=headers,
        method=method,
    )
    try:
        response = urllib.request.urlopen(req, timeout=timeout)
        try:
            data = json.loads(response.read().decode())
        finally:
            response.close()
        return data if isinstance(data, dict) else {}
    except urllib.error.HTTPError as exc:
        try:
            details = json.loads(exc.read().decode())
        except Exception:
            details = {}
        message = details.get("error") or "El servicio de WhatsApp rechazó la operación"
        raise WhatsAppServiceError(message, exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise WhatsAppServiceError("Servicio de WhatsApp no disponible", 503) from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WhatsAppServiceError("Respuesta inválida del servicio de WhatsApp", 502) from exc


def send_whatsapp_result(clinic_id: int, phone: str, text: str) -> dict:
    """Send through the internal tenant manager and preserve delivery diagnostics."""
    if not phone:
        return {"ok": False, "error": "El paciente no tiene teléfono.", "status_code": 422}
    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) == 9:  # Spanish national number -> international
        digits = "34" + digits
    try:
        response = whatsapp_service_request(
            clinic_id,
            "send",
            payload={"telefono": digits, "texto": text},
            timeout=120,
        )
        if response.get("ok") is True:
            return {"ok": True, "sender": response.get("sender")}
        return {"ok": False, "error": "WhatsApp no confirmó el envío.", "status_code": 502}
    except WhatsAppServiceError as exc:
        return {"ok": False, "error": str(exc), "status_code": exc.status_code}


def send_whatsapp(clinic_id: int, phone: str, text: str) -> bool:
    """Compatibility wrapper for callers that only need a success flag."""
    return send_whatsapp_result(clinic_id, phone, text).get("ok") is True


def send_reminder_24h(db: Session) -> int:
    """Send email once and enqueue opted-in WhatsApp reminders for the next 24h."""
    now = datetime.utcnow()
    rows = (
        db.query(Consultation)
        .filter(
            Consultation.scheduled_at > now,
            Consultation.scheduled_at <= now + timedelta(hours=24),
            Consultation.status.in_(ACTIVE),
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
