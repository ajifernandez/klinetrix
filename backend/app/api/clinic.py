"""Clinic back-office: settings, tariffs, insurers, patient insurance, invoicing,
doctor settlements, staff and subscription view. Everything is scoped to the caller's clinic."""
import csv
import io
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.auth import generate_temporary_password, get_current_user
from app.core.permissions import (
    ROLES,
    clinic_scoped,
    ensure_same_clinic,
    has_perm,
    require_perm,
)
from app.core.security import get_password_hash
from app.db.session import get_db
from app.models.addon import Addon, ClinicAddon
from app.models.clinic import Clinic
from app.models.clinic_ops import ClinicService, InsuranceProvider, PatientInvoice, PatientInvoiceLine
from app.models.consultation import Consultation, Payment
from app.models.insurance import Insurance
from app.models.plan import Invoice
from app.models.user import Patient, User

router = APIRouter()

D = Decimal


def _money(x) -> Decimal:
    return D(str(x or 0)).quantize(D("0.01"))


# ─── Clinic settings ───────────────────────────────────────────────────────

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


def _clinic_out(c: Clinic) -> dict:
    return {
        "id": c.id, "name": c.name, "slug": c.slug, "legal_name": c.legal_name, "tax_id": c.tax_id,
        "address": c.address, "phone": c.phone, "email": c.email, "logo_url": c.logo_url,
        "primary_color": c.primary_color, "invoice_prefix": c.invoice_prefix or "F",
        "default_tax_pct": float(c.default_tax_pct or 0),
    }


def _my_clinic(db: Session, user: User) -> Clinic:
    clinic = db.query(Clinic).filter(Clinic.id == user.clinic_id).first()
    if not clinic:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No clinic assigned")
    return clinic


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
    for k, v in payload.model_dump(exclude_unset=True).items():
        if k == "name" and not v:
            continue
        setattr(clinic, k, v)
    db.commit()
    db.refresh(clinic)
    return _clinic_out(clinic)


# ─── Service tariffs ───────────────────────────────────────────────────────

class ServiceIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    specialty: str | None = None
    price: float = Field(ge=0)
    tax_pct: float = Field(0, ge=0, le=100)
    duration_minutes: int = 30
    is_active: bool = True


class ServiceUpdate(BaseModel):
    name: str | None = None
    specialty: str | None = None
    price: float | None = Field(None, ge=0)
    tax_pct: float | None = Field(None, ge=0, le=100)
    duration_minutes: int | None = None
    is_active: bool | None = None


def _service_out(s: ClinicService) -> dict:
    return {
        "id": s.id, "name": s.name, "specialty": s.specialty, "price": float(s.price),
        "tax_pct": float(s.tax_pct), "duration_minutes": s.duration_minutes, "is_active": s.is_active,
    }


