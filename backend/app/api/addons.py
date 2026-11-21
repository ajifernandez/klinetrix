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
    url: str | None = Field(None, description="Base URL of the clinic's whatsapp-reminder instance")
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
        "url": cfg["url"], "template": cfg["template"], "reminders_sent_24h": upcoming,
        "placeholders": ["{nombre}", "{especialidad}", "{cuando}", "{hora}", "{fecha}", "{enlace}"],
    }


@router.put("/whatsapp")
def set_whatsapp(
    payload: WhatsappConfig, user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    _: User = Depends(_manage), db: Session = Depends(get_db),
):
    row = _row(db, user)
    cfg = json.loads(row.config) if row.config else {}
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
    cfg = reminder.whatsapp_config(db, user.clinic_id)
    when = "hoy" if c.scheduled_at.date() == __import__("datetime").date.today() else f"el {c.scheduled_at:%d/%m}"
    if not reminder.send_whatsapp(cfg["url"], c.patient.phone, reminder.render_message(cfg["template"], c, when)):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="No se pudo enviar el WhatsApp")
    from app.services.billing import record_addon_usage

    record_addon_usage(db, user.clinic_id, reminder.WHATSAPP_ADDON)
    return {"sent": True}


@router.post("/whatsapp/test")
def test_whatsapp(
    payload: WhatsappTest, user: User = Depends(require_addon(reminder.WHATSAPP_ADDON)),
    _: User = Depends(_manage), db: Session = Depends(get_db),
):
    cfg = reminder.whatsapp_config(db, user.clinic_id)
    ok = reminder.send_whatsapp(cfg["url"], payload.phone, "✅ Mensaje de prueba de Telemed (recordatorios WhatsApp).")
    if not ok:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="No se pudo enviar: revisa la URL y que WhatsApp esté conectado")
    return {"sent": True}


@router.get("/whatsapp/status")
def whatsapp_status(user: User = Depends(require_addon(reminder.WHATSAPP_ADDON))):
    """Check if the internal WhatsApp service is connected.

    Calls the whatsapp-reminder container's /api/estado-auth endpoint
    to get the current connection state.
    """
    import os
    import urllib.request

    api_key = os.getenv("WHATSAPP_API_KEY", "")
    if not api_key:
        return {"connected": False, "detail": "WhatsApp API key no configurada"}

    internal_url = os.getenv("WHATSAPP_REMINDER_URL", "http://whatsapp-reminder:3000")
    try:
        req = urllib.request.Request(
            internal_url.rstrip("/") + "/api/estado-auth",
            headers={"X-API-Key": api_key},
            method="GET",
        )
        resp = urllib.request.urlopen(req, timeout=5)
        data = json.loads(resp.read().decode())
        estado = data.get("estado", "desconectado")
        return {
            "connected": estado in ("conectado", "conectando"),
            "estado": estado,
            "salud": data.get("salud"),
        }
    except Exception as exc:
        return {
            "connected": False,
            "estado": "indisponible",
            "detail": f"No se puede conectar al servicio: {exc}",
        }
