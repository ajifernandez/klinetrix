"""Bulk WhatsApp reminders (add-on whatsapp_reminders): pick a day and a shift (+ specialty or doctor),
review who will get it, send to all of them in one go."""
from datetime import date, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.localization import format_date, normalize_language
from app.core.permissions import clinic_scoped, require_addon, require_perm
from app.db.session import get_db
from app.models.consultation import Consultation, ConsultationStatus
from app.models.extras import WhatsappBroadcast
from app.models.user import User
from app.features.identity.memberships import clinical_membership_filter
from app.messaging.context import request_id_for
from app.messaging.events import create_event, event_timestamp
from app.messaging.outbox import enqueue_event
from app.services import reminder
from app.services.reminder import _normalize_e164
from app.services.whatsapp_queue import broadcast_status, sender_snapshot

router = APIRouter()


def _clinic_doctors(db: Session, clinic_id: int):
    from app.models.membership import ClinicMembership

    return (
        db.query(User)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
        )
    )
_perm = require_perm("consultations.manage")
_addon = Depends(require_addon(reminder.WHATSAPP_ADDON))
MAX_PER_SEND = 300
REMINDABLE = (ConsultationStatus.CONFIRMED.value, ConsultationStatus.PENDING.value, ConsultationStatus.WAITING.value)
SHIFTS = {"all": None, "morning": (0, 14), "afternoon": (14, 24)}   # turno de mañana: antes de las 14:00
SHIFT_LABEL = {"all": "todo el día", "morning": "mañana", "afternoon": "tarde"}


def _when(day: date, language: str = "es") -> str:
    delta = (day - date.today()).days
    language = normalize_language(language)
    if delta == 0:
        return "today" if language == "en" else "hoy"
    if delta == 1:
        return "tomorrow" if language == "en" else "mañana"
    return f"on {format_date(day, language)}" if language == "en" else f"el {day:%d/%m}"


def _query(db: Session, user: User, day: date, shift: str, specialty: str | None, doctor_id: int | None):
    q = (
        clinic_scoped(db.query(Consultation), Consultation, user)
        .options(joinedload(Consultation.patient), joinedload(Consultation.doctor))
        .filter(Consultation.scheduled_at >= datetime(day.year, day.month, day.day),
                Consultation.scheduled_at < datetime(day.year, day.month, day.day) + timedelta(days=1),
                Consultation.consultation_type != "video",
                Consultation.status.in_(REMINDABLE))
    )
    if doctor_id:
        q = q.filter(Consultation.doctor_id == doctor_id)
    rows = q.order_by(Consultation.scheduled_at).all()
    rng = SHIFTS[shift]
    out = []
    for c in rows:
        if rng and not (rng[0] <= c.scheduled_at.hour < rng[1]):
            continue
        if specialty and (c.doctor.specialty if c.doctor else None) != specialty:
            continue
        out.append(c)
    return out


def _item(c: Consultation) -> dict:
    ph = c.patient.phone if c.patient else None
    return {
        "id": c.id, "time": c.scheduled_at.strftime("%H:%M"), "patient": c.patient.full_name if c.patient else None,
        "phone": ph, "has_phone": bool(ph and sum(ch.isdigit() for ch in ph) >= 9),
        "doctor": c.doctor.full_name if c.doctor else None, "specialty": c.doctor.specialty if c.doctor else c.specialty,
        "status": c.status, "last_sent": c.whatsapp_last_sent_at.isoformat() if c.whatsapp_last_sent_at else None,
    }


@router.get("/whatsapp/bulk/preview")
def preview(
    day: date, shift: str = Query("all", pattern="^(all|morning|afternoon)$"), specialty: str | None = None, doctor_id: int | None = None,
    user: User = Depends(_perm), _=_addon, db: Session = Depends(get_db),
):
    """Who would receive the reminder, with the rendered message of the first appointment as an example."""
    rows = _query(db, user, day, shift, specialty, doctor_id)
    cfg = reminder.whatsapp_config(db, user.clinic_id)
    example = reminder.render_message(cfg["template"], rows[0], _when(day)) if rows else ""
    return {
        "day": day.isoformat(), "template": cfg["template"], "example": example, "when": _when(day),
        "recipients": [_item(c) for c in rows],
        "specialties": sorted({d.specialty for d in _clinic_doctors(db, user.clinic_id).all() if d.specialty}),
        "doctors": [{"id": d.id, "name": d.full_name, "specialty": d.specialty} for d in _clinic_doctors(db, user.clinic_id)
                    .order_by(User.full_name).all()],
    }


class BulkSend(BaseModel):
    day: date
    shift: str = Field("all", pattern="^(all|morning|afternoon)$")
    specialty: str | None = None
    doctor_id: int | None = None
    consultation_ids: list[int] | None = Field(None, description="Subset chosen in the screen; omitted = everyone matching the filters")
    template: str | None = Field(None, max_length=1000, description="One-off message for this send; omitted = the clinic template")
    resend: bool = False   # also message those who already got a bulk message for this day


