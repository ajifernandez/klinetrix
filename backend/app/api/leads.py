"""Public demo-request form (landing -> /contact) and the superadmin inbox."""
import logging
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.billing import _require_superadmin
from app.core.clinic_config import ClinicType
from app.db.session import get_db
from app.models.lead import DemoRequest
from app.services.email import get_email_service
from app.services.redis_store import store

public_router = APIRouter()
admin_router = APIRouter()
_log = logging.getLogger(__name__)

DEMO_REQUESTS_PER_HOUR = 5


class DemoRequestIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    clinic_name: str | None = Field(None, max_length=120)
    email: EmailStr
    clinic_type: ClinicType = ClinicType.GENERAL_MEDICINE
    phone: str | None = Field(None, max_length=30)
    message: str | None = Field(None, max_length=1000)
    contact_consent: bool = False
    website: str | None = None  # honeypot: real users never fill it


def _notify(lead_id: int, name: str, clinic: str | None, email: str, phone: str | None, message: str | None) -> None:
    to = os.getenv("DEMO_REQUEST_NOTIFY_EMAIL", "").strip()
    if not to:
        _log.warning("Demo request %s stored but DEMO_REQUEST_NOTIFY_EMAIL is not set: nobody was notified", lead_id)
        return
    try:
        svc = get_email_service()
        if hasattr(svc, "send_demo_request_notification"):
            svc.send_demo_request_notification(to, name, clinic, email, phone, message)
    except Exception:  # noqa: BLE001
        _log.exception("Demo request %s notification failed", lead_id)


@public_router.post("/demo-request", status_code=201)
def create_demo_request(body: DemoRequestIn, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    if body.website:  # bot: pretend it worked
        return {"ok": True}
    if not body.contact_consent:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Debes aceptar que te contactemos para la demo")
    ip = request.client.host if request.client else "unknown"
    if store.increment_with_expiry(f"demo_request:{ip}", ttl=3600) > DEMO_REQUESTS_PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="Demasiadas solicitudes. Inténtalo más tarde.")
    lead = DemoRequest(name=body.name.strip(), clinic_name=body.clinic_name, email=str(body.email), phone=body.phone,
                       message=body.message, clinic_type=body.clinic_type.value, contact_consent=True)
    db.add(lead)
    db.commit()
    db.refresh(lead)
    background.add_task(_notify, lead.id, lead.name, lead.clinic_name, lead.email, lead.phone, lead.message)
    return {"ok": True}


@admin_router.get("/demo-requests")
def list_demo_requests(db: Session = Depends(get_db), _=Depends(_require_superadmin)):
    rows = db.query(DemoRequest).order_by(DemoRequest.created_at.desc()).limit(200).all()
    return [{"id": r.id, "name": r.name, "clinic_name": r.clinic_name, "email": r.email, "phone": r.phone,
             "message": r.message, "clinic_type": r.clinic_type, "status": r.status,
             "created_at": r.created_at.isoformat()} for r in rows]


class DemoRequestStatus(BaseModel):
    status: str = Field(pattern="^(new|contacted|closed)$")


@admin_router.patch("/demo-requests/{lead_id}")
def update_demo_request(lead_id: int, body: DemoRequestStatus, db: Session = Depends(get_db), _=Depends(_require_superadmin)):
    r = db.query(DemoRequest).filter(DemoRequest.id == lead_id).first()
    if not r:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    r.status = body.status
    db.commit()
    return {"id": r.id, "status": r.status}
