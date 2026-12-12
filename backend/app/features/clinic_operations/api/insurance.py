"""Clinic insurer directory and patient insurance policy endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.permissions import clinic_scoped, ensure_same_clinic, require_perm
from app.db.session import get_db
from app.models.clinic_ops import InsuranceProvider
from app.models.insurance import Insurance
from app.models.user import Patient, User

router = APIRouter()


class InsurerIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    tax_id: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    payment_days: int = 30
    default_coverage_pct: float = Field(100, ge=0, le=100)
    notes: str | None = None
    is_active: bool = True


class InsurerUpdate(BaseModel):
    name: str | None = None
    tax_id: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    payment_days: int | None = None
    default_coverage_pct: float | None = Field(None, ge=0, le=100)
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
        "default_coverage_pct": float(insurer.default_coverage_pct or 0),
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


class PolicyIn(BaseModel):
    provider_id: int | None = None
    provider_name: str | None = None
    policy_number: str | None = None
    group_number: str | None = None
    coverage_percentage: float = Field(100, ge=0, le=100)
    copay_amount: float | None = Field(None, ge=0)
    start_date: date | None = None
    end_date: date | None = None
    notes: str | None = None
    is_active: bool = True


def _policy_out(policy: Insurance) -> dict:
    return {
        "id": policy.id,
        "patient_id": policy.patient_id,
        "provider_id": policy.provider_id,
        "provider_name": policy.provider_name,
        "policy_number": policy.policy_number,
        "group_number": policy.group_number,
        "coverage_percentage": float(policy.coverage_percentage or 0),
        "copay_amount": float(policy.copay_amount) if policy.copay_amount is not None else None,
        "start_date": policy.start_date.isoformat() if policy.start_date else None,
        "end_date": policy.end_date.isoformat() if policy.end_date else None,
        "notes": policy.notes,
        "is_active": policy.is_active,
    }


@router.get("/patients/{patient_id}/insurances")
def list_patient_insurances(
    patient_id: int,
    user: User = Depends(require_perm("patients.read")),
    db: Session = Depends(get_db),
):
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    rows = db.query(Insurance).filter(Insurance.patient_id == patient_id).order_by(
        Insurance.id.desc()
    ).all()
    return [_policy_out(policy) for policy in rows]


@router.post("/patients/{patient_id}/insurances", status_code=201)
def add_patient_insurance(
    patient_id: int,
    payload: PolicyIn,
    user: User = Depends(require_perm("patients.write", "insurance.manage")),
    db: Session = Depends(get_db),
):
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    data = payload.model_dump()
    if data.get("provider_id"):
        provider = ensure_same_clinic(
            db.query(InsuranceProvider).filter(InsuranceProvider.id == data["provider_id"]).first(),
            user,
        )
        data["provider_name"] = provider.name
    if not data.get("provider_name"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="provider_id or provider_name required")
    policy = Insurance(**data, patient_id=patient_id, clinic_id=patient.clinic_id)
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return _policy_out(policy)


@router.patch("/insurances/{insurance_id}")
def update_patient_insurance(
    insurance_id: int,
    payload: PolicyIn,
    user: User = Depends(require_perm("patients.write", "insurance.manage")),
    db: Session = Depends(get_db),
):
    policy = ensure_same_clinic(
        db.query(Insurance).filter(Insurance.id == insurance_id).first(), user
    )
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(policy, key, value)
    db.commit()
    db.refresh(policy)
    return _policy_out(policy)


@router.delete("/insurances/{insurance_id}")
def delete_patient_insurance(
    insurance_id: int,
    user: User = Depends(require_perm("patients.write", "insurance.manage")),
    db: Session = Depends(get_db),
):
    policy = ensure_same_clinic(
        db.query(Insurance).filter(Insurance.id == insurance_id).first(), user
    )
    db.delete(policy)
    db.commit()
    return {"detail": "Insurance removed"}


__all__ = [
    "InsurerIn",
    "InsurerUpdate",
    "PolicyIn",
    "_insurer_out",
    "_policy_out",
    "add_patient_insurance",
    "create_insurer",
    "delete_patient_insurance",
    "list_insurers",
    "list_patient_insurances",
    "router",
    "update_insurer",
    "update_patient_insurance",
]