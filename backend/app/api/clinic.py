"""Clinic back-office: settings, tariffs, insurers, patient insurance, invoicing,
doctor settlements, staff and subscription view. Everything is scoped to the caller's clinic."""
import csv
import io
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session, joinedload

from app.api.auth import generate_temporary_password
from app.features.identity.dependencies import get_current_user
from app.core.permissions import (
    ROLES,
    clinic_has_addon,
    clinic_scoped,
    ensure_same_clinic,
    has_perm,
    is_video_consultation_service,
    require_perm,
)
from app.core.security import get_password_hash
from app.db.session import get_db
from app.models.addon import Addon, ClinicAddon, RETIRED_ADDON_CODES
from app.models.clinic import Clinic, ClinicWorkstationSession
from app.models.clinic_ops import CashRegisterClose, ClinicService, InsuranceCollection, InsuranceProvider, PatientInvoice, PatientInvoiceLine, PatientPackage, PrivateConsultationRate
from app.models.consultation import Consultation, Payment
from app.models.insurance import Insurance
from app.models.documents import SelfInvoice
from app.models.plan import Invoice
from app.models.saas import ClinicBilling, InvoicePaymentAttempt
from app.models.user import Patient, User
from app.features.identity.memberships import clinical_membership_filter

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


def _clinic_out(c: Clinic) -> dict:
    return {
        "id": c.id, "name": c.name, "slug": c.slug, "legal_name": c.legal_name, "tax_id": c.tax_id,
        "address": c.address, "phone": c.phone, "email": c.email, "logo_url": c.logo_url,
        "primary_color": c.primary_color, "logo_url": c.logo_url, "invoice_prefix": c.invoice_prefix or "F",
        "default_tax_pct": float(c.default_tax_pct or 0),
        "email_invoices": bool(c.email_invoices),
        "postmark_server_token": c.postmark_server_token,
        "from_email": c.from_email,
        "from_name": c.from_name,
        "reply_to_email": c.reply_to_email,
        "custom_domain_verified": c.custom_domain_verified,
        "agenda_start_hour": c.agenda_start_hour if c.agenda_start_hour is not None else 8,
        "agenda_end_hour": c.agenda_end_hour if c.agenda_end_hour is not None else 21,
        "slot_minutes": c.slot_minutes or 30,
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
        if k in ("name", "agenda_start_hour", "agenda_end_hour", "slot_minutes") and not v:
            continue
        if k == "logo_url":
            continue  # managed by /clinic/logo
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


def _service_out(s: ClinicService) -> dict:
    return {
        "id": s.id, "name": s.name, "specialty": s.specialty, "price": float(s.price),
        "tax_pct": float(s.tax_pct), "duration_minutes": s.duration_minutes, "is_active": s.is_active,
        "first_visit_discount_pct": float(s.first_visit_discount_pct or 0) if s.first_visit_discount_pct is not None else None,
    }


@router.get("/services")
def list_services(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = clinic_scoped(db.query(ClinicService), ClinicService, user).order_by(ClinicService.name).all()
    return [_service_out(s) for s in rows]


@router.post("/services", status_code=201)
def create_service(
    payload: ServiceIn, user: User = Depends(require_perm("services.manage")), db: Session = Depends(get_db)
):
    if is_video_consultation_service(payload.name):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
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
    updates = payload.model_dump(exclude_unset=True)
    if is_video_consultation_service(updates.get("name", s.name)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    for k, v in updates.items():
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


# ─── Private consultation rates ────────────────────────────────────────────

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


def _rate_out(r: PrivateConsultationRate) -> dict:
    return {
        "id": r.id, "month": r.month, "specialty": r.specialty,
        "price": float(r.price), "is_active": r.is_active,
    }


@router.get("/private-rates")
def list_private_rates(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = clinic_scoped(db.query(PrivateConsultationRate), PrivateConsultationRate, user).order_by(PrivateConsultationRate.month.desc()).all()
    return [_rate_out(r) for r in rows]


@router.post("/private-rates", status_code=201)
def create_private_rate(
    payload: PrivateRateIn, user: User = Depends(require_perm("services.manage")), db: Session = Depends(get_db)
):
    r = PrivateConsultationRate(**payload.model_dump(), clinic_id=user.clinic_id)
    db.add(r)
    db.commit()
    db.refresh(r)
    return _rate_out(r)


@router.patch("/private-rates/{rate_id}")
def update_private_rate(
    rate_id: int, payload: PrivateRateUpdate,
    user: User = Depends(require_perm("services.manage")), db: Session = Depends(get_db),
):
    r = ensure_same_clinic(db.query(PrivateConsultationRate).filter(PrivateConsultationRate.id == rate_id).first(), user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    db.commit()
    db.refresh(r)
    return _rate_out(r)


@router.delete("/private-rates/{rate_id}")
def delete_private_rate(
    rate_id: int, user: User = Depends(require_perm("services.manage")), db: Session = Depends(get_db)
):
    r = ensure_same_clinic(db.query(PrivateConsultationRate).filter(PrivateConsultationRate.id == rate_id).first(), user)
    r.is_active = False
    db.commit()
    return {"detail": "Tarifa desactivada"}


# ─── Insurers (aseguradoras) ────────────────────────────────────────────────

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
    paid = sum((_invoice_collected(r) for r in rows), D(0))
    return {
        "insurer": _insurer_out(ins),
        "month": month,
        "invoiced": float(invoiced),
        "collected": float(paid),
        "pending": float(sum((_invoice_balance(r) for r in rows), D(0))),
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
    method: str = Field("cash", pattern="^(cash|card|transfer)$")
    reference: str | None = Field(None, max_length=100)


class InvoiceAndPayIn(BaseModel):
    """Generate invoice and register payment in one step from a consultation."""
    method: str = Field("cash", pattern="^(cash|card|transfer)$")
    price_override: float | None = Field(None, ge=0)
    notes: str | None = None
    reference: str | None = Field(None, max_length=100)


def _month_bounds(month: str) -> tuple[datetime, datetime]:
    y, m = map(int, month.split("-"))
    start = datetime(y, m, 1)
    end = datetime(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return start, end


def _next_number(db: Session, clinic: Clinic, issue: date) -> str:
    prefix = clinic.invoice_prefix or "F"
    stem = f"{prefix}-{issue.year}-"
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        # serialize numbering per clinic until this transaction commits (released automatically)
        db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": 7_300_000_000 + clinic.id})
    # highest existing number + 1 (count+1 reuses a number after any gap); length first so 10000 > 9999
    last = db.query(PatientInvoice.number).filter(
        PatientInvoice.clinic_id == clinic.id, PatientInvoice.number.like(stem + "%")
    ).order_by(func.length(PatientInvoice.number).desc(), PatientInvoice.number.desc()).first()
    n = int(last[0][len(stem):]) if last and last[0][len(stem):].isdigit() else 0
    return f"{stem}{n + 1:04d}"


def _invoice_out(inv: PatientInvoice, detail: bool = False) -> dict:
    collected = _invoice_collected(inv)
    out = {
        "id": inv.id, "number": inv.number, "issue_date": inv.issue_date.isoformat(),
        "due_date": inv.due_date.isoformat() if inv.due_date else None,
        "patient_id": inv.patient_id, "patient_name": inv.patient.full_name if inv.patient else None,
        "consultation_id": inv.consultation_id, "payer_type": inv.payer_type,
        "insurer_id": inv.insurer_id, "insurer_name": inv.insurer.name if inv.insurer else None,
        "subtotal": float(inv.subtotal), "tax_total": float(inv.tax_total), "total": float(inv.total),
        "collected_amount": float(collected), "balance_due": float(max(D(str(inv.total)) - collected, D(0))),
        "currency": inv.currency, "status": inv.status,
        "paid_at": inv.paid_at.isoformat() if inv.paid_at else None,
        "payment_method": inv.payment_method, "payment_reference": inv.payment_reference, "notes": inv.notes,
        "hash": (inv.record_hash or "")[:16] or None,
        "email_status": inv.email_status or "pending",
        "postmark_message_id": inv.postmark_message_id,
        "email_sent_at": inv.email_sent_at.isoformat() if inv.email_sent_at else None,
        "email_error_detail": inv.email_error_detail,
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


def _invoice_collected(inv: PatientInvoice) -> Decimal:
    if inv.payer_type != "insurer":
        return _money(inv.total) if inv.status == "paid" else D(0)
    receipts = sum((D(str(c.amount)) for c in inv.insurance_collections), D(0))
    if receipts == 0 and inv.status == "paid":  # preserve legacy invoices already marked paid
        return _money(inv.total)
    return _money(receipts)


def _invoice_balance(inv: PatientInvoice) -> Decimal:
    return max(_money(inv.total) - _invoice_collected(inv), D(0))


def _record_hash(inv: PatientInvoice) -> str:
    import hashlib

    raw = "|".join(str(x) for x in (
        inv.clinic_id, inv.number, inv.issue_date, inv.payer_type, inv.patient_id, inv.insurer_id,
        f"{D(inv.subtotal):.2f}", f"{D(inv.tax_total):.2f}", f"{D(inv.total):.2f}", inv.prev_hash or ""))
    return hashlib.sha256(raw.encode()).hexdigest()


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
    # tamper-evident chain: each record hashes its own content + the previous record's hash
    prev = (
        db.query(PatientInvoice.record_hash)
        .filter(PatientInvoice.clinic_id == clinic.id, PatientInvoice.record_hash.isnot(None))
        .order_by(PatientInvoice.id.desc()).first()
    )
    inv.prev_hash = prev[0] if prev else ""
    inv.record_hash = _record_hash(inv)
    if inv.total <= 0:  # free first visit / fully covered: nothing to collect
        inv.status, inv.paid_at, inv.payment_method = "paid", datetime.utcnow(), "bonificada"
    db.add(inv)
    db.flush()
    return inv


def _validate_invoice_refs(db: Session, user: User, patient_id, insurer_id, consultation_id):
    if patient_id:
        ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    if insurer_id:
        ensure_same_clinic(db.query(InsuranceProvider).filter(InsuranceProvider.id == insurer_id).first(), user)
    if consultation_id:
        consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), user)
        if consultation.consultation_type == "video":
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")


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
    payload: InvoiceIn, user: User = Depends(require_perm("billing.manage", "patients.write")), db: Session = Depends(get_db)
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
    _maybe_email_invoices(db, clinic, [inv])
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
    consultation_id: int, user: User = Depends(require_perm("billing.manage", "patients.write")), db: Session = Depends(get_db)
):
    """Invoice a consultation. With an active insurance policy tied to an insurer the fee is
    split: insurer invoice (coverage %, or fee - fixed copay) + patient invoice (the rest)."""
    clinic = _my_clinic(db, user)
    c = ensure_same_clinic(
        db.query(Consultation).filter(Consultation.id == consultation_id).first(), user)
    if c.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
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

    if db.query(Payment).filter(Payment.consultation_id == c.id, Payment.method == "package").first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Consultation already covered by a package")

    # 1) Prepaid package (bono): consumes a session instead of invoicing again
    pkg = _usable_package(db, c)
    if pkg:
        pkg.used_sessions += 1
        if pkg.used_sessions >= pkg.total_sessions:
            pkg.status = "exhausted"
        # the doctor still earns their share: record the session's value as a collected payment
        per_session = _money(D(str(pkg.price)) / max(pkg.total_sessions, 1))
        existing = db.query(Payment).filter(Payment.consultation_id == c.id).first()
        if not existing:
            db.add(Payment(consultation_id=c.id, clinic_id=c.clinic_id, amount=per_session, currency="EUR",
                           status="completed", method="package", completed_at=datetime.utcnow()))
        db.commit()
        return []

    # 2) First-visit discount configured on the service (100 = free first consultation)
    first_disc = D(0)
    if svc and D(str(svc.first_visit_discount_pct or 0)) > 0 and _is_first_visit(db, c):
        first_disc = _money(fee * D(str(svc.first_visit_discount_pct)) / 100)
    fee_billable = fee - first_disc

    payment = db.query(Payment).filter(Payment.consultation_id == c.id).first()
    direct_payment_received = bool(
        payment and payment.status == "completed" and payment.method in {"cash", "card", "transfer"}
    )
    # A direct payment recorded from the agenda belongs to the patient. Do not
    # also create an insurer receivable for the same consultation.
    policy = _active_policy(db, c.patient_id) if fee_billable > 0 and not direct_payment_received else None
    created = []
    if first_disc > 0:
        desc_first = {"description": f"Descuento primera consulta ({float(svc.first_visit_discount_pct):g}%)", "quantity": 1,
                      "unit_price": -first_disc, "tax_pct": float(tax)}
    if policy and policy.provider_id:
        fee = fee_billable  # the insurer/copay split is calculated on what is actually billable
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
        lines = [{"description": desc, "quantity": 1, "unit_price": fee, "tax_pct": float(tax)}]
        if first_disc > 0:
            lines.append(desc_first)
        created.append(_build_invoice(
            db, clinic, user, patient_id=c.patient_id, payer_type="patient", insurer_id=None,
            consultation_id=c.id, lines=lines, due_date=None, notes=None))
    if first_disc > 0 and policy and policy.provider_id and created:
        created[-1].notes = ((created[-1].notes or "") + f" Incluye descuento de primera consulta ({first_disc} €).").strip()
    if direct_payment_received:
        patient_invoice = next((inv for inv in created if inv.payer_type == "patient"), None)
        if patient_invoice and D(str(payment.amount)) >= _money(patient_invoice.total):
            patient_invoice.status = "paid"
            patient_invoice.paid_at = payment.completed_at or datetime.utcnow()
            patient_invoice.payment_method = payment.method
            patient_invoice.payment_reference = payment.payment_reference
    db.commit()
    for inv in created:
        db.refresh(inv)
        if inv.payer_type == "patient" and inv.status == "paid":
            _sync_consultation_payment(db, inv, inv.payment_method or "bonificada")
    db.commit()
    _maybe_email_invoices(db, clinic, created)
    return [_invoice_out(i, detail=True) for i in created]


def _usable_package(db: Session, c: Consultation) -> "PatientPackage | None":
    today = date.today()
    rows = (
        db.query(PatientPackage)
        .filter(PatientPackage.patient_id == c.patient_id, PatientPackage.clinic_id == c.clinic_id, PatientPackage.status == "active")
        .order_by(PatientPackage.id).all()
    )
    for p in rows:
        if p.used_sessions >= p.total_sessions or (p.valid_until and p.valid_until < today):
            continue
        if p.service_id and p.service_id != c.service_id:
            continue
        return p
    return None


def _is_first_visit(db: Session, c: Consultation) -> bool:
    """First time this patient is invoiced for a consultation (cancelled invoices and package sessions count as visits)."""
    prior_invoice = db.query(PatientInvoice).filter(
        PatientInvoice.patient_id == c.patient_id, PatientInvoice.consultation_id.isnot(None),
        PatientInvoice.consultation_id != c.id, PatientInvoice.status != "cancelled").first()
    prior_package = db.query(Payment).filter(Payment.method == "package", Payment.consultation_id != c.id).join(
        Consultation, Consultation.id == Payment.consultation_id).filter(Consultation.patient_id == c.patient_id).first()
    return not prior_invoice and not prior_package


def _maybe_email_invoices(db: Session, clinic: Clinic, invoices: list) -> None:
    if clinic.email_invoices:
        for inv in invoices:
            if inv.payer_type == "patient":
                _email_invoice(db, inv, quiet=True)


@router.get("/invoices/verify-chain")
def verify_chain(user: User = Depends(require_perm("billing.view")), db: Session = Depends(get_db)):
    """Recompute the hash chain: any edited/deleted invoice breaks every link after it."""
    rows = (db.query(PatientInvoice).filter(PatientInvoice.clinic_id == user.clinic_id, PatientInvoice.record_hash.isnot(None))
            .order_by(PatientInvoice.id).all())
    prev, broken = "", []
    for r in rows:
        if r.prev_hash != prev or _record_hash(r) != r.record_hash:
            broken.append(r.number)
        prev = r.record_hash
    return {"checked": len(rows), "valid": not broken, "broken": broken}


@router.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int, user: User = Depends(require_perm("billing.view", "patients.write")), db: Session = Depends(get_db)):
    inv = ensure_same_clinic(db.query(PatientInvoice).filter(PatientInvoice.id == invoice_id).first(), user)
    out = _invoice_out(inv, detail=True)
    out["clinic"] = _clinic_out(db.query(Clinic).filter(Clinic.id == inv.clinic_id).first())
    return out


def _sync_consultation_payment(db: Session, inv: PatientInvoice, method: str):
    """Paid invoices feed doctor earnings/settlements through the consultation's Payment row."""
    if not inv.consultation_id or inv.payer_type != "patient":
        return
    paid_total = db.query(func.coalesce(func.sum(PatientInvoice.total), 0)).filter(
        PatientInvoice.consultation_id == inv.consultation_id,
        PatientInvoice.payer_type == "patient",
        PatientInvoice.status == "paid",
    ).scalar()
    pay = db.query(Payment).filter(Payment.consultation_id == inv.consultation_id).first()
    if not pay:
        pay = Payment(consultation_id=inv.consultation_id, clinic_id=inv.clinic_id, currency=inv.currency)
        db.add(pay)
    pay.amount = paid_total
    pay.method = method
    pay.status = "completed"
    pay.completed_at = datetime.utcnow()
    pay.payment_reference = inv.payment_reference


@router.post("/invoices/{invoice_id}/pay")
def pay_invoice(
    invoice_id: int, payload: PayIn,
    user: User = Depends(require_perm("billing.manage")), db: Session = Depends(get_db),
):
    inv = ensure_same_clinic(db.query(PatientInvoice).filter(PatientInvoice.id == invoice_id).first(), user)
    if inv.payer_type == "insurer":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Registra el ingreso real desde Cobros de aseguradoras")
    if inv.status != "issued":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"Invoice is {inv.status}")
    inv.status, inv.paid_at = "paid", datetime.utcnow()
    inv.payment_method = "insurance" if inv.payer_type == "insurer" else payload.method
    inv.payment_reference = payload.reference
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
    if _invoice_collected(inv) > 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="La factura tiene cobros registrados. Registra primero la devolución o nota de crédito correspondiente.",
        )
    was_paid = inv.status == "paid"
    inv.status = "cancelled"
    db.flush()
    if was_paid and inv.consultation_id:
        _sync_consultation_payment(db, inv, inv.payment_method or "cash")
    db.commit()
    db.refresh(inv)
    return _invoice_out(inv)


@router.post("/consultations/{consultation_id}/invoice-and-pay", status_code=201)
def invoice_and_pay(
    consultation_id: int,
    payload: InvoiceAndPayIn,
    user: User = Depends(require_perm("billing.manage")),
    db: Session = Depends(get_db),
):
    """Generate invoice and register payment in one step from a consultation (manual flow)."""
    clinic = _my_clinic(db, user)
    c = ensure_same_clinic(
        db.query(Consultation).filter(Consultation.id == consultation_id).first(), user)
    if c.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    policy = _active_policy(db, c.patient_id)
    if policy and policy.provider_id:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Este paciente tiene aseguradora. Emite las facturas por pagador y registra los cobros reales por separado.",
        )

    # Check if already invoiced
    if db.query(PatientInvoice).filter(
        PatientInvoice.consultation_id == c.id, PatientInvoice.status != "cancelled"
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Consulta ya facturada")

    # Patient invoicing is a core feature — no add-on gate needed

    # Get price
    svc = db.query(ClinicService).filter(ClinicService.id == c.service_id).first() if c.service_id else None
    fee = _money(payload.price_override if payload.price_override is not None
                 else (c.price if c.price is not None else (svc.price if svc else 0)))
    if fee <= 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
            detail="La consulta no tiene precio; establece una tarifa o indica el precio")
    tax = D(str(svc.tax_pct if svc else clinic.default_tax_pct or 0))
    desc = f"{svc.name if svc else 'Consulta ' + (c.specialty or '')} — {c.scheduled_at:%d/%m/%Y}"

    # Build invoice
    lines = [{"description": desc, "quantity": 1, "unit_price": fee, "tax_pct": float(tax)}]
    inv = _build_invoice(
        db, clinic, user, patient_id=c.patient_id, payer_type="patient", insurer_id=None,
        consultation_id=c.id, lines=lines, due_date=None, notes=payload.notes)

    # Mark as paid immediately
    inv.status = "paid"
    inv.paid_at = datetime.utcnow()
    inv.payment_method = payload.method
    inv.payment_reference = payload.reference
    db.flush()
    _sync_consultation_payment(db, inv, payload.method)
    db.commit()
    db.refresh(inv)
    _maybe_email_invoices(db, clinic, [inv])

    result = _invoice_out(inv, detail=True)
    result["payment"] = {
        "method": payload.method,
        "reference": payload.reference,
        "amount": float(inv.total),
        "status": "completed"
    }
    return result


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
        .filter(or_(Payment.method != "insurance", Payment.method.is_(None)))
        .order_by(Payment.created_at.desc())
        .limit(min(limit, 1000))
        .all()
    )
    return [
        {
            "id": p.id, "amount": float(p.amount), "currency": p.currency, "status": p.status,
            "method": p.method, "created_at": p.created_at.isoformat() if p.created_at else None,
            "payment_reference": p.payment_reference or p.stripe_payment_intent_id,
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
    rows = clinic_scoped(db.query(PatientInvoice), PatientInvoice, user).options(
        joinedload(PatientInvoice.insurance_collections),
    ).filter(PatientInvoice.status != "cancelled").all()
    collected = {r.id: _invoice_collected(r) for r in rows}
    pending = {r.id: _invoice_balance(r) for r in rows}

    def tot(fn, values=None):
        return float(sum(((values or {}).get(r.id, r.total) for r in rows if fn(r)), D(0)))

    return {
        "invoiced": tot(lambda r: True),
        "collected": tot(lambda r: True, collected),
        "pending": tot(lambda r: r.status == "issued", pending),
        "pending_patients": tot(lambda r: r.status == "issued" and r.payer_type == "patient", pending),
        "pending_insurers": tot(lambda r: r.status == "issued" and r.payer_type == "insurer", pending),
        "count": len(rows),
    }


class CashRegisterCloseIn(BaseModel):
    business_date: date
    opening_balance: Decimal = Field(Decimal("0"), ge=0, max_digits=10, decimal_places=2)
    withdrawals: Decimal = Field(Decimal("0"), ge=0, max_digits=10, decimal_places=2)
    counted_balance: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    notes: str | None = None


def _cash_close_out(close: CashRegisterClose) -> dict:
    return {
        "id": close.id, "business_date": close.business_date.isoformat(),
        "opening_balance": float(close.opening_balance), "cash_received": float(close.cash_received),
        "withdrawals": float(close.withdrawals), "expected_balance": float(close.expected_balance),
        "counted_balance": float(close.counted_balance), "difference": float(close.difference),
        "notes": close.notes, "created_at": close.created_at.isoformat() if close.created_at else None,
    }


@router.get("/cash-register")
def cash_register(
    business_date: date = Query(default_factory=date.today),
    user: User = Depends(require_perm("billing.view")), db: Session = Depends(get_db),
):
    """Cash movement for one day and recent immutable cash closes."""
    start = datetime.combine(business_date, datetime.min.time())
    end = start + timedelta(days=1)
    cash_received = clinic_scoped(db.query(Payment), Payment, user).filter(
        Payment.status == "completed", Payment.method == "cash",
        Payment.completed_at >= start, Payment.completed_at < end,
    ).with_entities(func.coalesce(func.sum(Payment.amount), 0)).scalar()
    close = db.query(CashRegisterClose).filter(
        CashRegisterClose.clinic_id == user.clinic_id,
        CashRegisterClose.business_date == business_date,
    ).first()
    recent = db.query(CashRegisterClose).filter(
        CashRegisterClose.clinic_id == user.clinic_id,
    ).order_by(CashRegisterClose.business_date.desc()).limit(30).all()
    return {
        "business_date": business_date.isoformat(), "cash_received": float(cash_received or 0),
        "close": _cash_close_out(close) if close else None,
        "recent_closes": [_cash_close_out(row) for row in recent],
    }


@router.post("/cash-register/close", status_code=status.HTTP_201_CREATED)
def close_cash_register(
    payload: CashRegisterCloseIn,
    user: User = Depends(require_perm("billing.manage")), db: Session = Depends(get_db),
):
    existing = db.query(CashRegisterClose).filter(
        CashRegisterClose.clinic_id == user.clinic_id,
        CashRegisterClose.business_date == payload.business_date,
    ).first()
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="La caja de ese día ya está cerrada")
    start = datetime.combine(payload.business_date, datetime.min.time())
    end = start + timedelta(days=1)
    cash_received = clinic_scoped(db.query(Payment), Payment, user).filter(
        Payment.status == "completed", Payment.method == "cash",
        Payment.completed_at >= start, Payment.completed_at < end,
    ).with_entities(func.coalesce(func.sum(Payment.amount), 0)).scalar()
    received = _money(cash_received)
    expected = _money(payload.opening_balance + received - payload.withdrawals)
    close = CashRegisterClose(
        clinic_id=user.clinic_id, business_date=payload.business_date,
        opening_balance=payload.opening_balance, cash_received=received,
        withdrawals=payload.withdrawals, expected_balance=expected,
        counted_balance=payload.counted_balance,
        difference=_money(payload.counted_balance - expected),
        notes=payload.notes, closed_by_id=user.id,
    )
    db.add(close)
    db.commit()
    db.refresh(close)
    return _cash_close_out(close)


# ─── Doctor settlements (liquidación a profesionales) ──────────────────────

@router.get("/settlements")
def settlements(
    month: str = Query(default_factory=lambda: datetime.utcnow().strftime("%Y-%m"), pattern=r"^\d{4}-\d{2}$"),
    user: User = Depends(require_perm("settlements.view")),
    db: Session = Depends(get_db),
):
    """Per professional: collected fees in the month x commission % = amount owed.

    Counts both regular payments (card/cash/transfer) and insurance collections
    (money received from insurers, which may come weeks/months after the consultation).
    """
    start, end = _month_bounds(month)
    from app.models.membership import ClinicMembership

    doctor_memberships = (
        db.query(ClinicMembership)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.clinic_id == user.clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
        )
        .all()
    )

    # Regular payments completed in the month
    pays = (
        clinic_scoped(db.query(Payment), Payment, user)
        .options(joinedload(Payment.consultation))
        .filter(
            Payment.status == "completed", Payment.completed_at >= start, Payment.completed_at < end,
            or_(Payment.method != "insurance", Payment.method.is_(None)),
        )
        .all()
    )
    # Insurance collections registered in the month (insurer paid in this month)
    ins_collections = (
        clinic_scoped(db.query(InsuranceCollection), InsuranceCollection, user)
        .options(joinedload(InsuranceCollection.consultation))
        .filter(InsuranceCollection.collection_date >= start.date(), InsuranceCollection.collection_date < end.date())
        .all()
    )
    # Pending payments
    pending = (
        clinic_scoped(db.query(Payment), Payment, user)
        .options(joinedload(Payment.consultation))
        .filter(Payment.status.in_(["pending", "processing"]),
                or_(Payment.method != "insurance", Payment.method.is_(None)))
        .all()
    )
    # Pending insurer invoices (issued but not yet collected)
    pending_invoices = (
        clinic_scoped(db.query(PatientInvoice), PatientInvoice, user)
        .options(joinedload(PatientInvoice.consultation), joinedload(PatientInvoice.insurance_collections))
        .filter(PatientInvoice.payer_type == "insurer", PatientInvoice.status == "issued")
        .all()
    )

    out = []
    for membership in doctor_memberships:
        d = membership.user
        # Regular payments for this doctor
        mine_payments = [p for p in pays if p.consultation and p.consultation.doctor_id == d.id]
        # Insurance collections for this doctor
        mine_ins = [c for c in ins_collections if c.consultation and c.consultation.doctor_id == d.id]
        collected = sum((D(str(p.amount)) for p in mine_payments), D(0)) + sum((D(str(c.amount)) for c in mine_ins), D(0))
        consultation_ids = {
            *(p.consultation_id for p in mine_payments),
            *(c.consultation_id for c in mine_ins),
        }
        total_consultations = len(consultation_ids)
        pct = D(str(membership.commission_pct or 0))
        share = _money(collected * pct / 100)
        # Pending: payments + insurer invoices for this doctor's consultations
        pending_payments = sum(
            (D(str(p.amount)) for p in pending if p.consultation and p.consultation.doctor_id == d.id), D(0))
        pending_insurer = sum(
            (_invoice_balance(inv) for inv in pending_invoices
             if inv.consultation and inv.consultation.doctor_id == d.id), D(0))
        out.append({
            "doctor_id": d.id, "doctor_name": d.full_name, "specialty": d.specialty,
            "consultations": total_consultations,
            "consultations_payments": len(mine_payments),
            "consultations_insurance": len(mine_ins),
            "collected": float(collected),
            "collected_payments": float(sum((D(str(p.amount)) for p in mine_payments), D(0))),
            "collected_insurance": float(sum((D(str(c.amount)) for c in mine_ins), D(0))),
            "commission_pct": float(pct),
            "doctor_share": float(share), "clinic_share": float(collected - share),
            "pending_collection": float(pending_payments + pending_insurer),
            "pending_payments": float(pending_payments),
            "pending_insurer": float(pending_insurer),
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


# ─── Completed consultations (for insurance collections UI) ────────────────

@router.get("/consultations/completed")
def list_completed_consultations(
    date: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="Filter by consultation date YYYY-MM-DD"),
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$", description="Filter by consultation month YYYY-MM"),
    exclude_collected: bool = Query(True, description="Exclude consultations that already have an insurance collection"),
    user: User = Depends(require_perm("settlements.view")),
    db: Session = Depends(get_db),
):
    """List unpaid insurer invoices, including their remaining balance, for receipt entry."""
    q = clinic_scoped(db.query(PatientInvoice), PatientInvoice, user)\
        .join(Consultation, Consultation.id == PatientInvoice.consultation_id)\
        .options(joinedload(PatientInvoice.consultation).joinedload(Consultation.patient),
                 joinedload(PatientInvoice.consultation).joinedload(Consultation.doctor),
                 joinedload(PatientInvoice.insurer))\
        .filter(PatientInvoice.payer_type == "insurer", PatientInvoice.status == "issued",
                Consultation.status == "completed")

    if date:
        d = datetime.strptime(date, "%Y-%m-%d").date()
        q = q.filter(Consultation.scheduled_at >= datetime.combine(d, datetime.min.time()),
                      Consultation.scheduled_at < datetime.combine(d + timedelta(days=1), datetime.min.time()))
    elif month:
        start, end = _month_bounds(month)
        q = q.filter(Consultation.scheduled_at >= start, Consultation.scheduled_at < end)

    rows = q.order_by(Consultation.scheduled_at.desc(), PatientInvoice.id.desc()).limit(500).all()
    result = []
    for inv in rows:
        consultation = inv.consultation
        collected = _invoice_collected(inv)
        balance_due = max(D(str(inv.total)) - collected, D(0))
        if balance_due <= 0:
            continue
        result.append({
            "id": inv.id, "invoice_id": inv.id, "invoice_number": inv.number,
            "consultation_id": consultation.id,
            "patient_id": consultation.patient_id,
            "patient": {"full_name": consultation.patient.full_name} if consultation.patient else None,
            "doctor_id": consultation.doctor_id,
            "doctor": {"full_name": consultation.doctor.full_name} if consultation.doctor else None,
            "insurer_id": inv.insurer_id,
            "insurer_name": inv.insurer.name if inv.insurer else None,
            "total": float(inv.total), "collected_amount": float(collected),
            "amount_due": float(balance_due),
            "scheduled_at": consultation.scheduled_at.isoformat() if consultation.scheduled_at else None,
            "scheduled_date": consultation.scheduled_at.strftime("%Y-%m-%d") if consultation.scheduled_at else None,
            "status": consultation.status,
        })
    return result


# ─── Insurance Collections (cobros de aseguradoras por día) ────────────────

class InsuranceCollectionIn(BaseModel):
    invoice_id: int | None = None
    consultation_id: int
    insurer_id: int | None = None
    collection_date: date
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    reference: str | None = None
    notes: str | None = None


class InsuranceCollectionBatchItem(BaseModel):
    invoice_id: int | None = None
    consultation_id: int
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    notes: str | None = None


class InsuranceCollectionBatchIn(BaseModel):
    """Register multiple collections at once (one batch from an insurer)."""
    insurer_id: int | None = None
    collection_date: date
    reference: str | None = None
    items: list[InsuranceCollectionBatchItem] = Field(min_length=1)


def _collection_out(c: InsuranceCollection) -> dict:
    consultation = c.consultation
    insurer = c.insurer
    return {
        "id": c.id,
        "invoice_id": c.invoice_id,
        "invoice_number": c.invoice.number if c.invoice else None,
        "consultation_id": c.consultation_id,
        "insurer_id": c.insurer_id,
        "insurer_name": insurer.name if insurer else None,
        "collection_date": c.collection_date.isoformat() if c.collection_date else None,
        "amount": float(c.amount),
        "reference": c.reference,
        "notes": c.notes,
        "doctor_id": consultation.doctor_id if consultation else None,
        "doctor_name": consultation.doctor.full_name if consultation and consultation.doctor else None,
        "patient_name": consultation.patient.full_name if consultation and consultation.patient else None,
        "consultation_date": consultation.scheduled_at.strftime("%Y-%m-%d") if consultation and consultation.scheduled_at else None,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


@router.get("/insurance-collections")
def list_insurance_collections(
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$", description="Filter by collection month"),
    insurer_id: int | None = Query(None, description="Filter by insurer"),
    user: User = Depends(require_perm("settlements.view")),
    db: Session = Depends(get_db),
):
    """List insurance collections, optionally filtered by month and insurer."""
    q = clinic_scoped(db.query(InsuranceCollection), InsuranceCollection, user).options(
        joinedload(InsuranceCollection.consultation).joinedload(Consultation.doctor),
        joinedload(InsuranceCollection.consultation).joinedload(Consultation.patient),
        joinedload(InsuranceCollection.insurer),
    ).order_by(InsuranceCollection.collection_date.desc(), InsuranceCollection.id.desc())
    if month:
        start, end = _month_bounds(month)
        q = q.filter(InsuranceCollection.collection_date >= start.date(), InsuranceCollection.collection_date < end.date())
    if insurer_id is not None:
        q = q.filter(InsuranceCollection.insurer_id == insurer_id)
    rows = q.all()
    return [_collection_out(r) for r in rows]


@router.post("/insurance-collections")
def create_insurance_collection(
    payload: InsuranceCollectionIn,
    user: User = Depends(require_perm("settlements.view")),
    db: Session = Depends(get_db),
):
    """Register real insurer money against the matching issued invoice."""
    clinic = _my_clinic(db, user)
    collection = _record_insurance_collection(
        db, clinic, user, invoice_id=payload.invoice_id, consultation_id=payload.consultation_id,
        insurer_id=payload.insurer_id, collection_date=payload.collection_date,
        amount=payload.amount, reference=payload.reference, notes=payload.notes,
    )
    db.commit()
    return {"ok": True, "collection_id": collection.id, "invoice_id": collection.invoice_id,
            "message": f"Cobro registrado: {payload.amount}€ para la factura {collection.invoice.number}"}


def _record_insurance_collection(
    db: Session, clinic: Clinic, user: User, *, invoice_id: int | None, consultation_id: int,
    insurer_id: int | None, collection_date: date, amount: Decimal, reference: str | None,
    notes: str | None,
) -> InsuranceCollection:
    consultation = db.query(Consultation).filter(
        Consultation.id == consultation_id, Consultation.clinic_id == clinic.id,
    ).first()
    if not consultation or consultation.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Consulta no encontrada")

    if invoice_id is not None:
        invoice = clinic_scoped(db.query(PatientInvoice), PatientInvoice, user).filter(
            PatientInvoice.id == invoice_id,
        ).with_for_update().first()
    else:
        q = clinic_scoped(db.query(PatientInvoice), PatientInvoice, user).filter(
            PatientInvoice.consultation_id == consultation_id,
            PatientInvoice.payer_type == "insurer",
            PatientInvoice.status == "issued",
        )
        if insurer_id is not None:
            q = q.filter(PatientInvoice.insurer_id == insurer_id)
        candidates = q.with_for_update().all()
        if len(candidates) != 1:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail="Selecciona una factura de aseguradora pendiente antes de registrar el cobro",
            )
        invoice = candidates[0]
    if not invoice or invoice.payer_type != "insurer" or invoice.consultation_id != consultation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Factura de aseguradora no encontrada")
    if invoice.status == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="La factura está anulada")
    if insurer_id is not None and invoice.insurer_id != insurer_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="La aseguradora no coincide con la factura")

    # Attach older unlinked receipts to the only matching insurer invoice so they
    # reduce the due balance instead of being silently collected a second time.
    legacy = db.query(InsuranceCollection).filter(
        InsuranceCollection.clinic_id == clinic.id,
        InsuranceCollection.consultation_id == consultation_id,
        InsuranceCollection.insurer_id == invoice.insurer_id,
        InsuranceCollection.invoice_id.is_(None),
    ).with_for_update().all()
    if legacy:
        invoice_count = db.query(PatientInvoice.id).filter(
            PatientInvoice.clinic_id == clinic.id,
            PatientInvoice.consultation_id == consultation_id,
            PatientInvoice.payer_type == "insurer",
            PatientInvoice.insurer_id == invoice.insurer_id,
            PatientInvoice.status != "cancelled",
        ).count()
        if invoice_count != 1:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail="Hay cobros antiguos sin factura asociada y varias facturas posibles. Asocia cada recibo manualmente antes de registrar otro ingreso.",
            )
    for receipt in legacy:
        receipt.invoice = invoice
    db.flush()
    previously_collected = db.query(func.coalesce(func.sum(InsuranceCollection.amount), 0)).filter(
        InsuranceCollection.invoice_id == invoice.id,
    ).scalar()
    balance = _money(invoice.total) - _money(previously_collected)
    if invoice.status == "paid" and _money(previously_collected) == 0:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="La factura ya está marcada como cobrada")
    if balance <= 0:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="La factura ya no tiene saldo pendiente")
    if invoice.status == "paid":
        invoice.status, invoice.paid_at, invoice.payment_method = "issued", None, None
    amount = _money(amount)
    if amount > balance:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail=f"El cobro supera el saldo pendiente de {balance:.2f} €",
        )

    collection = InsuranceCollection(
        clinic_id=clinic.id, invoice=invoice, consultation_id=consultation_id,
        insurer_id=invoice.insurer_id, collection_date=collection_date, amount=amount,
        reference=reference, notes=notes, created_by_id=user.id,
    )
    db.add(collection)
    db.flush()
    total_collected = _money(previously_collected) + amount
    if total_collected >= _money(invoice.total):
        invoice.status, invoice.paid_at, invoice.payment_method = (
            "paid", datetime.combine(collection_date, datetime.min.time()), "insurance",
        )
    return collection


