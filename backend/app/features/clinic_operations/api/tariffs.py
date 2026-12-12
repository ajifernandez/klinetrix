"""Clinic service and private consultation tariff endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.permissions import (
    clinic_scoped,
    ensure_same_clinic,
    is_video_consultation_service,
    require_perm,
)
from app.db.session import get_db
from app.features.identity.dependencies import get_current_user
from app.models.clinic_ops import ClinicService, PrivateConsultationRate
from app.models.user import User

router = APIRouter()


class ServiceIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    specialty: str | None = None
    price: float = Field(ge=0)
    tax_pct: float = Field(0, ge=0, le=100)
    duration_minutes: int = 30
    first_visit_discount_pct: float | None = None
    is_active: bool = True


class ServiceUpdate(BaseModel):
    name: str | None = None
    specialty: str | None = None
    price: float | None = Field(None, ge=0)
    tax_pct: float | None = Field(None, ge=0, le=100)
    duration_minutes: int | None = None
    first_visit_discount_pct: float | None = None
    is_active: bool | None = None


def _service_out(service: ClinicService) -> dict:
    return {
        "id": service.id,
        "name": service.name,
        "specialty": service.specialty,
        "price": float(service.price),
        "tax_pct": float(service.tax_pct),
        "duration_minutes": service.duration_minutes,
        "is_active": service.is_active,
        "first_visit_discount_pct": (
            float(service.first_visit_discount_pct)
            if service.first_visit_discount_pct is not None
            else None
        ),
    }


@router.get("/services")
def list_services(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = clinic_scoped(db.query(ClinicService), ClinicService, user).order_by(
        ClinicService.name
    ).all()
    return [_service_out(service) for service in rows]


@router.post("/services", status_code=201)
def create_service(
    payload: ServiceIn,
    user: User = Depends(require_perm("services.manage")),
    db: Session = Depends(get_db),
):
    if is_video_consultation_service(payload.name):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    service = ClinicService(**payload.model_dump(), clinic_id=user.clinic_id)
    db.add(service)
    db.commit()
    db.refresh(service)
    return _service_out(service)


@router.patch("/services/{service_id}")
def update_service(
    service_id: int,
    payload: ServiceUpdate,
    user: User = Depends(require_perm("services.manage")),
    db: Session = Depends(get_db),
):
    service = ensure_same_clinic(
        db.query(ClinicService).filter(ClinicService.id == service_id).first(), user
    )
    updates = payload.model_dump(exclude_unset=True)
    if is_video_consultation_service(updates.get("name", service.name)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    for key, value in updates.items():
        setattr(service, key, value)
    db.commit()
    db.refresh(service)
    return _service_out(service)


@router.delete("/services/{service_id}")
def delete_service(
    service_id: int,
    user: User = Depends(require_perm("services.manage")),
    db: Session = Depends(get_db),
):
    service = ensure_same_clinic(
        db.query(ClinicService).filter(ClinicService.id == service_id).first(), user
    )
    service.is_active = False
    db.commit()
    return {"detail": "Service deactivated"}


class PrivateRateIn(BaseModel):
    month: str = Field(min_length=7, max_length=7, pattern=r"^\d{4}-\d{2}$")
    specialty: str | None = None
    price: float = Field(gt=0)
    is_active: bool = True


class PrivateRateUpdate(BaseModel):
    month: str | None = Field(None, pattern=r"^\d{4}-\d{2}$")
    specialty: str | None = None
    price: float | None = Field(None, gt=0)
    is_active: bool | None = None


def _rate_out(rate: PrivateConsultationRate) -> dict:
    return {
        "id": rate.id,
        "month": rate.month,
        "specialty": rate.specialty,
        "price": float(rate.price),
        "is_active": rate.is_active,
    }


@router.get("/private-rates")
def list_private_rates(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = clinic_scoped(
        db.query(PrivateConsultationRate), PrivateConsultationRate, user
    ).order_by(PrivateConsultationRate.month.desc()).all()
    return [_rate_out(rate) for rate in rows]


@router.post("/private-rates", status_code=201)
def create_private_rate(
    payload: PrivateRateIn,
    user: User = Depends(require_perm("services.manage")),
    db: Session = Depends(get_db),
):
    rate = PrivateConsultationRate(**payload.model_dump(), clinic_id=user.clinic_id)
    db.add(rate)
    db.commit()
    db.refresh(rate)
    return _rate_out(rate)


@router.patch("/private-rates/{rate_id}")
def update_private_rate(
    rate_id: int,
    payload: PrivateRateUpdate,
    user: User = Depends(require_perm("services.manage")),
    db: Session = Depends(get_db),
):
    rate = ensure_same_clinic(
        db.query(PrivateConsultationRate).filter(PrivateConsultationRate.id == rate_id).first(),
        user,
    )
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(rate, key, value)
    db.commit()
    db.refresh(rate)
    return _rate_out(rate)


@router.delete("/private-rates/{rate_id}")
def delete_private_rate(
    rate_id: int,
    user: User = Depends(require_perm("services.manage")),
    db: Session = Depends(get_db),
):
    rate = ensure_same_clinic(
        db.query(PrivateConsultationRate).filter(PrivateConsultationRate.id == rate_id).first(),
        user,
    )
    rate.is_active = False
    db.commit()
    return {"detail": "Tarifa desactivada"}


__all__ = [
    "PrivateRateIn",
    "PrivateRateUpdate",
    "ServiceIn",
    "ServiceUpdate",
    "_rate_out",
    "_service_out",
    "create_private_rate",
    "create_service",
    "delete_private_rate",
    "delete_service",
    "list_private_rates",
    "list_services",
    "router",
    "update_private_rate",
    "update_service",
]