@router.get("/services")
def list_services(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = clinic_scoped(db.query(ClinicService), ClinicService, user).order_by(ClinicService.name).all()
    return [_service_out(s) for s in rows]


@router.post("/services", status_code=201)
def create_service(
    payload: ServiceIn, user: User = Depends(require_perm("services.manage")), db: Session = Depends(get_db)
):
    s = ClinicService(**payload.model_dump(), clinic_id=user.clinic_id)
    db.add(s)
    db.commit()
    db.refresh(s)
    return _service_out(s)


@router.patch("/services/{service_id}")
def update_service(
    service_id: int, payload: ServiceUpdate,
    user: User = Depends(require_perm("services.manage")), db: Session = Depends(get_db),
):
    s = ensure_same_clinic(db.query(ClinicService).filter(ClinicService.id == service_id).first(), user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return _service_out(s)


@router.delete("/services/{service_id}")
def delete_service(
    service_id: int, user: User = Depends(require_perm("services.manage")), db: Session = Depends(get_db)
):
    s = ensure_same_clinic(db.query(ClinicService).filter(ClinicService.id == service_id).first(), user)
    s.is_active = False  # soft delete: past invoices/consultations keep referencing it
    db.commit()
    return {"detail": "Service deactivated"}


# ─── Insurers (aseguradoras) ───────────────────────────────────────────────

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


def _insurer_out(i: InsuranceProvider) -> dict:
    return {
        "id": i.id, "name": i.name, "tax_id": i.tax_id, "email": i.email, "phone": i.phone,
        "address": i.address, "payment_days": i.payment_days,
        "default_coverage_pct": float(i.default_coverage_pct or 0), "notes": i.notes,
        "is_active": i.is_active,
    }


@router.get("/insurers")
def list_insurers(
    user: User = Depends(require_perm("insurance.manage", "patients.read", "billing.view")),
    db: Session = Depends(get_db),
):
    rows = clinic_scoped(db.query(InsuranceProvider), InsuranceProvider, user).order_by(InsuranceProvider.name).all()
    return [_insurer_out(i) for i in rows]


@router.post("/insurers", status_code=201)
def create_insurer(
    payload: InsurerIn, user: User = Depends(require_perm("insurance.manage")), db: Session = Depends(get_db)
):
    i = InsuranceProvider(**payload.model_dump(), clinic_id=user.clinic_id)
    db.add(i)
    db.commit()
    db.refresh(i)
    return _insurer_out(i)


@router.patch("/insurers/{insurer_id}")
def update_insurer(
    insurer_id: int, payload: InsurerUpdate,
    user: User = Depends(require_perm("insurance.manage")), db: Session = Depends(get_db),
):
    i = ensure_same_clinic(db.query(InsuranceProvider).filter(InsuranceProvider.id == insurer_id).first(), user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(i, k, v)
    db.commit()
    db.refresh(i)
    return _insurer_out(i)


@router.get("/insurers/{insurer_id}/statement")
def insurer_statement(
    insurer_id: int,
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    user: User = Depends(require_perm("insurance.manage", "billing.view")),
    db: Session = Depends(get_db),
):
    """Claims sent to an insurer: invoiced vs collected vs pending (for monthly liquidation)."""
    ins = ensure_same_clinic(db.query(InsuranceProvider).filter(InsuranceProvider.id == insurer_id).first(), user)
    q = db.query(PatientInvoice).filter(
        PatientInvoice.clinic_id == ins.clinic_id,
        PatientInvoice.insurer_id == ins.id,
        PatientInvoice.status != "cancelled",
    )
    if month:
        start, end = _month_bounds(month)
        q = q.filter(PatientInvoice.issue_date >= start.date(), PatientInvoice.issue_date < end.date())
    rows = q.order_by(PatientInvoice.issue_date.desc()).all()
    invoiced = sum((r.total for r in rows), D(0))
    paid = sum((r.total for r in rows if r.status == "paid"), D(0))
    return {
        "insurer": _insurer_out(ins),
        "month": month,
        "invoiced": float(invoiced),
        "collected": float(paid),
        "pending": float(invoiced - paid),
        "invoices": [_invoice_out(r) for r in rows],
    }


# ─── Patient insurance policies ────────────────────────────────────────────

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


def _policy_out(i: Insurance) -> dict:
    return {
        "id": i.id, "patient_id": i.patient_id, "provider_id": i.provider_id,
        "provider_name": i.provider_name, "policy_number": i.policy_number,
        "group_number": i.group_number, "coverage_percentage": float(i.coverage_percentage or 0),
        "copay_amount": float(i.copay_amount) if i.copay_amount is not None else None,
        "start_date": i.start_date.isoformat() if i.start_date else None,
        "end_date": i.end_date.isoformat() if i.end_date else None,
        "notes": i.notes, "is_active": i.is_active,
    }


@router.get("/patients/{patient_id}/insurances")
def list_patient_insurances(
    patient_id: int, user: User = Depends(require_perm("patients.read")), db: Session = Depends(get_db)
):
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    rows = db.query(Insurance).filter(Insurance.patient_id == patient_id).order_by(Insurance.id.desc()).all()
    return [_policy_out(i) for i in rows]


@router.post("/patients/{patient_id}/insurances", status_code=201)
def add_patient_insurance(
    patient_id: int, payload: PolicyIn,
    user: User = Depends(require_perm("patients.write", "insurance.manage")), db: Session = Depends(get_db),
):
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    data = payload.model_dump()
    if data.get("provider_id"):
        prov = ensure_same_clinic(
            db.query(InsuranceProvider).filter(InsuranceProvider.id == data["provider_id"]).first(), user
        )
        data["provider_name"] = prov.name
    if not data.get("provider_name"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="provider_id or provider_name required")
    i = Insurance(**data, patient_id=patient_id, clinic_id=patient.clinic_id)
    db.add(i)
    db.commit()
    db.refresh(i)
    return _policy_out(i)


@router.patch("/insurances/{insurance_id}")
def update_patient_insurance(
    insurance_id: int, payload: PolicyIn,
    user: User = Depends(require_perm("patients.write", "insurance.manage")), db: Session = Depends(get_db),
):
    i = ensure_same_clinic(db.query(Insurance).filter(Insurance.id == insurance_id).first(), user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(i, k, v)
    db.commit()
    db.refresh(i)
    return _policy_out(i)


@router.delete("/insurances/{insurance_id}")
def delete_patient_insurance(
    insurance_id: int,
    user: User = Depends(require_perm("patients.write", "insurance.manage")), db: Session = Depends(get_db),
):
    i = ensure_same_clinic(db.query(Insurance).filter(Insurance.id == insurance_id).first(), user)
    db.delete(i)
    db.commit()
    return {"detail": "Insurance removed"}


# ─── Invoices issued by the clinic ─────────────────────────────────────────

class LineIn(BaseModel):
    description: str = Field(min_length=1, max_length=300)
    quantity: float = Field(1, gt=0)
    unit_price: float
    tax_pct: float = Field(0, ge=0, le=100)


class InvoiceIn(BaseModel):
    patient_id: int | None = None
    payer_type: str = Field("patient", pattern="^(patient|insurer)$")
    insurer_id: int | None = None
    consultation_id: int | None = None
    lines: list[LineIn] = Field(min_length=1)
    due_date: date | None = None
    notes: str | None = None


class PayIn(BaseModel):
    method: str = Field("cash", pattern="^(cash|card|transfer|insurance)$")


def _month_bounds(month: str) -> tuple[datetime, datetime]:
    y, m = map(int, month.split("-"))
    start = datetime(y, m, 1)
    end = datetime(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return start, end


def _next_number(db: Session, clinic: Clinic, issue: date) -> str:
    prefix = clinic.invoice_prefix or "F"
    stem = f"{prefix}-{issue.year}-"
    # ponytail: count+1 can collide under concurrent writers; add a per-clinic sequence table if volume grows
    n = db.query(func.count(PatientInvoice.id)).filter(
        PatientInvoice.clinic_id == clinic.id, PatientInvoice.number.like(stem + "%")
    ).scalar() or 0
    return f"{stem}{n + 1:04d}"


def _invoice_out(inv: PatientInvoice, detail: bool = False) -> dict:
    out = {
        "id": inv.id, "number": inv.number, "issue_date": inv.issue_date.isoformat(),
        "due_date": inv.due_date.isoformat() if inv.due_date else None,
        "patient_id": inv.patient_id, "patient_name": inv.patient.full_name if inv.patient else None,
        "consultation_id": inv.consultation_id, "payer_type": inv.payer_type,
        "insurer_id": inv.insurer_id, "insurer_name": inv.insurer.name if inv.insurer else None,
        "subtotal": float(inv.subtotal), "tax_total": float(inv.tax_total), "total": float(inv.total),
        "currency": inv.currency, "status": inv.status,
        "paid_at": inv.paid_at.isoformat() if inv.paid_at else None,
        "payment_method": inv.payment_method, "notes": inv.notes,
    }
    if detail:
        out["lines"] = [
            {"description": l.description, "quantity": float(l.quantity),
             "unit_price": float(l.unit_price), "tax_pct": float(l.tax_pct),
             "total": float(_money(l.quantity * l.unit_price))}
            for l in inv.lines
        ]
        out["patient"] = (
            {"full_name": inv.patient.full_name, "tax_id": inv.patient.tax_id,
             "address": inv.patient.address, "email": inv.patient.email}
            if inv.patient else None
        )
        out["insurer"] = _insurer_out(inv.insurer) if inv.insurer else None
    return out


def _build_invoice(
    db: Session, clinic: Clinic, user: User, *, patient_id, payer_type, insurer_id, consultation_id,
    lines: list[dict], due_date, notes,
) -> PatientInvoice:
    today = date.today()
    inv = PatientInvoice(
        clinic_id=clinic.id, number=_next_number(db, clinic, today), issue_date=today,
        due_date=due_date or today + timedelta(days=30 if payer_type == "insurer" else 15),
        patient_id=patient_id, consultation_id=consultation_id, payer_type=payer_type,
        insurer_id=insurer_id, status="issued", notes=notes, created_by_id=user.id,
    )
    subtotal = tax = D(0)
    for l in lines:
        q, p, t = D(str(l["quantity"])), D(str(l["unit_price"])), D(str(l["tax_pct"]))
        net = _money(q * p)
        subtotal += net
        tax += _money(net * t / 100)
        inv.lines.append(PatientInvoiceLine(
            description=l["description"], quantity=q, unit_price=p, tax_pct=t))
    inv.subtotal, inv.tax_total, inv.total = subtotal, tax, subtotal + tax
    db.add(inv)
    db.flush()
    return inv


def _validate_invoice_refs(db: Session, user: User, patient_id, insurer_id, consultation_id):
    if patient_id:
        ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    if insurer_id:
        ensure_same_clinic(db.query(InsuranceProvider).filter(InsuranceProvider.id == insurer_id).first(), user)
    if consultation_id:
        ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), user)


@router.get("/invoices")
def list_invoices(
    status_filter: str | None = Query(None, alias="status"),
    payer_type: str | None = None,
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    user: User = Depends(require_perm("billing.view")),
    db: Session = Depends(get_db),
):
    q = clinic_scoped(db.query(PatientInvoice), PatientInvoice, user).options(
        joinedload(PatientInvoice.patient), joinedload(PatientInvoice.insurer))
    if status_filter:
        q = q.filter(PatientInvoice.status == status_filter)
    if payer_type:
        q = q.filter(PatientInvoice.payer_type == payer_type)
    if month:
        s, e = _month_bounds(month)
        q = q.filter(PatientInvoice.issue_date >= s.date(), PatientInvoice.issue_date < e.date())
    rows = q.order_by(PatientInvoice.id.desc()).limit(500).all()
    return [_invoice_out(r) for r in rows]


@router.post("/invoices", status_code=201)
def create_invoice(
    payload: InvoiceIn, user: User = Depends(require_perm("billing.manage")), db: Session = Depends(get_db)
):
    clinic = _my_clinic(db, user)
    if payload.payer_type == "insurer" and not payload.insurer_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="insurer_id required")
    if payload.payer_type == "patient" and not payload.patient_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="patient_id required")
    _validate_invoice_refs(db, user, payload.patient_id, payload.insurer_id, payload.consultation_id)
    inv = _build_invoice(
        db, clinic, user, patient_id=payload.patient_id, payer_type=payload.payer_type,
        insurer_id=payload.insurer_id, consultation_id=payload.consultation_id,
        lines=[l.model_dump() for l in payload.lines], due_date=payload.due_date, notes=payload.notes,
    )
    db.commit()
    db.refresh(inv)
    return _invoice_out(inv, detail=True)


def _active_policy(db: Session, patient_id: int) -> Insurance | None:
    today = date.today()
    return (
        db.query(Insurance)
        .filter(Insurance.patient_id == patient_id, Insurance.is_active.is_(True))
        .filter((Insurance.end_date.is_(None)) | (Insurance.end_date >= today))
        .order_by(Insurance.id.desc())
        .first()
    )


@router.post("/invoices/from-consultation/{consultation_id}", status_code=201)
def invoice_from_consultation(
    consultation_id: int, user: User = Depends(require_perm("billing.manage")), db: Session = Depends(get_db)
):
    """Invoice a consultation. With an active insurance policy tied to an insurer the fee is
    split: insurer invoice (coverage %, or fee - fixed copay) + patient invoice (the rest)."""
    clinic = _my_clinic(db, user)
    c = ensure_same_clinic(
        db.query(Consultation).filter(Consultation.id == consultation_id).first(), user)
    if db.query(PatientInvoice).filter(
        PatientInvoice.consultation_id == c.id, PatientInvoice.status != "cancelled"
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Consultation already invoiced")

    svc = db.query(ClinicService).filter(ClinicService.id == c.service_id).first() if c.service_id else None
    fee = _money(c.price if c.price is not None else (svc.price if svc else 0))
    if fee <= 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Consultation has no price; set a tariff first")
    tax = D(str(svc.tax_pct if svc else clinic.default_tax_pct or 0))
    desc = f"{svc.name if svc else 'Consulta ' + (c.specialty or '')} — {c.scheduled_at:%d/%m/%Y}"

    policy = _active_policy(db, c.patient_id)
    created = []
    if policy and policy.provider_id:
        if policy.copay_amount is not None:
            patient_share = min(fee, _money(policy.copay_amount))
        else:
            patient_share = _money(fee * (D(100) - D(str(policy.coverage_percentage or 0))) / 100)
        insurer_share = fee - patient_share
        if insurer_share > 0:
            created.append(_build_invoice(
                db, clinic, user, patient_id=c.patient_id, payer_type="insurer",
                insurer_id=policy.provider_id, consultation_id=c.id,
                lines=[{"description": f"{desc} (cobertura {policy.provider_name})", "quantity": 1,
                        "unit_price": insurer_share, "tax_pct": 0}],
                due_date=None, notes=f"Póliza {policy.policy_number or '-'}"))
        if patient_share > 0:
            created.append(_build_invoice(
                db, clinic, user, patient_id=c.patient_id, payer_type="patient", insurer_id=None,
                consultation_id=c.id,
                lines=[{"description": f"{desc} (copago)", "quantity": 1, "unit_price": patient_share,
                        "tax_pct": float(tax)}], due_date=None, notes=None))
    else:
        created.append(_build_invoice(
            db, clinic, user, patient_id=c.patient_id, payer_type="patient", insurer_id=None,
            consultation_id=c.id,
            lines=[{"description": desc, "quantity": 1, "unit_price": fee, "tax_pct": float(tax)}],
            due_date=None, notes=None))
    db.commit()
    for inv in created:
        db.refresh(inv)
    return [_invoice_out(i, detail=True) for i in created]


@router.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, user: User = Depends(require_perm("billing.view")), db: Session = Depends(get_db)):
    inv = ensure_same_clinic(db.query(PatientInvoice).filter(PatientInvoice.id == invoice_id).first(), user)
    out = _invoice_out(inv, detail=True)
    out["clinic"] = _clinic_out(db.query(Clinic).filter(Clinic.id == inv.clinic_id).first())
    return out


def _sync_consultation_payment(db: Session, inv: PatientInvoice, method: str):
    """Paid invoices feed doctor earnings/settlements through the consultation's Payment row."""
    if not inv.consultation_id:
        return
    paid_total = db.query(func.coalesce(func.sum(PatientInvoice.total), 0)).filter(
        PatientInvoice.consultation_id == inv.consultation_id, PatientInvoice.status == "paid"
    ).scalar()
    pay = db.query(Payment).filter(Payment.consultation_id == inv.consultation_id).first()
    if not pay:
        pay = Payment(consultation_id=inv.consultation_id, clinic_id=inv.clinic_id, currency=inv.currency)
        db.add(pay)
    pay.amount = paid_total
    pay.method = method
    pay.status = "completed"
    pay.completed_at = datetime.utcnow()


@router.post("/invoices/{invoice_id}/pay")
def pay_invoice(
    invoice_id: int, payload: PayIn,
    user: User = Depends(require_perm("billing.manage")), db: Session = Depends(get_db),
):
    inv = ensure_same_clinic(db.query(PatientInvoice).filter(PatientInvoice.id == invoice_id).first(), user)
    if inv.status != "issued":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"Invoice is {inv.status}")
    inv.status, inv.paid_at = "paid", datetime.utcnow()
    inv.payment_method = "insurance" if inv.payer_type == "insurer" else payload.method
    db.flush()
    _sync_consultation_payment(db, inv, inv.payment_method)
    db.commit()
    db.refresh(inv)
    return _invoice_out(inv)