@router.post("/insurance-collections/batch")
def create_insurance_collection_batch(
    payload: InsuranceCollectionBatchIn,
    user: User = Depends(require_perm("settlements.view")),
    db: Session = Depends(get_db),
):
    """Register an insurer batch atomically, associating each amount with its invoice."""
    clinic = _my_clinic(db, user)
    created = 0
    batch_insurer_id = payload.insurer_id
    first_item = True
    for item in payload.items:
        collection = _record_insurance_collection(
            db, clinic, user, invoice_id=item.invoice_id, consultation_id=item.consultation_id,
            insurer_id=payload.insurer_id, collection_date=payload.collection_date,
            amount=item.amount, reference=payload.reference, notes=item.notes,
        )
        if first_item:
            batch_insurer_id = collection.insurer_id
            first_item = False
        elif collection.insurer_id != batch_insurer_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Un lote no puede mezclar aseguradoras")
        created += 1
    db.commit()
    return {"ok": True, "created": created, "message": f"{created} cobros registrados"}


@router.delete("/insurance-collections/{collection_id}")
def delete_insurance_collection(
    collection_id: int,
    user: User = Depends(require_perm("settlements.view")),
    db: Session = Depends(get_db),
):
    """Delete an insurance collection record."""
    c = ensure_same_clinic(db.query(InsuranceCollection).filter(InsuranceCollection.id == collection_id).first(), user)
    invoice = c.invoice
    db.delete(c)
    db.flush()
    if invoice:
        remaining = db.query(func.coalesce(func.sum(InsuranceCollection.amount), 0)).filter(
            InsuranceCollection.invoice_id == invoice.id,
        ).scalar()
        if D(str(remaining or 0)) < D(str(invoice.total)):
            invoice.status, invoice.paid_at, invoice.payment_method = "issued", None, None
    db.commit()
    return {"ok": True}


