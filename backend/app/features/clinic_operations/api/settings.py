"""Clinic settings endpoints owned by clinic operations."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.permissions import require_perm
from app.db.session import get_db
from app.features.clinic_operations.application.clinics import (
    ClinicNotAssignedError,
    get_clinic,
)
from app.features.identity.dependencies import get_current_user
from app.models.clinic import Clinic
from app.models.user import User

router = APIRouter()


def _my_clinic(db: Session, user: User) -> Clinic:
    try:
        return get_clinic(db, user.clinic_id)
    except ClinicNotAssignedError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


class ClinicSettings(BaseModel):
    name: str | None = None
    legal_name: str | None = None
    tax_id: str | None = None
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    logo_url: str | None = None
    primary_color: str | None = None
    invoice_prefix: str | None = None
    default_tax_pct: float | None = None
    email_invoices: bool | None = None
    # Postmark multi-tenant email config
    postmark_server_token: str | None = None
    from_email: str | None = None
    from_name: str | None = None
    reply_to_email: str | None = None
    custom_domain_verified: bool | None = None
    agenda_start_hour: int | None = Field(None, ge=0, le=23)
    agenda_end_hour: int | None = Field(None, ge=1, le=24)
    slot_minutes: int | None = Field(None, ge=5, le=120)


def _clinic_out(clinic: Clinic) -> dict:
    return {
        "id": clinic.id,
        "name": clinic.name,
        "slug": clinic.slug,
        "legal_name": clinic.legal_name,
        "tax_id": clinic.tax_id,
        "address": clinic.address,
        "phone": clinic.phone,
        "email": clinic.email,
        "logo_url": clinic.logo_url,
        "primary_color": clinic.primary_color,
        "invoice_prefix": clinic.invoice_prefix or "F",
        "default_tax_pct": float(clinic.default_tax_pct or 0),
        "email_invoices": bool(clinic.email_invoices),
        "postmark_server_token": clinic.postmark_server_token,
        "from_email": clinic.from_email,
        "from_name": clinic.from_name,
        "reply_to_email": clinic.reply_to_email,
        "custom_domain_verified": clinic.custom_domain_verified,
        "agenda_start_hour": (
            clinic.agenda_start_hour if clinic.agenda_start_hour is not None else 8
        ),
        "agenda_end_hour": (
            clinic.agenda_end_hour if clinic.agenda_end_hour is not None else 21
        ),
        "slot_minutes": clinic.slot_minutes or 30,
    }


@router.get("/settings")
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _clinic_out(_my_clinic(db, user))


@router.patch("/settings")
def update_settings(
    payload: ClinicSettings,
    user: User = Depends(require_perm("settings.manage")),
    db: Session = Depends(get_db),
):
    clinic = _my_clinic(db, user)
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key in ("name", "agenda_start_hour", "agenda_end_hour", "slot_minutes") and not value:
            continue
        if key == "logo_url":
            continue  # managed by /clinic/logo
        setattr(clinic, key, value)
    db.commit()
    db.refresh(clinic)
    return _clinic_out(clinic)


__all__ = ["ClinicSettings", "get_settings", "router", "update_settings"]