@router.post("/invoices/{invoice_id}/cancel")
def cancel_invoice(
    invoice_id: int, user: User = Depends(require_perm("billing.manage")), db: Session = Depends(get_db)
):
    inv = ensure_same_clinic(db.query(PatientInvoice).filter(PatientInvoice.id == invoice_id).first(), user)
    if inv.status == "cancelled":
        return _invoice_out(inv)
    was_paid = inv.status == "paid"
    inv.status = "cancelled"
    db.flush()
    if was_paid and inv.consultation_id:
        _sync_consultation_payment(db, inv, inv.payment_method or "cash")
    db.commit()
    db.refresh(inv)
    return _invoice_out(inv)


@router.get("/payments")
def clinic_payments(
    limit: int = 300,
    user: User = Depends(require_perm("billing.view")),
    db: Session = Depends(get_db),
):
    """All collections of the clinic (card via Stripe, cash/transfer registered at the desk)."""
    rows = (
        clinic_scoped(db.query(Payment), Payment, user)
        .options(joinedload(Payment.consultation).joinedload(Consultation.patient),
                 joinedload(Payment.consultation).joinedload(Consultation.doctor))
        .order_by(Payment.created_at.desc())
        .limit(min(limit, 1000))
        .all()
    )
    return [
        {
            "id": p.id, "amount": float(p.amount), "currency": p.currency, "status": p.status,
            "method": p.method, "created_at": p.created_at.isoformat() if p.created_at else None,
            "completed_at": p.completed_at.isoformat() if p.completed_at else None,
            "consultation_id": p.consultation_id,
            "patient_name": p.consultation.patient.full_name if p.consultation and p.consultation.patient else None,
            "doctor_name": p.consultation.doctor.full_name if p.consultation and p.consultation.doctor else None,
            "specialty": p.consultation.specialty if p.consultation else None,
        }
        for p in rows
    ]