# ─── Staff ─────────────────────────────────────────────────────────────────

class StaffUpdate(BaseModel):
    tax_id: str | None = None
    address: str | None = None
    irpf_pct: float | None = Field(None, ge=0, le=60)
    license_number: str | None = None
    full_name: str | None = None
    role: str | None = None
    specialty: str | None = None
    is_active: bool | None = None
    is_medical_professional: bool | None = None
    commission_pct: float | None = Field(None, ge=0, le=100)


def _staff_out(u: User, membership=None) -> dict:
    role = membership.role if membership else u.role
    commission_pct = membership.commission_pct if membership else u.commission_pct
    member_active = membership.status == "active" if membership else u.is_active
    out = {
        "id": u.id, "membership_id": membership.id if membership else None,
        "email": u.email, "full_name": u.full_name, "role": role,
        "specialty": u.specialty, "license_number": u.license_number, "is_active": member_active and u.is_active,
        "is_medical_professional": bool(membership.is_medical_professional) if membership else role in {"specialist", "medical_admin"},
        "commission_pct": float(commission_pct or 0),
        "tax_id": u.tax_id, "address": u.address,
        "irpf_pct": float(u.irpf_pct) if u.irpf_pct is not None else None,
        "last_login": u.last_login.isoformat() if u.last_login else None,
        "is_demo": bool(getattr(u, "is_demo", False)),
    }
    # For demo accounts, expose the plain-text password so testers can log in
    if out["is_demo"] and membership and not any(
        other.id != membership.id and other.status == "active" for other in u.memberships
    ):
        out["demo_password"] = "Demo123!"
    return out