@router.post("/whatsapp/bulk/send", status_code=status.HTTP_202_ACCEPTED)
def send_bulk(
    p: BulkSend,
    request: Request,
    user: User = Depends(_perm),
    _=_addon,
    db: Session = Depends(get_db),
):
    rows = _query(db, user, p.day, p.shift, p.specialty, p.doctor_id)       # re-resolved server-side: the client cannot widen the audience
    if p.consultation_ids is not None:
        chosen = set(p.consultation_ids)
        rows = [c for c in rows if c.id in chosen]
    if not rows:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="No hay citas que cumplan esos filtros")
    if len(rows) > MAX_PER_SEND:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"Máximo {MAX_PER_SEND} mensajes por envío: acota por médico o turno")
    cfg = reminder.whatsapp_config(db, user.clinic_id)
    template = (p.template or cfg["template"]).strip()
    skipped = []
    eligible = []
    for c in rows:
        name = c.patient.full_name if c.patient else "?"
        phone = _normalize_e164(c.patient.phone if c.patient else None)
        if not phone:
            skipped.append({"id": c.id, "patient": name, "reason": "Sin teléfono"})
            continue
        if c.whatsapp_last_sent_at and c.whatsapp_last_sent_at.date() == date.today() and not p.resend:
            skipped.append({"id": c.id, "patient": name, "reason": "Ya recibió un mensaje hoy"})
            continue
        if c.whatsapp_last_queued_at and c.whatsapp_last_queued_at.date() == date.today() and not p.resend:
            skipped.append({"id": c.id, "patient": name, "reason": "Ya tiene un mensaje en cola hoy"})
            continue
        eligible.append((c, phone))
    doctor_name = (
        next((c.doctor.full_name for c, _phone in eligible if c.doctor), None)
        if p.doctor_id
        else None
    )
    parts = [x for x in (doctor_name, p.specialty, SHIFT_LABEL[p.shift]) if x]
    broadcast = WhatsappBroadcast(
        clinic_id=user.clinic_id,
        user_id=user.id,
        user_name=user.full_name,
        day=p.day.isoformat(),
        filters=" · ".join(parts),
        notification_group_id=str(uuid4()),
        total=len(rows),
        queued=len(eligible),
        skipped=len(skipped),
        status="queued" if eligible else "completed",
        sender_account=sender_snapshot(db, user.clinic_id),
    )
    db.add(broadcast)
    db.flush()
    clinic_timezone = getattr(user.clinic, "timezone", None) or "Europe/Madrid"
    request_id = request_id_for(request)
    for c, phone in eligible:
        enqueue_event(
            db,
            create_event(
                event_type="AppointmentReminderDue",
                tenant_id=str(user.clinic_id),
                request_id=request_id,
                producer="clinical_management",
                payload={
                    "appointment_id": str(c.id),
                    "reminder_kind": "manual",
                    "notification_group_id": broadcast.notification_group_id,
                    "channel": "whatsapp",
                    "recipient": {
                        "phone": phone,
                        "display_name": c.patient.full_name,
                        "preferred_language": c.patient.preferred_language,
                    },
                    "template_key": "appointment_reminder",
                    "message": reminder.render_message(
                        template,
                        c,
                        _when(p.day, c.patient.preferred_language),
                        c.patient.preferred_language,
                    ),
                    "clinic_name": getattr(user.clinic, "name", None) or get_settings().APP_BRAND_NAME,
                    "appointment_start_at": event_timestamp(c.scheduled_at),
                    "timezone": clinic_timezone,
                    "locale": c.patient.preferred_language,
                },
            ),
        )
        c.whatsapp_last_queued_at = datetime.utcnow()
    db.commit()
    return {
        "id": broadcast.id,
        "status": broadcast.status,
        "total": len(rows),
        "queued": len(eligible),
        "sent": 0,
        "failed_count": 0,
        "failed": [],
        "skipped_count": len(skipped),
        "skipped": skipped,
        "sender_account": broadcast.sender_account,
    }


@router.get("/whatsapp/bulk/jobs/{broadcast_id}")
def get_bulk_job(broadcast_id: int, user: User = Depends(_perm), _=_addon, db: Session = Depends(get_db)):
    result = broadcast_status(db, user.clinic_id, broadcast_id)
    if not result:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Envío no encontrado")
    return result


@router.get("/whatsapp/bulk/history")
def history(user: User = Depends(_perm), _=_addon, db: Session = Depends(get_db)):
    rows = clinic_scoped(db.query(WhatsappBroadcast), WhatsappBroadcast, user).order_by(WhatsappBroadcast.id.desc()).limit(30).all()
    return [{"id": r.id, "at": r.created_at.isoformat(), "by": r.user_name, "day": r.day, "filters": r.filters,
             "total": r.total, "sent": r.sent, "failed": r.failed, "queued": r.queued, "skipped": r.skipped,
             "status": r.status, "sender_account": r.sender_account} for r in rows]
