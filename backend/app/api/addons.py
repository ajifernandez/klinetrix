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
    return {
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
