"""Clinic insurer directory endpoints."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.permissions import clinic_scoped, ensure_same_clinic, require_perm
from app.db.session import get_db
from app.models.clinic_ops import InsuranceProvider
from app.models.user import User

router = APIRouter()


class InsurerIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    tax_id: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    payment_days: int = 30
    notes: str | None = None
    is_active: bool = True


class InsurerUpdate(BaseModel):
    name: str | None = None
    tax_id: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    payment_days: int | None = None
    notes: str | None = None
    is_active: bool | None = None


def _insurer_out(insurer: InsuranceProvider) -> dict:
    return {
        "id": insurer.id,
        "name": insurer.name,
        "tax_id": insurer.tax_id,
        "email": insurer.email,
        "phone": insurer.phone,
        "address": insurer.address,
        "payment_days": insurer.payment_days,
        "notes": insurer.notes,
        "is_active": insurer.is_active,
    }


@router.get("/insurers")
def list_insurers(
    user: User = Depends(require_perm("insurance.manage", "patients.read", "billing.view")),
    db: Session = Depends(get_db),
):
    rows = clinic_scoped(db.query(InsuranceProvider), InsuranceProvider, user).order_by(
        InsuranceProvider.name
    ).all()
    return [_insurer_out(insurer) for insurer in rows]


@router.post("/insurers", status_code=201)
def create_insurer(
    payload: InsurerIn,
    user: User = Depends(require_perm("insurance.manage")),
    db: Session = Depends(get_db),
):
    insurer = InsuranceProvider(**payload.model_dump(), clinic_id=user.clinic_id)
    db.add(insurer)
    db.commit()
    db.refresh(insurer)
    return _insurer_out(insurer)


@router.patch("/insurers/{insurer_id}")
def update_insurer(
    insurer_id: int,
    payload: InsurerUpdate,
    user: User = Depends(require_perm("insurance.manage")),
    db: Session = Depends(get_db),
):
    insurer = ensure_same_clinic(
        db.query(InsuranceProvider).filter(InsuranceProvider.id == insurer_id).first(), user
    )
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(insurer, key, value)
    db.commit()
    db.refresh(insurer)
    return _insurer_out(insurer)


__all__ = [
    "InsurerIn",
    "InsurerUpdate",
    "_insurer_out",
    "create_insurer",
    "list_insurers",
    "router",
    "update_insurer",
]