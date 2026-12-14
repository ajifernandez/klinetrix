"""Clinic settings endpoints owned by clinic operations."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.core.permissions import require_perm
from app.core.clinic_config import (
    ALL_MODULES,
    CLINIC_TYPES,
    DEFAULT_MODULES_BY_CLINIC_TYPE,
    ClinicType,
    default_modules_for,
)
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


class ClinicConfigUpdate(BaseModel):
    clinic_type: ClinicType | None = None
    enabled_modules: list[str] | None = None

    @field_validator("enabled_modules")
    @classmethod
    def validate_modules(cls, modules: list[str] | None) -> list[str] | None:
        if modules is None:
            return None
        if len(modules) != len(set(modules)) or not set(modules).issubset(ALL_MODULES):
            raise ValueError("La lista contiene módulos duplicados o desconocidos.")
        return modules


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


def _config_out(clinic: Clinic) -> dict:
    clinic_type = clinic.clinic_type or ClinicType.GENERAL_MEDICINE.value
    modules = clinic.enabled_modules
    return {
        "clinic_type": clinic_type,
        "enabled_modules": list(
            modules if modules is not None else default_modules_for(clinic_type)
        ),
        "default_modules": {
            key: list(modules)
            for key, modules in DEFAULT_MODULES_BY_CLINIC_TYPE.items()
        },
        "clinic_types": [
            {"value": key, **details} for key, details in CLINIC_TYPES.items()
        ],
        "available_modules": sorted(ALL_MODULES),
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


@router.get("/config")
def get_clinic_config(
    user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)
):
    return _config_out(_my_clinic(db, user))


@router.patch("/config")
def update_clinic_config(
    payload: ClinicConfigUpdate,
    user: User = Depends(require_perm("settings.manage")),
    db: Session = Depends(get_db),
):
    clinic = _my_clinic(db, user)
    data = payload.model_dump(exclude_unset=True)
    if not data:
        return _config_out(clinic)

    new_type = data.get("clinic_type", clinic.clinic_type or ClinicType.GENERAL_MEDICINE.value)
    if isinstance(new_type, ClinicType):
        new_type = new_type.value
    if new_type not in CLINIC_TYPES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Tipo de clínica no válido.")
    if "enabled_modules" in data:
        modules = (
            data["enabled_modules"]
            if data["enabled_modules"] is not None
            else default_modules_for(new_type)
        )
    elif "clinic_type" in data and new_type != clinic.clinic_type:
        modules = default_modules_for(new_type)
    else:
        modules = list(clinic.enabled_modules or default_modules_for(new_type))

    old_type = clinic.clinic_type
    old_modules = list(clinic.enabled_modules or [])
    clinic.clinic_type = new_type
    clinic.enabled_modules = modules
    db.commit()
    from app.services.audit import log_access

    log_access(
        db,
        action="clinic_config_updated",
        resource_type="clinic",
        resource_id=clinic.id,
        user_id=user.id,
        user_email=user.email,
        clinic_id=clinic.id,
        details=f"clinic_type={old_type}->{new_type}; enabled_modules_changed={old_modules != modules}",
    )
    db.refresh(clinic)
    return _config_out(clinic)


__all__ = [
    "ClinicConfigUpdate", "ClinicSettings", "get_clinic_config", "get_settings",
    "router", "update_clinic_config", "update_settings",
]