@router.get("/staff")
def list_staff(user: User = Depends(require_perm("staff.manage")), db: Session = Depends(get_db)):
    from app.models.membership import ClinicMembership

    rows = (
        db.query(ClinicMembership)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(ClinicMembership.clinic_id == user.clinic_id, User.is_superuser.isnot(True))
        .order_by(User.full_name)
        .all()
    )
    return [_staff_out(membership.user, membership) for membership in rows]


@router.patch("/staff/{user_id}")
def update_staff(
    user_id: int, payload: StaffUpdate,
    user: User = Depends(require_perm("staff.manage")), db: Session = Depends(get_db),
):
    from app.models.membership import ClinicMembership

    membership = db.query(ClinicMembership).filter(
        ClinicMembership.user_id == user_id,
        ClinicMembership.clinic_id == user.clinic_id,
    ).first()
    if not membership:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    data = payload.model_dump(exclude_unset=True)
    if membership.role == "owner" and user.role != "owner" and not user.is_superuser:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only an owner can modify an owner")
    if "role" in data:
        allowed_roles = {"owner", "medical_admin", "administration", "reception", "specialist"}
        if data["role"] not in allowed_roles:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid role")
        if (data["role"] == "owner" or membership.role == "owner") and user.role != "owner" and not user.is_superuser:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only an owner can change owner roles")
        if data["role"] == "medical_admin" and user.role != "owner" and not user.is_superuser:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only an owner can assign medical administrators")
    from app.services.billing import free_plan_cap_error

    # Free plans have hard caps: reactivating someone, or turning a non-clinical user into a clinical one, must fit them
    new_role = data.get("role", membership.role)
    is_clinical = lambda role, flag=False: role in ("specialist", "medical_admin") or bool(flag)  # noqa: E731
    now_clinical = is_clinical(new_role, data.get("is_medical_professional", membership.is_medical_professional))
    reactivating = data.get("is_active") is True and membership.status != "active"
    turns_clinical = membership.status == "active" and now_clinical and not is_clinical(membership.role, membership.is_medical_professional)
    if reactivating or turns_clinical:
        cap = free_plan_cap_error(db, user.clinic_id, new_role, now_clinical)
        if cap:
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, detail=cap)
    if target.id == user.id and (data.get("is_active") is False or ("role" in data and data["role"] != user.role)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="You cannot deactivate or demote yourself")
    removing_owner = membership.role == "owner" and (
        data.get("role", "owner") != "owner" or data.get("is_active", membership.status == "active") is False
    )
    if removing_owner:
        other_owners = db.query(ClinicMembership.id).filter(
            ClinicMembership.clinic_id == user.clinic_id,
            ClinicMembership.role == "owner",
            ClinicMembership.status == "active",
            ClinicMembership.id != membership.id,
        ).count()
        if not other_owners:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="La clínica debe conservar al menos un propietario activo")
    for k, v in data.items():
        if k == "role":
            membership.role = v
        elif k == "is_active":
            membership.status = "active" if v else "inactive"
        elif k == "commission_pct":
            membership.commission_pct = v
        elif k == "is_medical_professional":
            membership.is_medical_professional = v
        elif k in {"tax_id", "address", "irpf_pct", "license_number", "full_name", "specialty"}:
            setattr(target, k, v)
    membership.updated_at = datetime.utcnow()
    if membership.status != "active":
        db.query(ClinicWorkstationSession).filter(
            ClinicWorkstationSession.clinic_id == membership.clinic_id,
            ClinicWorkstationSession.user_id == membership.user_id,
        ).delete(synchronize_session=False)
    db.commit()
    db.refresh(target)
    db.refresh(membership)
    return _staff_out(target, membership)


