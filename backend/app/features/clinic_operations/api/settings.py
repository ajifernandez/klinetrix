"""Clinic settings endpoints owned by clinic operations."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from app.core.permissions import require_perm
from app.core.clinic_config import (
    ALL_MODULES,
    CLINIC_PROFILES,
    CLINIC_TYPES,
    DEFAULT_MODULES_BY_CLINIC_TYPE,
    MODULE_CATALOG,
    ClinicType,
    clinic_profile_options,
    clinic_type_for_specialties,
    default_modules_for_specialties,
    module_overrides_for_modules,
    normalize_module_overrides,
    resolve_modules,
    validate_available_specialties,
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
    from_email: EmailStr | None = None
    from_name: str | None = None
    reply_to_email: EmailStr | None = None
    agenda_start_hour: int | None = Field(None, ge=0, le=23)
    agenda_end_hour: int | None = Field(None, ge=1, le=24)
    slot_minutes: int | None = Field(None, ge=5, le=120)

    @field_validator("from_email", "reply_to_email", mode="before")
    @classmethod
    def normalize_optional_sender_email(cls, value):
        if value is None or isinstance(value, str) and not value.strip():
            return None
        return value


class ClinicConfigUpdate(BaseModel):
    clinic_type: ClinicType | None = None
    enabled_modules: list[str] | None = None
    clinic_specialties: list[str] | None = None
    module_overrides: dict[str, list[str]] | None = None

    @field_validator("clinic_specialties")
    @classmethod
    def validate_specialties(cls, specialties: list[str] | None) -> list[str] | None:
        if specialties is None:
            return None
        return validate_available_specialties(specialties)

    @field_validator("enabled_modules")
    @classmethod
    def validate_modules(cls, modules: list[str] | None) -> list[str] | None:
        if modules is None:
            return None
        if len(modules) != len(set(modules)) or not set(modules).issubset(ALL_MODULES):
            raise ValueError("La lista contiene módulos duplicados o desconocidos.")
        return modules

    @field_validator("module_overrides")
    @classmethod
    def validate_module_overrides(cls, overrides: dict | None) -> dict | None:
        if overrides is None:
            return None
        return normalize_module_overrides(overrides)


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
        "postmark_server_token_configured": bool(clinic.postmark_server_token),
        "from_email": clinic.from_email,
        "from_name": clinic.from_name,
        "reply_to_email": clinic.reply_to_email,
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
    specialties = list(clinic.clinic_specialties or [])
    overrides = normalize_module_overrides(clinic.module_overrides or {})
    return {
        "clinic_type": clinic_type,
        "clinic_specialties": specialties,
        "module_overrides": overrides,
        "enabled_modules": list(
            modules if modules is not None else resolve_modules(specialties, overrides, clinic_type)
        ),
        "default_modules": {
            key: list(modules)
            for key, modules in DEFAULT_MODULES_BY_CLINIC_TYPE.items()
        },
        "clinic_types": [
            {"value": key, **details}
            for key, details in CLINIC_TYPES.items()
            if CLINIC_PROFILES[key]["availability"] == "available"
        ],
        "clinic_profiles": clinic_profile_options(),
        "module_catalog": MODULE_CATALOG,
        "available_profiles": [
            profile["code"]
            for profile in CLINIC_PROFILES.values()
            if profile["availability"] == "available"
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

    old_type = clinic.clinic_type or ClinicType.GENERAL_MEDICINE.value
    old_specialties = list(clinic.clinic_specialties or [])
    old_modules = list(clinic.enabled_modules or [])
    new_type = data.get("clinic_type", old_type)
    if isinstance(new_type, ClinicType):
        new_type = new_type.value
    if new_type not in CLINIC_PROFILES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Tipo de clínica no válido.")

    if "clinic_specialties" in data:
        specialties = data["clinic_specialties"]
    elif "clinic_type" in data and new_type != old_type:
        specialties = [] if new_type == ClinicType.POLYCLINIC.value else [new_type]
    else:
        specialties = old_specialties
    try:
        specialties = validate_available_specialties(specialties)
    except ValueError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    new_type = clinic_type_for_specialties(specialties, new_type)
    defaults = default_modules_for_specialties(specialties, new_type)

    overrides = normalize_module_overrides(
        data.get("module_overrides", clinic.module_overrides or {})
    )
    if "enabled_modules" in data:
        modules = (
            data["enabled_modules"]
            if data["enabled_modules"] is not None
            else defaults
        )
        overrides = module_overrides_for_modules(specialties, modules, new_type)
    else:
        modules = resolve_modules(specialties, overrides, new_type)

    clinic.clinic_type = new_type
    clinic.clinic_specialties = specialties
    clinic.module_overrides = overrides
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
        details=(
            f"clinic_type={old_type}->{new_type}; "
            f"clinic_specialties_changed={old_specialties != specialties}; "
            f"enabled_modules_changed={old_modules != modules}"
        ),
    )
    db.refresh(clinic)
    return _config_out(clinic)


__all__ = [
    "ClinicConfigUpdate", "ClinicSettings", "get_clinic_config", "get_settings",
    "router", "update_clinic_config", "update_settings",
]