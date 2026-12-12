"""Clinic-facing add-on endpoints. Each is gated with require_addon(code), so only
clinics the superadmin enabled can use them."""
import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from app.core.permissions import require_addon, require_perm
from app.db.session import get_db
from app.models.addon import Addon, ClinicAddon, RETIRED_ADDON_CODES
from app.models.consultation import Consultation
from app.models.extras import WhatsappBroadcast, WhatsappClinicAccount, WhatsappMessageJob
from app.models.user import Patient, User
from app.services import reminder
from app.services.whatsapp_queue import (
    enqueue_message, sender_account_payload, sender_snapshot, sync_sender_account,
)

router = APIRouter()
_manage = require_perm("settings.manage")


@router.get("/catalog")
def public_addon_catalog(db: Session = Depends(get_db)):
    """Public, sellable add-ons and catalog prices used by the landing page."""
    rows = db.query(Addon).filter(
        Addon.is_active.is_(True), Addon.released.is_not(False)
    ).order_by(Addon.name).all()
    return [
        {
            "code": addon.code,
            "name": addon.name,
            "description": addon.description,
            "monthly_price": float(addon.monthly_price or 0),
            "pricing_model": addon.pricing_model,
            "included_units": addon.included_units or 0,
            "unit_price": float(addon.unit_price or 0),
            "unit_label": addon.unit_label,
        }
        for addon in rows if addon.code not in RETIRED_ADDON_CODES
    ]


class WhatsappConfig(BaseModel):
    template: str | None = Field(None, max_length=1000)


class WhatsappTest(BaseModel):
    phone: str


def _row(db: Session, user: User) -> ClinicAddon:
    row = (
        db.query(ClinicAddon)
        .filter(ClinicAddon.clinic_id == user.clinic_id, ClinicAddon.addon_code == reminder.WHATSAPP_ADDON)
        .first()
    )
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Add-on not configured")
    return row


@router.get("/whatsapp")
def get_whatsapp(user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), db: Session = Depends(get_db)):
    cfg = reminder.whatsapp_config(db, user.clinic_id)
    upcoming = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == user.clinic_id,
            Consultation.consultation_type != "video",
            Consultation.reminder_24h_sent_at.isnot(None),
        )
        .count()
    )
    from datetime import datetime as _dt

    from app.models.addon import Addon
    from app.services.billing import addon_units_used

    addon = db.query(Addon).filter(Addon.code == reminder.WHATSAPP_ADDON).first()
    account = db.query(WhatsappClinicAccount).filter_by(clinic_id=user.clinic_id).first()
    return {
        "messages_this_month": addon_units_used(user.clinic_id, reminder.WHATSAPP_ADDON, _dt.utcnow().strftime("%Y-%m"), db),
        "included_messages": addon.included_units if addon else 0,
        "extra_message_price": float(addon.unit_price or 0) if addon else 0,
        "template": cfg["template"], "reminders_sent_24h": upcoming,
        "placeholders": ["{nombre}", "{especialidad}", "{cuando}", "{hora}", "{fecha}", "{enlace}"],
        "whatsapp_account": sender_account_payload(account),
    }


@router.put("/whatsapp")
def set_whatsapp(
    payload: WhatsappConfig, user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    _: User = Depends(_manage), db: Session = Depends(get_db),
):
    row = _row(db, user)
    cfg = json.loads(row.config) if row.config else {}
    cfg.pop("url", None)  # discard legacy clinic URL; all traffic now uses the internal tenant manager
    for k, v in payload.model_dump(exclude_unset=True).items():
        cfg[k] = v
    row.config = json.dumps(cfg)
    db.commit()
    return {"detail": "saved"}


@router.post("/whatsapp/send/{consultation_id}", status_code=status.HTTP_202_ACCEPTED)
def send_now(
    consultation_id: int, user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), db: Session = Depends(get_db),
):
    """Send the reminder for one appointment right now (button in the agenda)."""
    from app.core.permissions import ensure_same_clinic, has_perm

    c = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), user)
    if c.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if not (has_perm(user, "consultations.manage") or c.doctor_id == user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
    if not (c.patient and c.patient.phone):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El paciente no tiene teléfono")
    from datetime import date

    cfg = reminder.whatsapp_config(db, c.clinic_id)
    when = "hoy" if c.scheduled_at.date() == date.today() else f"el {c.scheduled_at:%d/%m}"
    broadcast = WhatsappBroadcast(
        clinic_id=c.clinic_id,
        user_id=user.id,
        user_name=user.full_name,
        day=c.scheduled_at.date().isoformat(),
        filters="Envío individual",
        total=1,
        queued=1,
        status="queued",
        sender_account=sender_snapshot(db, c.clinic_id),
    )
    db.add(broadcast)
    db.flush()
    job, _ = enqueue_message(
        db,
        clinic_id=c.clinic_id,
        phone=c.patient.phone,
        message=reminder.render_message(cfg["template"], c, when),
        message_type="manual",
        requested_by_user_id=user.id,
        consultation_id=c.id,
        broadcast_id=broadcast.id,
        dedupe_key=f"manual:{broadcast.id}:{c.id}",
    )
    db.commit()
    return {"queued": True, "broadcast_id": broadcast.id, "message_id": job.id}


@router.post("/whatsapp/test")
def test_whatsapp(
    payload: WhatsappTest, user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    _: User = Depends(_manage), db: Session = Depends(get_db),
):
    if user.clinic_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="El usuario no pertenece a una clínica")
    result = reminder.send_whatsapp_result(user.clinic_id, payload.phone, "✅ Mensaje de prueba de Telemed (recordatorios WhatsApp).")
    if not result.get("ok"):
        raise HTTPException(result.get("status_code", status.HTTP_502_BAD_GATEWAY), detail=result.get("error"))
    sync_sender_account(db, user.clinic_id, "connected", result.get("sender"))
    db.commit()
    return {"sent": True}