@router.post("/staff/{user_id}/reset-password")
def reset_staff_password(
    user_id: int, user: User = Depends(require_perm("staff.manage")), db: Session = Depends(get_db)
):
    target = ensure_same_clinic(db.query(User).filter(User.id == user_id).first(), user)
    from app.models.membership import ClinicMembership

    target_role = db.query(ClinicMembership.role).filter(
        ClinicMembership.user_id == user_id, ClinicMembership.clinic_id == user.clinic_id
    ).scalar()
    if target_role == "owner" and user.role != "owner" and not user.is_superuser:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Only an owner can reset an owner's password")
    if getattr(target, "is_demo", False):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="No se puede cambiar la contraseña de un usuario demo")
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
    from app.services.billing import addon_units_used, calculate_monthly_bill, clinic_licenses, effective_terms

    clinic = _my_clinic(db, user)
    month = datetime.utcnow().strftime("%Y-%m")
    bill = calculate_monthly_bill(clinic.id, month, db)
    plan = clinic.plan
    terms = effective_terms(clinic, db) if plan else {}
    catalog = db.query(Addon).filter(
        Addon.is_active.is_(True), Addon.code.notin_(RETIRED_ADDON_CODES)
    ).order_by(Addon.name).all()
    mine = {a.addon_code: a for a in db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic.id).all()}
    invoices = (
        db.query(Invoice).filter(Invoice.clinic_id == clinic.id).order_by(Invoice.month.desc()).limit(24).all()
    )
    return {
        "clinic": {"id": clinic.id, "name": clinic.name, "status": clinic.status,
                   "trial_ends_at": clinic.trial_ends_at.isoformat() if clinic.trial_ends_at else None},
        "plan": {
            "name": plan.name, "monthly_price": float(terms["monthly_price"]), "currency": plan.currency,
            "doctors_limit": terms["doctors_limit"], "excess_doctor_price": float(terms["excess_doctor_price"]),
            "included_workstations": terms["included_workstations"],
            "excess_workstation_price": float(terms["excess_workstation_price"]),
            "included_users": terms["included_users"], "excess_user_price": float(terms["excess_user_price"]),
            "custom_terms": terms["custom"],
        } if plan else None,
        "licenses": clinic_licenses(clinic.id, db),
        "billable_workstations": clinic.billable_workstations or 1,
        "seats": clinic_licenses(clinic.id, db)["total"],
        "estimate": {"month": month, **bill},
        "addons": [
            {"code": a.code, "name": a.name, "description": a.description,
             "enabled": clinic_has_addon(db, clinic.id, a.code),
             "trial_included": clinic.status == "trial" and clinic_has_addon(db, clinic.id, a.code),
             "price": float(mine[a.code].custom_price if mine.get(a.code) and mine[a.code].custom_price is not None
                            else a.monthly_price),
             "pricing_model": a.pricing_model, "released": a.released is not False,
             "included_units": a.included_units or 0, "unit_price": float(a.unit_price or 0), "unit_label": a.unit_label,
             "quantity": (mine[a.code].quantity or 1) if mine.get(a.code) else 1,
             "used_units": addon_units_used(clinic.id, a.code, month, db) if a.pricing_model == "metered" else None}
            for a in catalog
        ],
        "invoices": [
            {"id": i.id, "month": i.month, "total_amount": float(i.total_amount), "status": i.status,
             "due_date": i.due_date.isoformat() if i.due_date else None,
             "paid_at": i.paid_at.isoformat() if i.paid_at else None}
            for i in invoices
        ],
    }


# ─── Logo (used in the app, invoices and documents) ────────────────────────

MAX_LOGO = 500_000
LOGO_TYPES = {"image/png", "image/jpeg", "image/webp"}


@router.post("/logo")
async def upload_logo(
    file: UploadFile = File(...), user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)
):
    data = await file.read()
    if file.content_type not in LOGO_TYPES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Formato no válido: usa PNG, JPG o WebP")
    if len(data) > MAX_LOGO:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El logo no puede superar 500 KB")
    clinic = _my_clinic(db, user)
    clinic.logo_data, clinic.logo_mime = data, file.content_type
    clinic.logo_url = f"/api/v1/clinic/logo/{clinic.id}?v={int(datetime.utcnow().timestamp())}"
    db.commit()
    return {"logo_url": clinic.logo_url}


@router.delete("/logo")
def delete_logo(user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)):
    clinic = _my_clinic(db, user)
    clinic.logo_data = clinic.logo_mime = clinic.logo_url = None
    db.commit()
    return {"detail": "Logo removed"}


@router.get("/logo/{clinic_id}")
def get_logo(clinic_id: int, db: Session = Depends(get_db)):
    """Public on purpose: it is a brand asset shown on login/booking pages."""
    c = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not c or not c.logo_data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No logo")
    return Response(c.logo_data, media_type=c.logo_mime or "image/png", headers={"Cache-Control": "public, max-age=3600"})


# ─── Our invoices to the clinic: fiscal data, card on file, payment ────────

class BillingInfoIn(BaseModel):
    company_name: str | None = None
    vat_name: str | None = None
    address: str | None = None
    city: str | None = None
    zip_code: str | None = None
    country: str | None = None
    email: EmailStr | None = None


def _billing_out(
    b: ClinicBilling, effective_email: str | None = None, email_source: str = "missing"
) -> dict:
    return {
        "company_name": b.company_name, "vat_name": b.vat_name, "address": b.address, "city": b.city,
        "zip_code": b.zip_code, "country": b.country or "ES", "email": b.email,
        "effective_email": effective_email, "email_source": email_source, "vat_excluded": bool(b.vat_excluded),
        "card": {"brand": b.card_brand, "last4": b.card_last4, "exp": b.card_exp} if b.payment_method_id else None,
        "gateway_live": __import__("app.services.gateway", fromlist=["is_live"]).is_live(),
    }


@router.get("/billing/info")
def billing_info(user: User = Depends(require_perm("subscription.view")), db: Session = Depends(get_db)):
    from app.services.saas_billing import get_billing, resolve_billing_contact

    clinic = _my_clinic(db, user)
    billing = get_billing(db, clinic.id)
    effective_email, email_source = resolve_billing_contact(db, clinic.id, billing)
    return _billing_out(billing, effective_email, email_source)


@router.put("/billing/info")
def set_billing_info(
    payload: BillingInfoIn, user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)
):
    from app.services.saas_billing import get_billing, resolve_billing_contact

    clinic = _my_clinic(db, user)
    b = get_billing(db, clinic.id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(b, k, str(v) if k == "email" and v else v)
    db.commit()
    effective_email, email_source = resolve_billing_contact(db, clinic.id, b)
    return _billing_out(b, effective_email, email_source)


@router.get("/onboarding")
def onboarding(user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)):
    """Checklist to get a new clinic operational. The card is what we charge the subscription to."""
    from app.services.saas_billing import get_billing

    c = _my_clinic(db, user)
    b = get_billing(db, c.id)
    from app.services.saas_billing import resolve_billing_contact

    billing_email, _ = resolve_billing_contact(db, c.id, b)
    from app.models.membership import ClinicMembership

    doctors = (
        db.query(ClinicMembership.id)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.clinic_id == c.id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
        )
        .count()
    )
    free = bool(c.plan and c.plan.is_free)
    steps = ([] if free else [
        {"key": "card", "label": "Añade la tarjeta de la clínica (con ella cobramos la suscripción)", "done": bool(b.payment_method_id), "href": "/admin/subscription"},
        {"key": "billing", "label": "Completa tus datos de facturación y correo de contacto", "done": bool(b.company_name and b.vat_name and billing_email), "href": "/admin/subscription"},
    ]) + [
        {"key": "clinic", "label": "Datos de la clínica para tus facturas (dirección, teléfono)", "done": bool(c.tax_id and c.address), "href": "/admin/settings"},
        {"key": "logo", "label": "Sube el logo de la clínica", "done": bool(c.logo_data), "href": "/admin/settings"},
        {"key": "team", "label": "Da de alta a tus médicos", "done": doctors > 0, "href": "/admin/personal"},
        {"key": "services", "label": "Define tus tarifas", "done": db.query(ClinicService).filter(ClinicService.clinic_id == c.id).count() > 0, "href": "/admin/services"},
    ]
    return {"steps": steps, "complete": all(s["done"] for s in steps)}


@router.get("/plans")
def available_plans(user: User = Depends(require_perm("subscription.view")), db: Session = Depends(get_db)):
    """Plans the owner can choose from (Starter, Professional, Business)."""
    from app.models.plan import Plan as PlanModel

    clinic = _my_clinic(db, user)
    return [{
        "id": p.id, "name": p.name, "description": p.description, "monthly_price": float(p.monthly_price), "is_free": bool(p.is_free),
        "doctors_limit": p.doctors_limit, "included_users": p.included_users, "excess_doctor_price": float(p.excess_doctor_price or 0),
        "included_workstations": p.included_workstations,
        "excess_workstation_price": float(p.excess_workstation_price or 0),
        "excess_user_price": float(p.excess_user_price or 0), "current": p.id == clinic.plan_id,
    } for p in db.query(PlanModel).filter(PlanModel.is_active.is_(True)).order_by(PlanModel.monthly_price).all()]