@router.get("/billing/summary")
def billing_summary(user: User = Depends(require_perm("billing.view")), db: Session = Depends(get_db)):
    """Clinic cash position: issued / collected / pending, by payer type."""
    rows = clinic_scoped(db.query(PatientInvoice), PatientInvoice, user).filter(
        PatientInvoice.status != "cancelled").all()

    def tot(fn):
        return float(sum((r.total for r in rows if fn(r)), D(0)))

    return {
        "invoiced": tot(lambda r: True),
        "collected": tot(lambda r: r.status == "paid"),
        "pending": tot(lambda r: r.status == "issued"),
        "pending_patients": tot(lambda r: r.status == "issued" and r.payer_type == "patient"),
        "pending_insurers": tot(lambda r: r.status == "issued" and r.payer_type == "insurer"),
        "count": len(rows),
    }


# ─── Doctor settlements (liquidación a profesionales) ──────────────────────

@router.get("/settlements")
def settlements(
    month: str = Query(default_factory=lambda: datetime.utcnow().strftime("%Y-%m"), pattern=r"^\d{4}-\d{2}$"),
    user: User = Depends(require_perm("settlements.view")),
    db: Session = Depends(get_db),
):
    """Per professional: collected fees in the month x commission % = amount owed."""
    start, end = _month_bounds(month)
    doctors = clinic_scoped(db.query(User), User, user).filter(User.is_medical_professional.is_(True)).all()
    pays = (
        clinic_scoped(db.query(Payment), Payment, user)
        .options(joinedload(Payment.consultation))
        .filter(Payment.status == "completed", Payment.completed_at >= start, Payment.completed_at < end)
        .all()
    )
    pending = (
        clinic_scoped(db.query(Payment), Payment, user)
        .options(joinedload(Payment.consultation))
        .filter(Payment.status.in_(["pending", "processing"]))
        .all()
    )
    out = []
    for d in doctors:
        mine = [p for p in pays if p.consultation and p.consultation.doctor_id == d.id]
        collected = sum((D(str(p.amount)) for p in mine), D(0))
        pct = D(str(d.commission_pct or 0))
        share = _money(collected * pct / 100)
        out.append({
            "doctor_id": d.id, "doctor_name": d.full_name, "specialty": d.specialty,
            "consultations": len(mine), "collected": float(collected), "commission_pct": float(pct),
            "doctor_share": float(share), "clinic_share": float(collected - share),
            "pending_collection": float(sum(
                (D(str(p.amount)) for p in pending if p.consultation and p.consultation.doctor_id == d.id), D(0))),
        })
    out.sort(key=lambda r: r["collected"], reverse=True)
    return {
        "month": month, "rows": out,
        "totals": {k: round(sum(r[k] for r in out), 2) for k in ("collected", "doctor_share", "clinic_share")},
    }


