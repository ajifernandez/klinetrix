"""Clinic-facing add-on endpoints. Each is gated with require_addon(code), so only
clinics the superadmin enabled can use them."""
import json
from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.addon_catalog import BLOCKED_ADDON_CODES
from app.core.permissions import require_addon, require_perm
from app.db.session import get_db
from app.core.security import decrypt_data
from app.features.notifications.domain.models import NotificationDelivery
from app.messaging.context import request_id_for
from app.messaging.events import create_event, event_timestamp
from app.messaging.outbox import enqueue_event
from app.models.addon import Addon, ClinicAddon
from app.models.clinic import Clinic
from app.models.consultation import Consultation
from app.models.extras import WhatsappBroadcast, WhatsappClinicAccount, WhatsappMessageJob
from app.models.user import User
from app.services import reminder
from app.services.reminder import _normalize_e164
from app.services.whatsapp_queue import (
    sender_account_payload,
    sender_snapshot,
    sync_sender_account,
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
        for addon in rows if addon.code not in BLOCKED_ADDON_CODES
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
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.tenant_id == str(user.clinic_id),
            NotificationDelivery.channel == "whatsapp",
            NotificationDelivery.status == "sent",
            NotificationDelivery.sent_at >= datetime.utcnow() - timedelta(hours=24),
        )
        .count()
    )
    from app.models.addon import Addon
    from app.services.billing import addon_units_used

    addon = db.query(Addon).filter(Addon.code == reminder.WHATSAPP_ADDON).first()
    account = db.query(WhatsappClinicAccount).filter_by(clinic_id=user.clinic_id).first()
    return {
        "messages_this_month": addon_units_used(user.clinic_id, reminder.WHATSAPP_ADDON, datetime.utcnow().strftime("%Y-%m"), db),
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
    consultation_id: int,
    request: Request,
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    db: Session = Depends(get_db),
):
    """Send the reminder for one appointment right now (button in the agenda)."""
    from app.core.permissions import ensure_same_clinic, has_perm

    c = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), user)
    if c.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if not (has_perm(user, "consultations.manage") or c.doctor_id == user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
    phone = _normalize_e164(c.patient.phone if c.patient else None)
    if not phone:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El paciente no tiene teléfono")
    cfg = reminder.whatsapp_config(db, c.clinic_id)
    when = "hoy" if c.scheduled_at.date() == datetime.utcnow().date() else f"el {c.scheduled_at:%d/%m}"
    group_id = str(uuid4())
    broadcast = WhatsappBroadcast(
        clinic_id=c.clinic_id,
        user_id=user.id,
        user_name=user.full_name,
        day=c.scheduled_at.date().isoformat(),
        filters="Envío individual",
        notification_group_id=group_id,
        total=1,
        queued=1,
        status="queued",
        sender_account=sender_snapshot(db, c.clinic_id),
    )
    db.add(broadcast)
    db.flush()
    event = create_event(
        event_type="AppointmentReminderDue",
        tenant_id=str(c.clinic_id),
        request_id=request_id_for(request),
        producer="clinical_management",
        payload={
            "appointment_id": str(c.id),
            "reminder_kind": "manual",
            "notification_group_id": group_id,
            "channel": "whatsapp",
            "recipient": {
                "phone": phone,
                "display_name": c.patient.full_name,
                "preferred_language": c.patient.preferred_language,
            },
            "template_key": "appointment_reminder",
            "message": reminder.render_message(cfg["template"], c, when),
            "clinic_name": getattr(getattr(c, "clinic", None), "name", None) or get_settings().APP_BRAND_NAME,
            "appointment_start_at": event_timestamp(c.scheduled_at),
            "timezone": getattr(getattr(c, "clinic", None), "timezone", None) or "Europe/Madrid",
            "locale": c.patient.preferred_language,
        },
    )
    enqueue_event(
        db,
        event,
    )
    c.whatsapp_last_queued_at = datetime.utcnow()
    db.commit()
    return {
        "queued": True,
        "broadcast_id": broadcast.id,
        "message_id": event.event_id,
    }


@router.post("/whatsapp/test")
def test_whatsapp(
    payload: WhatsappTest,
    request: Request,
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    _: User = Depends(_manage), db: Session = Depends(get_db),
):
    if user.clinic_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="El usuario no pertenece a una clínica")
    phone = _normalize_e164(payload.phone)
    if not phone:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Teléfono no válido")
    clinic = db.query(Clinic).filter_by(id=user.clinic_id).first()
    enqueue_event(
        db,
        create_event(
            event_type="WhatsAppTestMessageRequested",
            tenant_id=str(user.clinic_id),
            request_id=request_id_for(request),
            producer="backoffice_monolith",
            actor_user_id=str(user.id),
            payload={
                "recipient": {"phone": phone},
                "message": f"✅ Mensaje de prueba de {get_settings().APP_BRAND_NAME} (recordatorios WhatsApp).",
                "clinic_name": clinic.name if clinic and clinic.name else get_settings().APP_BRAND_NAME,
            },
        ),
    )
    db.commit()
    return {"sent": False, "queued": True}