class ChangePlanIn(BaseModel):
    plan_id: int


def _prorate_for_plan(clinic: Clinic, new_plan: "PlanModel", db: Session) -> dict:
    """Calculate the prorated difference between old and new plan for the current month.

    Returns a dict with:
      - prorate: Decimal (positive = extra charge, negative = credit)
      - old_price: Decimal
      - new_price: Decimal
      - remaining_days: int
      - total_days: int
    """
    from app.services.billing import effective_terms, monthly_plan_charge, prorate_amount

    old_terms = effective_terms(clinic, db) if clinic.plan else None
    old_price = monthly_plan_charge(clinic, clinic.plan, db, old_terms) if clinic.plan else Decimal("0")
    new_price = monthly_plan_charge(clinic, new_plan, db)
    prorate = prorate_amount(old_price, new_price)

    now = datetime.utcnow()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if now.month == 12:
        month_end = now.replace(year=now.year + 1, month=1, day=1)
    else:
        month_end = now.replace(month=now.month + 1, day=1)
    total_days = (month_end - month_start).days
    remaining_days = (month_end - now).days

    return {
        "plan_id": new_plan.id,
        "prorate": float(prorate),
        "old_price": float(old_price),
        "new_price": float(new_price),
        "remaining_days": remaining_days,
        "total_days": total_days,
    }


@router.get("/billing/prorate")
def get_prorate(
    plan_id: int = Query(..., description="Target plan ID"),
    user: User = Depends(require_perm("subscription.view")),
    db: Session = Depends(get_db),
):
    """Preview the prorated charge/credit for switching to a different plan without applying it."""
    from app.models.plan import Plan as PlanModel

    clinic = _my_clinic(db, user)
    new = db.query(PlanModel).filter(PlanModel.id == plan_id, PlanModel.is_active.is_(True)).first()
    if not new:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Plan not found")
    if new.id == clinic.plan_id:
        return {"plan_id": new.id, "prorate": 0.0, "old_price": float(clinic.plan.monthly_price) if clinic.plan else 0, "new_price": float(new.monthly_price), "remaining_days": 0, "total_days": 0}
    return _prorate_for_plan(clinic, new, db)


@router.post("/billing/plan")
def change_plan(p: ChangePlanIn, user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)):
    """Self-service plan change by the owner. Paid plans need a card on file; Free needs the team to fit its caps.
    Clinics with a negotiated deal (custom terms / active discounts) must go through us.

    Prorates the difference for the remaining days of the current month:
    - Upgrade → generates a prorate invoice (charged immediately if card is on file)
    - Downgrade → generates a credit note against the current month's invoice (if it exists)
    """
    import json as _json

    from app.models.plan import Plan as PlanModel
    from app.models.saas import ClinicDiscount, ClinicPlanOverride
    from app.services.billing import active_discounts, clinic_licenses, effective_terms, monthly_plan_charge, prorate_amount
    from app.services.plan_history import log_change
    from app.services.saas_billing import (
        charge_invoice,
        credit_note,
        get_billing,
        register_invoice,
        resolve_billing_contact,
    )

    clinic = _my_clinic(db, user)
    new = db.query(PlanModel).filter(PlanModel.id == p.plan_id, PlanModel.is_active.is_(True)).first()
    if not new:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Plan not found")
    if new.id == clinic.plan_id:
        return {"plan": new.name, "prorate": 0.0}
    if db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic.id).first() or active_discounts(clinic.id, db):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Tu clínica tiene condiciones especiales: contacta con nosotros para cambiar de plan.")
    billing = get_billing(db, clinic.id)
    # Validate fiscal data for paid plans
    if not new.is_free and new.monthly_price > 0:
        missing = []
        if not clinic.legal_name:
            missing.append("razón social")
        if not clinic.tax_id:
            missing.append("NIF/CIF")
        if not clinic.address:
            missing.append("dirección fiscal")
        billing_email, _ = resolve_billing_contact(db, clinic.id, billing)
        if not billing_email:
            missing.append("correo corporativo o email del owner")
        if missing:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"No se puede pasar a un plan de pago sin datos fiscales completos. Faltan: {', '.join(missing)}. Rellene los datos fiscales en Ajustes de la clínica.",
            )

    if new.is_free:
        lic = clinic_licenses(clinic.id, db)
        if lic["doctors"] > (new.doctors_limit or 0) or lic["admins"] > (new.included_users or 0):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"El plan gratuito admite {new.doctors_limit} facultativos y {new.included_users} administrativos: desactiva usuarios antes de bajar de plan.")
    elif not billing.payment_method_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Añade primero la tarjeta de la clínica: es el medio de pago de los planes de pago.")

    # Calculate prorate
    from decimal import Decimal as D

    old_terms = effective_terms(clinic, db) if clinic.plan else None
    old_price = monthly_plan_charge(clinic, clinic.plan, db, old_terms) if clinic.plan else D("0")
    new_price = monthly_plan_charge(clinic, new, db)
    prorate = prorate_amount(old_price, new_price)
    month = datetime.utcnow().strftime("%Y-%m")

    old_name = clinic.plan.name if clinic.plan else "—"

    # Apply the plan change
    clinic.plan_id = new.id
    if clinic.status == "trial" and not new.is_free:
        clinic.status = "active"
    db.commit()

    # Handle prorate
    prorate_action = None
    if prorate > 0:
        # Upgrade: generate a prorate invoice for the remaining days
        prorate_inv = Invoice(
            clinic_id=clinic.id,
            month=month,
            plan_base_price=prorate,
            excess_consultations=0,
            excess_doctors=0,
            excess_users=0,
            excess_charges=D("0"),
            addons_charges=D("0"),
            discount_total=D("0"),
            total_amount=prorate,
            lines=_json.dumps([{"concept": f"Prorrateo: {old_name} → {new.name} ({prorate_amount(old_price, new_price)} días restantes)", "qty": 1, "unit": float(prorate), "amount": float(prorate)}]),
            currency=new.currency,
            status="draft",
            due_date=datetime.utcnow(),
        )
        db.add(prorate_inv)
        db.flush()
        prorate_inv = register_invoice(db, prorate_inv)
        # Try to charge immediately if card is on file
        if billing.payment_method_id:
            try:
                att = charge_invoice(db, prorate_inv)
                if att.success:
                    prorate_action = "charged"
                else:
                    prorate_action = "pending"
            except Exception:
                prorate_action = "pending"
        else:
            prorate_action = "pending"
    elif prorate < 0:
        # Downgrade: credit note against the current month's invoice
        current_inv = (
            db.query(Invoice)
            .filter(Invoice.clinic_id == clinic.id, Invoice.month == month, Invoice.kind != "credit_note")
            .first()
        )
        if current_inv and current_inv.status in ("sent", "draft", "overdue", "paid"):
            try:
                credit_note(db, current_inv, amount=float(-prorate), reason=f"Prorrateo: {old_name} → {new.name} (bajada de plan)")
                prorate_action = "credited"
            except Exception:
                prorate_action = "credit_failed"
        else:
            prorate_action = "no_invoice_to_credit"

    log_change(
        db, clinic.id, user, "plan_changed_by_owner",
        f"{old_name} → {new.name} · prorate: {prorate} EUR ({prorate_action or 'none'})"
    )

    return {
        "plan": new.name,
        "prorate": float(prorate),
        "prorate_action": prorate_action,
    }


@router.post("/billing/card/demo-setup")
def card_demo_setup(
    user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)
):
    """Simulate saving a test card without redirecting to Stripe. Use during demos.

    Saves a Visa 4242 card directly to the clinic's billing record.
    Works with both FakeGateway and real Stripe test mode (sk_test_ keys).
    Logs the action in the plan history audit trail.
    """
    import os

    from app.services.gateway import FakeGateway, get_gateway
    from app.services.plan_history import log_change
    from app.services.saas_billing import get_billing

    stripe_key = os.getenv("STRIPE_SECRET_KEY", "")
    clinic = _my_clinic(db, user)
    b = get_billing(db, clinic.id)
    gw = get_gateway()

    # Simulate a card setup session result (Visa 4242)
    if isinstance(gw, FakeGateway):
        b.stripe_customer_id = gw.ensure_customer(
            b.stripe_customer_id, name=b.company_name or clinic.name, email=b.email, clinic_id=clinic.id
        )
        card = gw.card_from_session("cs_fake")
        mode = "simulated"
    elif not stripe_key.startswith("sk_test_"):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="La tarjeta demo solo está disponible con FakeGateway o una clave Stripe sk_test_."
        )
    else:
        # Stripe test mode — attach a tokenized test card through a confirmed SetupIntent.
        import stripe

        b.stripe_customer_id = gw.ensure_customer(
            b.stripe_customer_id, name=b.company_name or clinic.name, email=b.email, clinic_id=clinic.id
        )
        stripe.api_key = stripe_key
        frontend_base_url = os.getenv(
            "FRONTEND_BASE_URL", "http://localhost:3000"
        ).rstrip("/")
        try:
            pm = stripe.PaymentMethod.create(
                type="card",
                card={"token": "tok_visa"},
            )
            si = stripe.SetupIntent.create(
                customer=b.stripe_customer_id,
                payment_method=pm.id,
                automatic_payment_methods={"enabled": True, "allow_redirects": "never"},
                usage="off_session",
                confirm=True,
                return_url=f"{frontend_base_url}/admin/subscription",
            )
            if si.status != "succeeded":
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Stripe no pudo confirmar la tarjeta demo.")
            pm = stripe.PaymentMethod.retrieve(si.payment_method)
            c = pm.card
            card = type("CardInfo", (), {
                "payment_method_id": pm.id,
                "brand": c.brand,
                "last4": c.last4,
                "exp": f"{c.exp_month:02d}/{str(c.exp_year)[-2:]}",
            })()
            mode = "stripe_test"
        except stripe.error.StripeError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"Error al guardar tarjeta de prueba: {exc}")

    b.payment_method_id = card.payment_method_id
    b.card_brand = card.brand
    b.card_last4 = card.last4
    b.card_exp = card.exp
    db.commit()

    # Log audit trail for demo card setup
    log_change(db, clinic.id, user, "demo_card_added", f"Tarjeta demo {card.brand} {card.last4} ({mode})")

    # Reactivate if suspended due to trial expiry
    if clinic.status == "suspended" and (clinic.suspension_reason or "").startswith("Prueba gratuita terminada"):
        clinic.status, clinic.suspended_at, clinic.suspension_reason = "active", None, None
        db.commit()

    return _billing_out(b)