@router.get("/settlements/export/csv")
def settlements_csv(
    month: str = Query(default_factory=lambda: datetime.utcnow().strftime("%Y-%m"), pattern=r"^\d{4}-\d{2}$"),
    user: User = Depends(require_perm("settlements.view")),
    db: Session = Depends(get_db),
):
    data = settlements(month, user, db)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Profesional", "Consultas", "Cobrado", "% comisión", "A liquidar", "Clínica"])
    for r in data["rows"]:
        w.writerow([r["doctor_name"], r["consultations"], r["collected"], r["commission_pct"],
                    r["doctor_share"], r["clinic_share"]])
    return StreamingResponse(
        iter([buf.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=liquidaciones_{month}.csv"})


# ─── Staff ─────────────────────────────────────────────────────────────────

class StaffUpdate(BaseModel):
    full_name: str | None = None
    role: str | None = None
    specialty: str | None = None
    is_active: bool | None = None
    is_medical_professional: bool | None = None
    commission_pct: float | None = Field(None, ge=0, le=100)


def _staff_out(u: User) -> dict:
    return {
        "id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role,
        "specialty": u.specialty, "license_number": u.license_number, "is_active": u.is_active,
        "is_medical_professional": u.is_medical_professional,
        "commission_pct": float(u.commission_pct or 0),
        "last_login": u.last_login.isoformat() if u.last_login else None,
    }


@router.get("/staff")
def list_staff(user: User = Depends(require_perm("staff.manage")), db: Session = Depends(get_db)):
    rows = clinic_scoped(db.query(User), User, user).filter(User.is_superuser.isnot(True)).order_by(User.full_name).all()
    return [_staff_out(u) for u in rows]


@router.patch("/staff/{user_id}")
def update_staff(
    user_id: int, payload: StaffUpdate,
    user: User = Depends(require_perm("staff.manage")), db: Session = Depends(get_db),
):
    target = ensure_same_clinic(db.query(User).filter(User.id == user_id).first(), user)
    data = payload.model_dump(exclude_unset=True)
    if "role" in data:
        if data["role"] not in ROLES:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid role")
        if (data["role"] == "owner" or target.role == "owner") and user.role != "owner" and not user.is_superuser:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only an owner can change owner roles")
    if target.id == user.id and (data.get("is_active") is False or ("role" in data and data["role"] != user.role)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="You cannot deactivate or demote yourself")
    for k, v in data.items():
        setattr(target, k, v)
    if "role" in data and "is_medical_professional" not in data and data["role"] == "specialist":
        target.is_medical_professional = True
    db.commit()
    db.refresh(target)
    return _staff_out(target)


@router.post("/staff/{user_id}/reset-password")
def reset_staff_password(
    user_id: int, user: User = Depends(require_perm("staff.manage")), db: Session = Depends(get_db)
):
    target = ensure_same_clinic(db.query(User).filter(User.id == user_id).first(), user)
    temp = generate_temporary_password()
    target.hashed_password = get_password_hash(temp)
    target.temporary_password = target.hashed_password
    target.temporary_password_expires = datetime.utcnow() + timedelta(hours=24)
    target.is_first_login = True
    db.commit()
    return {"temporary_password": temp}


# ─── Subscription (what the clinic pays the platform) ──────────────────────

@router.get("/subscription")
def my_subscription(
    user: User = Depends(require_perm("subscription.view")), db: Session = Depends(get_db)
):
    from app.services.billing import calculate_monthly_bill, clinic_seats

    clinic = _my_clinic(db, user)
    month = datetime.utcnow().strftime("%Y-%m")
    bill = calculate_monthly_bill(clinic.id, month, db)
    plan = clinic.plan
    catalog = db.query(Addon).filter(Addon.is_active.is_(True)).order_by(Addon.name).all()
    mine = {a.addon_code: a for a in db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic.id).all()}
    invoices = (
        db.query(Invoice).filter(Invoice.clinic_id == clinic.id).order_by(Invoice.month.desc()).limit(24).all()
    )
    return {
        "clinic": {"id": clinic.id, "name": clinic.name, "status": clinic.status,
                   "trial_ends_at": clinic.trial_ends_at.isoformat() if clinic.trial_ends_at else None},
        "plan": {
            "name": plan.name, "monthly_price": float(plan.monthly_price), "currency": plan.currency,
            "consultations_limit": plan.consultations_limit, "doctors_limit": plan.doctors_limit,
            "included_users": plan.included_users, "excess_user_price": float(plan.excess_user_price or 0),
        } if plan else None,
        "seats": clinic_seats(clinic.id, db),
        "estimate": {"month": month, **bill},
        "addons": [
            {"code": a.code, "name": a.name, "description": a.description,
             "enabled": bool(mine.get(a.code) and mine[a.code].enabled),
             "price": float(mine[a.code].custom_price if mine.get(a.code) and mine[a.code].custom_price is not None
                            else a.monthly_price),
             "pricing_model": a.pricing_model}
            for a in catalog
        ],
        "invoices": [
            {"id": i.id, "month": i.month, "total_amount": float(i.total_amount), "status": i.status,
             "due_date": i.due_date.isoformat() if i.due_date else None,
             "paid_at": i.paid_at.isoformat() if i.paid_at else None}
            for i in invoices
        ],
    }