@router.get("/whatsapp/jobs")
def whatsapp_jobs(
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    _: User = Depends(require_perm("consultations.manage")),
    db: Session = Depends(get_db),
):
    """Recent tenant-scoped job status without returning recipient numbers or message content."""
    video_consultations = db.query(Consultation.id).filter(
        Consultation.clinic_id == user.clinic_id,
        Consultation.consultation_type == "video",
    )
    visible_jobs = or_(
        WhatsappMessageJob.consultation_id.is_(None),
        ~WhatsappMessageJob.consultation_id.in_(video_consultations),
    )
    counts = dict(
        db.query(WhatsappMessageJob.status, func.count(WhatsappMessageJob.id))
        .filter(WhatsappMessageJob.clinic_id == user.clinic_id, visible_jobs)
        .group_by(WhatsappMessageJob.status)
        .all()
    )
    rows = (
        db.query(WhatsappMessageJob, Consultation, Patient, User)
        .outerjoin(Consultation, and_(
            Consultation.id == WhatsappMessageJob.consultation_id,
            Consultation.clinic_id == WhatsappMessageJob.clinic_id,
        ))
        .outerjoin(Patient, and_(
            Patient.id == Consultation.patient_id,
            Patient.clinic_id == WhatsappMessageJob.clinic_id,
        ))
        .outerjoin(User, and_(
            User.id == WhatsappMessageJob.requested_by_user_id,
        ))
        .filter(WhatsappMessageJob.clinic_id == user.clinic_id, visible_jobs)
        .order_by(WhatsappMessageJob.created_at.desc(), WhatsappMessageJob.id.desc())
        .limit(limit)
        .all()
    )
    return {
        "counts": {"queued": counts.get("queued", 0), "processing": counts.get("processing", 0), "sent": counts.get("sent", 0), "failed": counts.get("failed", 0)},
        "sender_account": sender_snapshot(db, user.clinic_id),
        "jobs": [
            {
                "id": job.id,
                "type": job.message_type,
                "status": job.status,
                "patient": patient.full_name if patient else "Paciente",
                "appointment_at": consultation.scheduled_at.isoformat() if consultation and consultation.scheduled_at else None,
                "requested_by": requester.full_name if requester else "Sistema",
                "attempts": job.attempts,
                "max_attempts": job.max_attempts,
                "sent_at": job.sent_at.isoformat() if job.sent_at else None,
                "last_error": job.last_error,
                "created_at": job.created_at.isoformat() if job.created_at else None,
            }
            for job, consultation, patient, requester in rows
        ],
    }


def _whatsapp_request(user: User, operation: str, method: str | None = None):
    if user.clinic_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="El usuario no pertenece a una clínica")
    try:
        return reminder.whatsapp_service_request(user.clinic_id, operation, method=method)
    except reminder.WhatsAppServiceError as exc:
        raise HTTPException(exc.status_code, detail=str(exc)) from exc


@router.post("/whatsapp/connect")
def connect_whatsapp(
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), _: User = Depends(_manage), db: Session = Depends(get_db),
):
    """Start or resume the WhatsApp session belonging to the authenticated clinic."""
    result = _whatsapp_request(user, "connect", "POST")
    account = sync_sender_account(
        db, user.clinic_id, result.get("state", "connecting"), result.get("sender"), result.get("connectedAt")
    )
    db.commit()
    result.pop("sender", None)
    result.update(sender_account_payload(account))
    return result


@router.get("/whatsapp/status")
def whatsapp_status(
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), _: User = Depends(_manage), db: Session = Depends(get_db),
):
    """Return only this clinic's current status and QR, if one is active."""
    result = _whatsapp_request(user, "status", "GET")
    account = sync_sender_account(
        db, user.clinic_id, result.get("state", "not_linked"), result.get("sender"), result.get("connectedAt")
    )
    db.commit()
    result.pop("sender", None)  # raw WhatsApp identifiers stay server-side
    result.update(sender_account_payload(account))
    return result


@router.delete("/whatsapp/disconnect")
def disconnect_whatsapp(
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), _: User = Depends(_manage), db: Session = Depends(get_db),
):
    """Disconnect and remove only the authenticated clinic's persisted session."""
    result = _whatsapp_request(user, "session", "DELETE")
    account = db.query(WhatsappClinicAccount).filter_by(clinic_id=user.clinic_id).first()
    if account:
        account.sender_number_encrypted = None
        account.sender_name_encrypted = None
        account.connected_at = None
        account.state = "not_linked"
    pending = db.query(WhatsappMessageJob).filter(
        WhatsappMessageJob.clinic_id == user.clinic_id,
        WhatsappMessageJob.status == "queued",
    ).all()
    broadcast_ids = {job.broadcast_id for job in pending if job.broadcast_id}
    for job in pending:
        job.status = "failed"
        job.last_error = "Envío cancelado al desvincular WhatsApp."
    from app.services.whatsapp_queue import _refresh_broadcast

    for broadcast_id in broadcast_ids:
        _refresh_broadcast(db, broadcast_id)
    db.commit()
    return result