@router.post("/billing/card/setup")
def card_setup(
    return_url: str, user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)
):
    """Start the hosted Stripe page where the owner saves the clinic's card. Card-only payments."""
    from app.services.gateway import get_gateway
    from app.services.saas_billing import get_billing

    clinic = _my_clinic(db, user)
    b = get_billing(db, clinic.id)
    gw = get_gateway()
    b.stripe_customer_id = gw.ensure_customer(
        b.stripe_customer_id, name=b.company_name or clinic.name, email=b.email, clinic_id=clinic.id)
    db.commit()
    sep = "&" if "?" in return_url else "?"
    _, url = gw.create_setup_session(
        b.stripe_customer_id, f"{return_url}{sep}card_session={{CHECKOUT_SESSION_ID}}", f"{return_url}{sep}card=cancelled")
    return {"url": url}


@router.post("/billing/card/confirm")
def card_confirm(
    session_id: str, user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)
):
    from app.services.gateway import get_gateway
    from app.services.saas_billing import get_billing

    b = get_billing(db, _my_clinic(db, user).id)
    try:
        card = get_gateway().card_from_session(session_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"No se pudo confirmar la tarjeta: {exc}")
    b.payment_method_id, b.card_brand, b.card_last4, b.card_exp = card.payment_method_id, card.brand, card.last4, card.exp
    db.commit()
    clinic = _my_clinic(db, user)
    if clinic.status == "suspended" and (clinic.suspension_reason or "").startswith("Prueba gratuita terminada"):
        clinic.status, clinic.suspended_at, clinic.suspension_reason = "active", None, None   # card added: trial converts to paid
        db.commit()
    return _billing_out(b)


def _own_invoice(db: Session, user: User, invoice_id: int) -> Invoice:
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv or inv.clinic_id != user.clinic_id or not inv.number:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return inv


@router.get("/billing/invoices")
def my_platform_invoices(user: User = Depends(require_perm("subscription.view")), db: Session = Depends(get_db)):
    from app.schemas.plan import InvoiceOut

    rows = db.query(Invoice).filter(Invoice.clinic_id == user.clinic_id, Invoice.number.isnot(None)).order_by(Invoice.id.desc()).all()
    return [InvoiceOut.model_validate(r).model_dump(mode="json") for r in rows]


@router.post("/billing/invoices/{invoice_id}/pay")
def pay_platform_invoice(
    invoice_id: int, user: User = Depends(require_perm("settings.manage")), db: Session = Depends(get_db)
):
    """Charge the saved card now (retry after a failed automatic attempt)."""
    from app.services.saas_billing import charge_invoice

    inv = _own_invoice(db, user, invoice_id)
    if inv.status == "paid" or inv.kind == "credit_note":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Nothing to pay")
    att = charge_invoice(db, inv, manual=True)
    if att.success and inv.status == "paid":
        from app.services.saas_billing import reactivate_if_clear

        reactivate_if_clear(db, inv.clinic_id)
    return {"success": att.success, "message": att.gateway_status, "status": inv.status}