@router.get("/whatsapp/jobs")
def whatsapp_jobs(
    limit: int = Query(20, ge=1, le=100),
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    _: User = Depends(require_perm("consultations.manage")),
    db: Session = Depends(get_db),
):
    """Show delivery status without querying patient or appointment tables."""
    status_names = ("queued", "processing", "sent", "failed")
    legacy_counts = dict(
        db.query(WhatsappMessageJob.status, func.count(WhatsappMessageJob.id))
        .filter(WhatsappMessageJob.clinic_id == user.clinic_id)
        .group_by(WhatsappMessageJob.status)
        .all()
    )
    delivery_counts = dict(
        db.query(
            NotificationDelivery.status,
            func.count(NotificationDelivery.id),
        )
        .filter(
            NotificationDelivery.tenant_id == str(user.clinic_id),
            NotificationDelivery.channel == "whatsapp",
        )
        .group_by(NotificationDelivery.status)
        .all()
    )
    counts = {
        status_name: legacy_counts.get(status_name, 0)
        + delivery_counts.get(status_name, 0)
        for status_name in status_names
    }
    jobs = []
    deliveries = (
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.tenant_id == str(user.clinic_id),
            NotificationDelivery.channel == "whatsapp",
        )
        .order_by(NotificationDelivery.created_at.desc(), NotificationDelivery.id.desc())
        .limit(limit)
        .all()
    )
    for delivery in deliveries:
        try:
            patient_name = (
                decrypt_data(delivery.recipient_label_encrypted)
                if delivery.recipient_label_encrypted
                else "Paciente"
            )
        except Exception:  # noqa: BLE001 - malformed/rotated key must not hide state
            patient_name = "Paciente"
        appointment_at = None
        if delivery.payload_encrypted:
            try:
                appointment_at = json.loads(
                    decrypt_data(delivery.payload_encrypted)
                ).get("appointment_start_at")
            except Exception:  # noqa: BLE001 - keep status readable after a key rotation
                appointment_at = None
        jobs.append(
            {
                "id": delivery.id,
                "type": delivery.source_event_type,
                "status": delivery.status,
                "patient": patient_name,
                "appointment_at": appointment_at,
                "requested_by": "Sistema",
                "attempts": delivery.attempts,
                "max_attempts": delivery.max_attempts,
                "sent_at": delivery.sent_at.isoformat() if delivery.sent_at else None,
                "last_error": delivery.last_error,
                "created_at": delivery.created_at.isoformat() if delivery.created_at else None,
            }
        )

    legacy_jobs = (
        db.query(WhatsappMessageJob)
        .filter(WhatsappMessageJob.clinic_id == user.clinic_id)
        .order_by(WhatsappMessageJob.created_at.desc(), WhatsappMessageJob.id.desc())
        .limit(limit)
        .all()
    )
    for job in legacy_jobs:
        jobs.append(
            {
                "id": job.id,
                "type": job.message_type,
                "status": job.status,
                "patient": "Paciente",
                "appointment_at": None,
                "requested_by": "Usuario" if job.requested_by_user_id else "Sistema",
                "attempts": job.attempts,
                "max_attempts": job.max_attempts,
                "sent_at": job.sent_at.isoformat() if job.sent_at else None,
                "last_error": job.last_error,
                "created_at": job.created_at.isoformat() if job.created_at else None,
            }
        )
    jobs.sort(key=lambda job: job["created_at"] or "", reverse=True)
    return {
        "counts": counts,
        "sender_account": sender_snapshot(db, user.clinic_id),
        "jobs": jobs[:limit],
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
