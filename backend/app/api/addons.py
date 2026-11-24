"""Clinic-facing add-on endpoints. Each is gated with require_addon(code), so only
clinics the superadmin enabled can use them."""
import json

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.permissions import require_addon, require_perm
from app.db.session import get_db
from app.models.addon import ClinicAddon
from app.models.consultation import Consultation
from app.models.user import User
from app.services import reminder

router = APIRouter()
_manage = require_perm("settings.manage")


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
        .filter(Consultation.clinic_id == user.clinic_id, Consultation.reminder_24h_sent_at.isnot(None))
        .count()
    )
    from datetime import datetime as _dt

    from app.models.addon import Addon
    from app.services.billing import addon_units_used

    addon = db.query(Addon).filter(Addon.code == reminder.WHATSAPP_ADDON).first()
    return {
        "messages_this_month": addon_units_used(user.clinic_id, reminder.WHATSAPP_ADDON, _dt.utcnow().strftime("%Y-%m"), db),
        "included_messages": addon.included_units if addon else 0,
        "extra_message_price": float(addon.unit_price or 0) if addon else 0,
        "template": cfg["template"], "reminders_sent_24h": upcoming,
        "placeholders": ["{nombre}", "{especialidad}", "{cuando}", "{hora}", "{fecha}", "{enlace}"],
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


@router.post("/whatsapp/send/{consultation_id}")
def send_now(
    consultation_id: int, user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), db: Session = Depends(get_db),
):
    """Send the reminder for one appointment right now (button in the agenda)."""
    from app.core.permissions import ensure_same_clinic, has_perm

    c = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), user)
    if not (has_perm(user, "consultations.manage") or c.doctor_id == user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
    if not (c.patient and c.patient.phone):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El paciente no tiene teléfono")
    cfg = reminder.whatsapp_config(db, c.clinic_id)
    when = "hoy" if c.scheduled_at.date() == __import__("datetime").date.today() else f"el {c.scheduled_at:%d/%m}"
    if not reminder.send_whatsapp(c.clinic_id, c.patient.phone, reminder.render_message(cfg["template"], c, when)):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="No se pudo enviar el WhatsApp")
    from app.services.billing import record_addon_usage

    record_addon_usage(db, c.clinic_id, reminder.WHATSAPP_ADDON)
    return {"sent": True}


@router.post("/whatsapp/test")
def test_whatsapp(
    payload: WhatsappTest, user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    _: User = Depends(_manage), db: Session = Depends(get_db),
):
    if user.clinic_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="El usuario no pertenece a una clínica")
    ok = reminder.send_whatsapp(user.clinic_id, payload.phone, "✅ Mensaje de prueba de Telemed (recordatorios WhatsApp).")
    if not ok:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="No se pudo enviar: comprueba que WhatsApp esté conectado")
    return {"sent": True}


def _whatsapp_request(user: User, operation: str, method: str | None = None):
    if user.clinic_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="El usuario no pertenece a una clínica")
    try:
        return reminder.whatsapp_service_request(user.clinic_id, operation, method=method)
    except reminder.WhatsAppServiceError as exc:
        raise HTTPException(exc.status_code, detail=str(exc)) from exc


@router.post("/whatsapp/connect")
def connect_whatsapp(
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), _: User = Depends(_manage),
):
    """Start or resume the WhatsApp session belonging to the authenticated clinic."""
    return _whatsapp_request(user, "connect", "POST")


@router.get("/whatsapp/status")
def whatsapp_status(
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), _: User = Depends(_manage),
):
    """Return only this clinic's current status and QR, if one is active."""
    return _whatsapp_request(user, "status", "GET")


@router.delete("/whatsapp/disconnect")
def disconnect_whatsapp(
    user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)), _: User = Depends(_manage),
):
    """Disconnect and remove only the authenticated clinic's persisted session."""
    return _whatsapp_request(user, "session", "DELETE")