@router.get("/billing/invoices/{invoice_id}/pdf")
def platform_invoice_pdf(
    invoice_id: int, user: User = Depends(require_perm("subscription.view")), db: Session = Depends(get_db)
):
    from app.services.saas_pdf import saas_invoice_pdf

    inv = _own_invoice(db, user, invoice_id)
    return Response(saas_invoice_pdf(inv), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={inv.name}.pdf"})


# ─── Self-invoices (autofacturas to the professionals) ─────────────────────

def _self_out(s: SelfInvoice, doctor: User | None = None) -> dict:
    return {
        "id": s.id, "number": s.number, "month": s.month, "issue_date": s.issue_date.isoformat(),
        "doctor_id": s.doctor_id, "doctor_name": doctor.full_name if doctor else None, "concept": s.concept,
        "base": float(s.base), "vat_pct": float(s.vat_pct), "vat_total": float(s.vat_total),
        "irpf_pct": float(s.irpf_pct), "irpf_total": float(s.irpf_total), "total": float(s.total),
        "consultations": s.consultations, "status": s.status,
        "paid_at": s.paid_at.isoformat() if s.paid_at else None,
        "payment_method": s.payment_method, "payment_reference": s.payment_reference,
    }


@router.post("/self-invoices/generate")
def generate_self_invoices(
    month: str = Query(..., pattern=r"^\d{4}-\d{2}$"),
    doctor_id: int | None = Query(None, description="Generate for a specific specialist only"),
    user: User = Depends(require_perm("settlements.view")), db: Session = Depends(get_db),
):
    """One autofactura per professional for the month, from what the clinic collected for them."""
    data = settlements(month, user, db)
    clinic = _my_clinic(db, user)
    created = 0
    rows = data["rows"]
    if doctor_id is not None:
        rows = [r for r in rows if r["doctor_id"] == doctor_id]
    for r in rows:
        if r["doctor_share"] <= 0:
            continue
        if db.query(SelfInvoice).filter(SelfInvoice.clinic_id == clinic.id, SelfInvoice.doctor_id == r["doctor_id"],
                                        SelfInvoice.month == month).first():
            continue
        doc = db.query(User).filter(User.id == r["doctor_id"]).first()
        base = D(str(r["doctor_share"]))
        irpf = D(str(doc.irpf_pct or 0))
        year = int(month[:4])
        n = db.query(func.count(SelfInvoice.id)).filter(
            SelfInvoice.clinic_id == clinic.id, SelfInvoice.number.like(f"AF-{year}-%")).scalar() or 0
        irpf_total = _money(base * irpf / 100)
        db.add(SelfInvoice(
            clinic_id=clinic.id, doctor_id=doc.id, number=f"AF-{year}-{n + 1:04d}", month=month,
            issue_date=date.today(), concept=f"Servicios sanitarios prestados en {month} ({r['consultations']} consultas)",
            base=base, vat_pct=0, vat_total=0, irpf_pct=irpf, irpf_total=irpf_total, total=base - irpf_total,
            consultations=r["consultations"],
        ))
        created += 1
    db.commit()
    return {"created": created}


@router.get("/self-invoices")
def list_self_invoices(
    month: str | None = None, mine: bool = False,
    user: User = Depends(require_perm("settlements.view", "earnings.own")), db: Session = Depends(get_db),
):
    q = clinic_scoped(db.query(SelfInvoice), SelfInvoice, user)
    if mine or not has_perm(user, "settlements.view"):
        q = q.filter(SelfInvoice.doctor_id == user.id)
    if month:
        q = q.filter(SelfInvoice.month == month)
    rows = q.order_by(SelfInvoice.id.desc()).limit(500).all()
    docs = {u.id: u for u in db.query(User).filter(User.id.in_({r.doctor_id for r in rows})).all()} if rows else {}
    return [_self_out(r, docs.get(r.doctor_id)) for r in rows]


class SelfInvoicePaymentIn(BaseModel):
    method: str = Field(pattern="^(transfer|cash|other)$")
    reference: str | None = Field(None, max_length=100)


@router.post("/self-invoices/{sid}/{action}")
def self_invoice_action(
    sid: int, action: str, payload: SelfInvoicePaymentIn | None = None,
    user: User = Depends(require_perm("settlements.view")), db: Session = Depends(get_db)
):
    s = ensure_same_clinic(db.query(SelfInvoice).filter(SelfInvoice.id == sid).first(), user)
    if action == "pay" and s.status == "issued":
        if payload is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Registra el método y la referencia del pago realizado")
        s.status, s.paid_at = "paid", datetime.utcnow()
        s.payment_method, s.payment_reference = payload.method, payload.reference
    elif action == "cancel" and s.status != "cancelled":
        s.status = "cancelled"
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid action")
    db.commit()
    return _self_out(s)


@router.get("/self-invoices/{sid}/pdf")
def self_invoice_pdf(
    sid: int, user: User = Depends(require_perm("settlements.view", "earnings.own")), db: Session = Depends(get_db)
):
    from html import escape

    from app.services.pdfs import clinic_header, money, render_pdf

    s = ensure_same_clinic(db.query(SelfInvoice).filter(SelfInvoice.id == sid).first(), user)
    if not has_perm(user, "settlements.view") and s.doctor_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    clinic = db.query(Clinic).filter(Clinic.id == s.clinic_id).first()
    doc = db.query(User).filter(User.id == s.doctor_id).first()
    inner = f"""{clinic_header(clinic, subtitle="Autofactura")}
    <div class="muted" style="margin-bottom:12px">Nº {s.number} · {s.issue_date:%d/%m/%Y} · emitida por el destinatario en nombre del profesional (art. 5 RD 1619/2012)</div>
    <table style="margin-top:14px"><tr><td style="width:50%"><b>Emisor (profesional)</b><br/>{escape(doc.full_name or '')}<br/>NIF: {escape(doc.tax_id or '—')}<br/>{escape(doc.address or '')}</td>
    <td><b>Destinatario</b><br/>{escape((clinic.legal_name or clinic.name) if clinic else '')}<br/>CIF: {escape((clinic.tax_id or '—') if clinic else '')}</td></tr></table>
    <table style="margin-top:18px"><tr><th>Concepto</th><th class="r">Importe</th></tr>
    <tr><td>{escape(s.concept)}</td><td class="r">{money(s.base)}</td></tr></table>
    <table class="tot" style="margin-top:12px;width:260px;margin-left:auto">
    <tr><td>Base imponible</td><td class="r">{money(s.base)}</td></tr>
    <tr><td>IVA ({float(s.vat_pct):g}%)</td><td class="r">{money(s.vat_total)}</td></tr>
    <tr><td>Retención IRPF ({float(s.irpf_pct):g}%)</td><td class="r">-{money(s.irpf_total)}</td></tr>
    <tr><td>Total a pagar</td><td class="r">{money(s.total)}</td></tr></table>
    {('<p class="muted">Pagada el ' + s.paid_at.strftime('%d/%m/%Y') + ' · ' + escape(s.payment_method or 'Método no especificado') + (' · Ref. ' + escape(s.payment_reference) if s.payment_reference else '') + '</p>') if s.status == 'paid' and s.paid_at else ''}
    {'<p style="color:#dc2626"><b>ANULADA</b></p>' if s.status == 'cancelled' else ''}
    <div class="footer-note">Documento generado por Telemed — {s.issue_date:%d/%m/%Y}</div>"""
    return Response(render_pdf(inner), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={s.number}.pdf"})


# ─── Patient invoice PDF + e-mail ──────────────────────────────────────────

def patient_invoice_pdf(db: Session, inv: PatientInvoice) -> bytes:
    from html import escape

    from app.services.pdfs import clinic_header, money, render_pdf

    clinic = db.query(Clinic).filter(Clinic.id == inv.clinic_id).first()
    p, ins = inv.patient, inv.insurer
    to = (f"<b>{escape(ins.name)}</b>{' · CIF ' + escape(ins.tax_id) if ins.tax_id else ''}<br/>{escape(ins.address or '')}<br/>Paciente asegurado: {escape(p.full_name or '') if p else ''}"
          if inv.payer_type == "insurer" and ins else
          f"<b>{escape(p.full_name or '') if p else ''}</b>{' · NIF ' + escape(p.tax_id) if p and p.tax_id else ''}<br/>{escape((p.address or '') if p else '')}")
    rows = "".join(f"<tr><td>{escape(l.description)}</td><td class='r'>{float(l.quantity):g}</td><td class='r'>{money(l.unit_price)}</td>"
                   f"<td class='r'>{float(l.tax_pct):g}%</td><td class='r'>{money(D(str(l.quantity)) * D(str(l.unit_price)))}</td></tr>" for l in inv.lines)
    inner = f"""{clinic_header(clinic, subtitle="Factura")}
    <div class="muted" style="margin-bottom:12px">Nº {escape(inv.number)} · {inv.issue_date:%d/%m/%Y}{(' · vence ' + inv.due_date.strftime('%d/%m/%Y')) if inv.due_date else ''}</div>
    <div class="box"><div class="muted">Facturado a</div>{to}</div>
    <table style="margin-top:18px"><tr><th>Concepto</th><th class="r">Cant.</th><th class="r">Precio</th><th class="r">IVA</th><th class="r">Importe</th></tr>{rows}</table>
    <table class="tot" style="margin-top:12px;width:260px;margin-left:auto">
    <tr><td>Base imponible</td><td class="r">{money(inv.subtotal)}</td></tr><tr><td>IVA</td><td class="r">{money(inv.tax_total)}</td></tr>
    <tr><td>Total</td><td class="r">{money(inv.total)}</td></tr></table>
    <p class="muted" style="margin-top:18px">{'Pagada el ' + inv.paid_at.strftime('%d/%m/%Y') + ' (' + (inv.payment_method or '') + ').' + (' Ref. ' + escape(inv.payment_reference) if inv.payment_reference else '') if inv.status == 'paid' and inv.paid_at else ''}
    {escape(inv.notes or '')}</p>
    {'<p style="color:#dc2626"><b>ANULADA</b></p>' if inv.status == 'cancelled' else ''}
    <p class="muted" style="margin-top:14px">Servicios sanitarios. Operación exenta de IVA según art. 20.Uno.3º LIVA cuando el IVA indicado es 0%. Huella: {(inv.record_hash or '')[:16]}</p>
    <div class="footer-note">Documento generado por Telemed — {inv.issue_date:%d/%m/%Y}</div>"""
    return render_pdf(inner)


@router.get("/invoices/{invoice_id}/pdf")
def invoice_pdf(invoice_id: int, user: User = Depends(require_perm("billing.view", "patients.write")), db: Session = Depends(get_db)):
    inv = ensure_same_clinic(db.query(PatientInvoice).filter(PatientInvoice.id == invoice_id).first(), user)
    return Response(patient_invoice_pdf(db, inv), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={inv.number}.pdf"})


def _email_invoice_to(db: Session, inv: PatientInvoice, to_email: str, quiet: bool = False) -> bool:
    """Send invoice PDF to a specific email address using PostmarkProvider (multi-tenant)."""
    from app.services.postmark import send_invoice_email as postmark_send

    if not to_email:
        if quiet:
            return False
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Email de destino vacío")
    clinic = db.query(Clinic).filter(Clinic.id == inv.clinic_id).first()
    try:
        pdf = patient_invoice_pdf(db, inv)
        total_str = f"{float(inv.total):.2f}"
        message_id = postmark_send(
            invoice_id=inv.id,
            invoice_number=inv.number,
            clinic_id=inv.clinic_id,
            patient_email=to_email,
            patient_name=inv.patient.full_name or "Paciente",
            total=total_str,
            currency=inv.currency or "EUR",
            pdf_bytes=pdf,
            clinic_token=clinic.postmark_server_token if clinic else None,
            from_email=clinic.from_email if clinic else None,
            from_name=clinic.from_name if clinic else None,
            reply_to_email=clinic.reply_to_email if clinic else clinic.email,
        )
        # Update tracking fields
        inv.email_status = "sent"
        inv.postmark_message_id = message_id
        from datetime import datetime
        inv.email_sent_at = datetime.utcnow()
        inv.email_error_detail = None
        db.commit()
        return True
    except Exception as exc:  # noqa: BLE001
        inv.email_status = "failed"
        inv.email_error_detail = str(exc)[:500]
        db.commit()
        if quiet:
            print(f"Invoice email failed for {inv.number} to {to_email}: {exc}")
            return False
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=f"No se pudo enviar el email: {exc}")


def _email_invoice(db: Session, inv: PatientInvoice, quiet: bool = False) -> bool:
    """Send invoice PDF to the patient's email (legacy, used by auto-email)."""
    to = inv.patient.email if inv.patient else None
    if not to:
        if quiet:
            return False
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El paciente no tiene email")
    return _email_invoice_to(db, inv, to, quiet)


class SendInvoiceIn(BaseModel):
    emails: list[str] = Field(min_length=1, max_length=10)


@router.post("/invoices/{invoice_id}/send")
def send_invoice(invoice_id: int, payload: SendInvoiceIn, user: User = Depends(require_perm("billing.manage", "patients.write")), db: Session = Depends(get_db)):
    """E-mail the invoice (PDF attached) to one or more email addresses."""
    inv = ensure_same_clinic(db.query(PatientInvoice).filter(PatientInvoice.id == invoice_id).first(), user)
    if inv.payer_type != "patient":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Solo se envían por email las facturas a pacientes")
    sent_to = []
    for email in payload.emails:
        if _email_invoice_to(db, inv, email, quiet=True):
            sent_to.append(email)
    return {"sent": True, "to": sent_to}


@router.post("/invoices/{invoice_id}/resend")
def resend_invoice(invoice_id: int, user: User = Depends(require_perm("billing.manage")), db: Session = Depends(get_db)):
    """Re-send an invoice email to the patient's registered email address."""
    inv = ensure_same_clinic(db.query(PatientInvoice).filter(PatientInvoice.id == invoice_id).first(), user)
    if inv.payer_type != "patient":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Solo se reenvían por email las facturas a pacientes")
    if not inv.patient or not inv.patient.email:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El paciente no tiene email registrado")
    success = _email_invoice_to(db, inv, inv.patient.email, quiet=True)
    return {"resent": success, "email_status": inv.email_status, "to": inv.patient.email}


# ─── Prepaid packages (bonos) ──────────────────────────────────────────────

class PackageIn(BaseModel):
    patient_id: int
    name: str = Field(min_length=2, max_length=150)
    sessions: int = Field(ge=2, le=100)
    price: float = Field(gt=0)
    service_id: int | None = None
    valid_months: int | None = Field(12, ge=1, le=60)
    tax_pct: float = Field(0, ge=0, le=100)


def _pkg_out(p: PatientPackage) -> dict:
    return {"id": p.id, "patient_id": p.patient_id, "name": p.name, "total_sessions": p.total_sessions, "used_sessions": p.used_sessions,
            "remaining": max(0, p.total_sessions - p.used_sessions), "price": float(p.price), "service_id": p.service_id,
            "valid_until": p.valid_until.isoformat() if p.valid_until else None, "status": p.status, "invoice_id": p.invoice_id}


@router.post("/packages", status_code=201)
def sell_package(p: PackageIn, user: User = Depends(require_perm("billing.manage", "patients.write")), db: Session = Depends(get_db)):
    """Sell a bundle of sessions: creates the package and its (single) invoice; sessions are consumed when consultations are invoiced."""
    clinic = _my_clinic(db, user)
    ensure_same_clinic(db.query(Patient).filter(Patient.id == p.patient_id).first(), user)
    if p.service_id:
        ensure_same_clinic(db.query(ClinicService).filter(ClinicService.id == p.service_id).first(), user)
    until = None
    if p.valid_months:
        y, m = divmod(date.today().month - 1 + p.valid_months, 12)
        until = date(date.today().year + y, m + 1, min(date.today().day, 28))
    inv = _build_invoice(db, clinic, user, patient_id=p.patient_id, payer_type="patient", insurer_id=None, consultation_id=None,
                         lines=[{"description": f"Bono: {p.name} ({p.sessions} sesiones)", "quantity": 1, "unit_price": p.price, "tax_pct": p.tax_pct}],
                         due_date=None, notes=None)
    pkg = PatientPackage(clinic_id=clinic.id, patient_id=p.patient_id, service_id=p.service_id, name=p.name, total_sessions=p.sessions,
                         price=_money(p.price), valid_until=until, invoice_id=inv.id)
    db.add(pkg)
    db.commit()
    db.refresh(pkg)
    db.refresh(inv)
    _maybe_email_invoices(db, clinic, [inv])
    return {**_pkg_out(pkg), "invoice": _invoice_out(inv)}


@router.get("/patients/{patient_id}/packages")
def patient_packages(patient_id: int, user: User = Depends(require_perm("patients.read")), db: Session = Depends(get_db)):
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    rows = db.query(PatientPackage).filter(PatientPackage.patient_id == patient_id).order_by(PatientPackage.id.desc()).all()
    return [_pkg_out(r) for r in rows]


@router.post("/packages/{package_id}/cancel")
def cancel_package(package_id: int, user: User = Depends(require_perm("billing.manage", "patients.write")), db: Session = Depends(get_db)):
    pkg = ensure_same_clinic(db.query(PatientPackage).filter(PatientPackage.id == package_id).first(), user)
    pkg.status = "cancelled"
    db.commit()
    return _pkg_out(pkg)


# ─── CSV Import (migrate from other systems) ───────────────────────────────

@router.post("/import/patients")
async def import_patients_csv(
    file: UploadFile = File(...),
    user: User = Depends(require_perm("settings.manage")),
    db: Session = Depends(get_db),
):
    """Import patients from a CSV file.

    Expected columns: nombre, email, telefono, dni, direccion
    """
    from app.services.import_csv import import_patients as do_import

    if not file.filename.endswith(".csv"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Solo se aceptan archivos CSV")
    content = await file.read()
    if len(content) > 5_000_000:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El archivo no puede superar 5 MB")
    clinic = _my_clinic(db, user)
    return do_import(db, clinic, content)


@router.post("/import/consultations")
async def import_consultations_csv(
    file: UploadFile = File(...),
    user: User = Depends(require_perm("settings.manage")),
    db: Session = Depends(get_db),
):
    """Import consultations from a CSV file.

    Expected columns: email_paciente, doctor, fecha, tipo, motivo, observaciones
    """
    from app.services.import_csv import import_consultations as do_import

    if not file.filename.endswith(".csv"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Solo se aceptan archivos CSV")
    content = await file.read()
    if len(content) > 5_000_000:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El archivo no puede superar 5 MB")
    clinic = _my_clinic(db, user)
    return do_import(db, clinic, content)


@router.get("/import/template/patients")
def download_patient_template(user: User = Depends(require_perm("settings.manage"))):
    """Download a CSV template for patient import."""
    from app.services.import_csv import get_patient_csv_template

    return Response(content=get_patient_csv_template(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=plantilla_pacientes.csv"})


@router.get("/import/template/consultations")
def download_consultation_template(user: User = Depends(require_perm("settings.manage"))):
    """Download a CSV template for consultation import."""
    from app.services.import_csv import get_consultation_csv_template

    return Response(content=get_consultation_csv_template(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=plantilla_consultas.csv"})
