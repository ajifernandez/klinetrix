"""Platform (superadmin) API: add-on catalog, per-clinic add-ons, clinic onboarding and
revenue overview (what each clinic owes US for plan + seats + add-ons)."""
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.api.auth import generate_temporary_password
from app.api.billing import _require_superadmin
from app.core.security import get_password_hash
from app.db.session import get_db
from app.models.addon import Addon, ClinicAddon, PlanChangeLog
from app.services.plan_history import log_change
from app.models.clinic import Clinic
from app.models.plan import Invoice, Plan
from app.models.saas import ClinicBilling, ClinicDiscount, ClinicPlanOverride, InvoicePaymentAttempt
from app.models.user import User
from app.services.billing import calculate_monthly_bill, clinic_seats

router = APIRouter()


# ─── Add-on catalog ────────────────────────────────────────────────────────

class AddonIn(BaseModel):
    code: str = Field(pattern=r"^[a-z0-9_]{2,60}$")
    name: str
    description: str | None = None
    monthly_price: float = Field(0, ge=0)
    pricing_model: str = Field("flat", pattern="^(flat|per_user|per_unit|metered)$")
    is_active: bool = True
    released: bool = True
    included_units: int = Field(0, ge=0)
    unit_price: float = Field(0, ge=0)
    unit_label: str | None = None


class AddonUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    monthly_price: float | None = Field(None, ge=0)
    pricing_model: str | None = Field(None, pattern="^(flat|per_user|per_unit|metered)$")
    is_active: bool | None = None
    released: bool | None = None
    included_units: int | None = Field(None, ge=0)
    unit_price: float | None = Field(None, ge=0)
    unit_label: str | None = None


def _addon_out(a: Addon, clinics_enabled: int | None = None) -> dict:
    return {
        "id": a.id, "code": a.code, "name": a.name, "description": a.description,
        "monthly_price": float(a.monthly_price), "pricing_model": a.pricing_model,
        "is_active": a.is_active, "released": a.released is not False, "clinics_enabled": clinics_enabled,
        "included_units": a.included_units or 0, "unit_price": float(a.unit_price or 0), "unit_label": a.unit_label,
    }


@router.get("/addons")
def list_addons(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    counts = dict(
        db.query(ClinicAddon.addon_code, func.count(ClinicAddon.id))
        .filter(ClinicAddon.enabled.is_(True)).group_by(ClinicAddon.addon_code).all()
    )
    return [_addon_out(a, counts.get(a.code, 0)) for a in db.query(Addon).order_by(Addon.name).all()]


@router.post("/addons", status_code=201)
def create_addon(payload: AddonIn, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    if db.query(Addon).filter(Addon.code == payload.code).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Addon code already exists")
    a = Addon(**payload.model_dump())
    db.add(a)
    db.commit()
    db.refresh(a)
    return _addon_out(a, 0)


@router.patch("/addons/{code}")
def update_addon(code: str, payload: AddonUpdate, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    a = db.query(Addon).filter(Addon.code == code).first()
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Addon not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(a, k, v)
    db.commit()
    db.refresh(a)
    return _addon_out(a)


# ─── Per-clinic add-ons ────────────────────────────────────────────────────

class ClinicAddonIn(BaseModel):
    enabled: bool = True
    custom_price: float | None = Field(None, ge=0)
    expires_at: datetime | None = None
    notes: str | None = None
    config: dict | None = None
    quantity: int = Field(1, ge=1, le=1000)


def _clinic_or_404(db: Session, clinic_id: int) -> Clinic:
    c = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not c:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Clinic not found")
    return c


@router.get("/clinics/{clinic_id}/addons")
def clinic_addons(clinic_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    _clinic_or_404(db, clinic_id)
    mine = {r.addon_code: r for r in db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic_id).all()}
    out = []
    for a in db.query(Addon).order_by(Addon.name).all():
        r = mine.get(a.code)
        out.append({
            **_addon_out(a),
            "enabled": bool(r and r.enabled),
            "custom_price": float(r.custom_price) if r and r.custom_price is not None else None,
            "quantity": (r.quantity or 1) if r else 1,
            "expires_at": r.expires_at.isoformat() if r and r.expires_at else None,
            "notes": r.notes if r else None,
            "config": json.loads(r.config) if r and r.config else {},
            "activated_at": r.activated_at.isoformat() if r and r.activated_at else None,
        })
    return out


@router.put("/clinics/{clinic_id}/addons/{code}")
def set_clinic_addon(
    clinic_id: int, code: str, payload: ClinicAddonIn,
    db: Session = Depends(get_db), _: User = Depends(_require_superadmin),
):
    admin = _
    _clinic_or_404(db, clinic_id)
    if not db.query(Addon).filter(Addon.code == code).first():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Addon not found")
    r = db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic_id, ClinicAddon.addon_code == code).first()
    if not r:
        r = ClinicAddon(clinic_id=clinic_id, addon_code=code)
        db.add(r)
    r.enabled = payload.enabled
    r.custom_price = payload.custom_price
    r.quantity = payload.quantity
    r.expires_at = payload.expires_at
    r.notes = payload.notes
    if payload.config is not None:
        r.config = json.dumps(payload.config)
    if payload.enabled and not r.activated_at:
        r.activated_at = datetime.utcnow()
    db.commit()
    log_change(db, clinic_id, admin, "addon_enabled" if payload.enabled else "addon_disabled",
               f"{code} · precio pactado: {payload.custom_price if payload.custom_price is not None else 'catálogo'} · unidades: {payload.quantity}")
    return {"detail": f"Add-on '{code}' {'enabled' if payload.enabled else 'disabled'} for clinic {clinic_id}"}


# ─── Clinic onboarding ─────────────────────────────────────────────────────

class ClinicCreate(BaseModel):
    name: str = Field(min_length=2)
    slug: str | None = Field(None, pattern=r"^[a-z0-9-]{2,40}$")
    plan_id: int | None = None
    trial_days: int = Field(0, ge=0, le=90)
    owner_email: EmailStr
    owner_name: str


class ClinicPatch(BaseModel):
    name: str | None = None
    slug: str | None = Field(None, pattern=r"^[a-z0-9-]{2,40}$")
    plan_id: int | None = None


@router.post("/clinics", status_code=201)
def create_clinic(payload: ClinicCreate, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    admin = _
    """Create clinic + its owner account (temporary password returned once)."""
    if db.query(User).filter(User.email == payload.owner_email).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Owner email already registered")
    slug = payload.slug or re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-")[:40]
    if db.query(Clinic).filter(Clinic.slug == slug).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Slug already in use")
    if payload.plan_id and not db.query(Plan).filter(Plan.id == payload.plan_id).first():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Plan not found")

    clinic = Clinic(
        name=payload.name, slug=slug, plan_id=payload.plan_id,
        status="trial" if payload.trial_days else "active",
        trial_ends_at=datetime.utcnow() + timedelta(days=payload.trial_days) if payload.trial_days else None,
    )
    db.add(clinic)
    db.flush()
    temp = generate_temporary_password()
    hashed = get_password_hash(temp)
    owner = User(
        email=payload.owner_email, full_name=payload.owner_name, role="owner", clinic_id=clinic.id,
        hashed_password=hashed, temporary_password=hashed,
        temporary_password_expires=datetime.utcnow() + timedelta(days=7), is_first_login=True,
    )
    db.add(owner)
    db.commit()
    log_change(db, clinic.id, admin, "clinic_created", f"plan_id={payload.plan_id} · prueba {payload.trial_days} días")
    return {"clinic_id": clinic.id, "slug": slug, "owner_id": owner.id, "owner_email": owner.email,
            "temporary_password": temp}


@router.patch("/clinics/{clinic_id}")
def patch_clinic(clinic_id: int, payload: ClinicPatch, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    c = _clinic_or_404(db, clinic_id)
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"] and db.query(Clinic).filter(
        Clinic.slug == data["slug"], Clinic.id != clinic_id
    ).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Slug already in use")
    for k, v in data.items():
        setattr(c, k, v)
    db.commit()
    return {"detail": "updated"}


# ─── Revenue overview ──────────────────────────────────────────────────────

@router.get("/overview")
def overview(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """What every clinic owes us this month (plan + seats + add-ons) and invoiced history."""
    month = datetime.utcnow().strftime("%Y-%m")
    rows, addon_rev = [], {}
    for c in db.query(Clinic).order_by(Clinic.name).all():
        bill = calculate_monthly_bill(c.id, month, db)
        billable = c.status != "suspended" and c.plan is not None
        rows.append({
            "clinic_id": c.id, "name": c.name, "status": c.status,
            "plan": c.plan.name if c.plan else None, "seats": bill["seats"], "doctors": bill["doctors"], "admins": bill["admins"],
            "plan_price": bill["plan_base_price"],
            "excess": bill["excess_charges"], "addons": bill["addons_charges"],
            "total": bill["total_amount"] if billable else 0.0,
            "addon_list": [l["concept"].removeprefix("Add-on: ") for l in bill["lines"] if l["concept"].startswith("Add-on:")],
        })
        if billable:
            for l in bill["lines"]:
                if l["concept"].startswith("Add-on:"):
                    k = l["concept"].removeprefix("Add-on: ")
                    addon_rev[k] = addon_rev.get(k, 0) + l["amount"]

    history = []
    for m, tot, paid in (
        db.query(
            Invoice.month, func.sum(Invoice.total_amount),
            func.sum(case((Invoice.status == "paid", Invoice.total_amount), else_=0)),
        ).group_by(Invoice.month).order_by(Invoice.month.desc()).limit(12).all()
    ):
        history.append({"month": m, "invoiced": float(tot or 0), "paid": float(paid or 0)})
    history.reverse()

    unpaid = (
        db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
        .filter(Invoice.status.in_(["sent", "overdue"])).scalar()
    )
    return {
        "month": month,
        "mrr": round(sum(r["total"] for r in rows), 2),
        "clinics": len(rows),
        "active_clinics": sum(1 for r in rows if r["status"] != "suspended"),
        "seats": sum(r["seats"] for r in rows),
        "addons_mrr": round(sum(r["addons"] for r in rows if r["total"]), 2),
        "unpaid": float(unpaid or 0),
        "rows": rows,
        "addon_revenue": [{"addon": k, "amount": round(v, 2)} for k, v in sorted(addon_rev.items())],
        "history": history,
    }


# ─── Our invoices to the clinics (Plytix-style) ────────────────────────────

class IssuerIn(BaseModel):
    company_name: str | None = None
    vat_name: str | None = None
    address: str | None = None
    city: str | None = None
    zip_code: str | None = None
    country: str | None = None
    email: str | None = None
    phone: str | None = None
    bank_details: str | None = None
    series_prefix: str | None = Field(None, pattern=r"^[A-Z0-9]{1,6}$")
    vat_rate: float | None = Field(None, ge=0, le=100)
    grace_days: int | None = Field(None, ge=0, le=90)


def _issuer_out(i) -> dict:
    return {k: (float(v) if k == "vat_rate" else v) for k, v in {
        "company_name": i.company_name, "vat_name": i.vat_name, "address": i.address, "city": i.city,
        "zip_code": i.zip_code, "country": i.country, "email": i.email, "phone": i.phone,
        "bank_details": i.bank_details, "series_prefix": i.series_prefix, "vat_rate": i.vat_rate, "grace_days": i.grace_days,
    }.items()}


@router.get("/issuer")
def get_issuer_ep(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import get_issuer

    return _issuer_out(get_issuer(db))


@router.put("/issuer")
def set_issuer(payload: IssuerIn, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import get_issuer

    i = get_issuer(db)
    for k, v in payload.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(i, k, v)
    db.commit()
    return _issuer_out(i)


@router.post("/billing/run")
def run_billing_ep(month: str, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """Generate + register + charge cards + flag overdue (same job the daily scheduler runs)."""
    from app.services.saas_billing import run_billing

    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="month must be YYYY-MM")
    return run_billing(db, month)


def _inv(db: Session, invoice_id: int) -> Invoice:
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    return inv


@router.post("/invoices/{invoice_id}/register")
def register_ep(invoice_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import register_invoice

    inv = register_invoice(db, _inv(db, invoice_id))
    return {"name": inv.name, "total": float(inv.total_amount), "status": inv.status}


@router.post("/invoices/{invoice_id}/charge")
def charge_ep(invoice_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import charge_invoice

    inv = _inv(db, invoice_id)
    if inv.status == "paid" or inv.kind == "credit_note":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Nothing to charge")
    att = charge_invoice(db, inv, manual=True)
    return {"success": att.success, "message": att.gateway_status, "status": inv.status}


class CreditIn(BaseModel):
    amount: float | None = Field(None, gt=0)
    reason: str = ""


@router.post("/invoices/{invoice_id}/credit-note")
def credit_ep(invoice_id: int, payload: CreditIn, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import credit_note

    try:
        n = credit_note(db, _inv(db, invoice_id), payload.amount, payload.reason)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(e))
    return {"name": n.name, "total": float(n.total_amount)}


@router.get("/invoices/{invoice_id}/pdf")
def pdf_ep(invoice_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_pdf import saas_invoice_pdf

    inv = _inv(db, invoice_id)
    if not inv.number:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invoice not registered yet")
    return Response(saas_invoice_pdf(inv), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={inv.name}.pdf"})


@router.get("/invoices/{invoice_id}/attempts")
def attempts_ep(invoice_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    rows = db.query(InvoicePaymentAttempt).filter(InvoicePaymentAttempt.invoice_id == invoice_id).order_by(InvoicePaymentAttempt.id.desc()).all()
    return [{"id": r.id, "manual": r.manual, "success": r.success, "amount": float(r.amount or 0),
             "status": r.gateway_status, "card_last4": r.card_last4, "at": r.created_at.isoformat()} for r in rows]


@router.get("/clinics/{clinic_id}/history")
def clinic_history(clinic_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    rows = db.query(PlanChangeLog).filter(PlanChangeLog.clinic_id == clinic_id).order_by(PlanChangeLog.id.desc()).limit(200).all()
    return [{"id": r.id, "action": r.action, "detail": r.detail, "by": r.user_email, "at": r.created_at.isoformat()} for r in rows]


@router.get("/clinics/{clinic_id}/preview")
def preview_bill(clinic_id: int, month: str | None = None, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """What the invoice would be right now (no document is created)."""
    from app.services.saas_billing import get_billing, get_issuer

    clinic = _clinic_or_404(db, clinic_id)
    month = month or datetime.utcnow().strftime("%Y-%m")
    bill = calculate_monthly_bill(clinic_id, month, db)
    rate = Decimal(0) if get_billing(db, clinic_id).vat_excluded else Decimal(str(get_issuer(db).vat_rate))
    net = Decimal(str(bill["total_amount"]))
    vat = (net * rate / 100).quantize(Decimal("0.01"))
    return {"clinic": clinic.name, "month": month, "lines": bill["lines"], "net": float(net), "vat_rate": float(rate),
            "vat": float(vat), "total": float(net + vat), "doctors": bill["doctors"], "admins": bill["admins"]}


# ─── Special deals per clinic (custom plan terms, discounts, goodwill credits) ─────────────

class OverrideIn(BaseModel):
    monthly_price: float | None = Field(None, ge=0)
    doctors_limit: int | None = Field(None, ge=0)
    included_users: int | None = Field(None, ge=0)
    excess_doctor_price: float | None = Field(None, ge=0)
    excess_user_price: float | None = Field(None, ge=0)
    notes: str | None = None


def _override_out(o) -> dict:
    f = lambda v: None if v is None else float(v)  # noqa: E731
    return {"monthly_price": f(o.monthly_price), "doctors_limit": o.doctors_limit, "included_users": o.included_users,
            "excess_doctor_price": f(o.excess_doctor_price), "excess_user_price": f(o.excess_user_price), "notes": o.notes} if o else None


@router.get("/clinics/{clinic_id}/deal")
def get_deal(clinic_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    _clinic_or_404(db, clinic_id)
    o = db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic_id).first()
    ds = db.query(ClinicDiscount).filter(ClinicDiscount.clinic_id == clinic_id).order_by(ClinicDiscount.id.desc()).all()
    return {
        "override": _override_out(o),
        "discounts": [{"id": d.id, "line_type": d.line_type or "discount", "kind": d.kind, "value": float(d.value), "applies_to": d.applies_to, "reason": d.reason,
                       "remaining_uses": d.remaining_uses, "valid_from": d.valid_from.isoformat() if d.valid_from else None,
                       "valid_to": d.valid_to.isoformat() if d.valid_to else None, "is_active": d.is_active,
                       "by": d.created_by_email, "created_at": d.created_at.isoformat()} for d in ds],
    }


@router.put("/clinics/{clinic_id}/override")
def set_override(clinic_id: int, payload: OverrideIn, db: Session = Depends(get_db), admin: User = Depends(_require_superadmin)):
    """Custom plan terms for this clinic only. Send all nulls to go back to the standard plan."""
    _clinic_or_404(db, clinic_id)
    o = db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic_id).first()
    data = payload.model_dump()
    custom = {k: v for k, v in data.items() if k != "notes" and v is not None}
    if not custom:
        if o:
            db.delete(o)
            db.commit()
        log_change(db, clinic_id, admin, "deal_removed", "Condiciones estándar del plan")
        return {"override": None}
    if not o:
        o = ClinicPlanOverride(clinic_id=clinic_id)
        db.add(o)
    for k, v in data.items():
        setattr(o, k, v)
    db.commit()
    log_change(db, clinic_id, admin, "deal_set", ", ".join(f"{k}={v}" for k, v in custom.items()) + (f" · {payload.notes}" if payload.notes else ""))
    return {"override": _override_out(o)}


class DiscountIn(BaseModel):
    line_type: str = Field("discount", pattern="^(discount|charge)$")
    kind: str = Field("percent", pattern="^(percent|fixed)$")
    value: float = Field(gt=0)
    applies_to: str = Field("all", pattern="^(all|plan|addons)$")
    reason: str = Field(min_length=3, max_length=200)
    invoices: int | None = Field(1, ge=1, le=120, description="How many invoices it applies to; null = until valid_to / removed")
    valid_to: datetime | None = None


@router.post("/clinics/{clinic_id}/discounts", status_code=201)
def add_discount(clinic_id: int, p: DiscountIn, db: Session = Depends(get_db), admin: User = Depends(_require_superadmin)):
    """E.g. 100% for 1 invoice after a serious incident, 20% for 12 months as a launch offer, 50 EUR off once."""
    _clinic_or_404(db, clinic_id)
    if p.kind == "percent" and p.value > 100:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El porcentaje no puede superar 100")
    if p.line_type == "charge" and p.kind != "fixed":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Un cargo extra es siempre un importe fijo")
    d = ClinicDiscount(clinic_id=clinic_id, line_type=p.line_type, kind=p.kind, value=p.value, applies_to=p.applies_to, reason=p.reason,
                       remaining_uses=p.invoices, valid_to=p.valid_to, created_by_email=admin.email)
    db.add(d)
    db.commit()
    log_change(db, clinic_id, admin, "charge_added" if p.line_type == "charge" else "discount_added",
               f"{p.value}{'%' if p.kind == 'percent' else ' €'} sobre {p.applies_to} · {p.invoices or 'sin límite de'} factura(s) · {p.reason}")
    return {"id": d.id}


@router.delete("/clinics/{clinic_id}/discounts/{discount_id}")
def remove_discount(clinic_id: int, discount_id: int, db: Session = Depends(get_db), admin: User = Depends(_require_superadmin)):
    d = db.query(ClinicDiscount).filter(ClinicDiscount.id == discount_id, ClinicDiscount.clinic_id == clinic_id).first()
    if not d:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Discount not found")
    d.is_active = False
    db.commit()
    log_change(db, clinic_id, admin, "discount_removed", d.reason)
    return {"detail": "deactivated"}


@router.post("/clinics/{clinic_id}/seed-demo")
def seed_demo_data(clinic_id: int, db: Session = Depends(get_db), admin: User = Depends(_require_superadmin)):
    """Load the full multi-specialty demo into a clinic (sales demos). Idempotent; logins <key>.demo<id>@telemed.es / Demo123!."""
    from app.services.demo_seed import seed_full_demo

    clinic = _clinic_or_404(db, clinic_id)
    res = seed_full_demo(db, clinic)
    if not res.get("skipped"):
        log_change(db, clinic_id, admin, "demo_loaded", f"{res.get('doctors')} médicos, {res.get('consultations')} citas")
    return res


# ─── SaaS Analytics Dashboard (P2-18) ──────────────────────────────────────

@router.get("/analytics")
def saas_analytics(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """Aggregated SaaS business metrics for the superadmin dashboard.

    Returns:
    - plan_distribution: clinics count per plan
    - status_distribution: clinics count per status (active, trial, suspended)
    - trial_conversion: how many trials converted to active vs expired/suspended
    - signup_cohort: clinics created per month (last 12 months)
    - top_clinics: top 10 clinics by monthly revenue
    - top_addons: most used add-ons with revenue
    - churn_metrics: lost invoices count and amount for last 3 months
    - mrr_trend: month-over-month MRR change
    """
    now = datetime.utcnow()
    current_month = now.strftime("%Y-%m")

    # --- Plan distribution ---
    plan_dist = []
    for plan in db.query(Plan).filter(Plan.is_active.is_(True)).order_by(Plan.monthly_price.desc()).all():
        count = (
            db.query(Clinic)
            .filter(Clinic.plan_id == plan.id, Clinic.is_active.is_(True))
            .count()
        )
        if count > 0:
            plan_dist.append({
                "plan_id": plan.id,
                "plan_name": plan.name,
                "monthly_price": float(plan.monthly_price),
                "clinics": count,
            })

    # --- Status distribution ---
    status_dist = []
    for status_val in ["active", "trial", "suspended"]:
        count = db.query(Clinic).filter(Clinic.status == status_val, Clinic.is_active.is_(True)).count()
        if count > 0:
            status_dist.append({"status": status_val, "clinics": count})

    # --- Trial conversion ---
    # Clinics that were in trial and are now active (converted)
    converted_trials = db.query(Clinic).filter(
        Clinic.status == "active",
        Clinic.trial_ends_at.isnot(None),
        Clinic.trial_ends_at < now,
    ).count()
    # Clinics still in trial
    active_trials = db.query(Clinic).filter(Clinic.status == "trial").count()
    # Clinics whose trial expired and got suspended
    expired_trials = db.query(Clinic).filter(
        Clinic.status == "suspended",
        Clinic.suspension_reason.like("%trial%"),
    ).count()
    total_trials = converted_trials + expired_trials
    trial_conversion_rate = round(converted_trials / total_trials * 100, 1) if total_trials > 0 else 0.0

    trial_conversion = {
        "converted": converted_trials,
        "active_trials": active_trials,
        "expired": expired_trials,
        "total_completed": total_trials,
        "conversion_rate": trial_conversion_rate,
    }

    # --- Signup cohort (last 12 months) ---
    signup_cohort = []
    for i in range(11, -1, -1):
        target_date = now - timedelta(days=30 * i)
        month_str = target_date.strftime("%Y-%m")
        month_start = target_date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if i < 11:
            next_month = (month_start + timedelta(days=32)).replace(day=1)
        else:
            next_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) + timedelta(days=32)
        next_month = next_month.replace(day=1)

        count = (
            db.query(Clinic)
            .filter(
                Clinic.is_active.is_(True),
                Clinic.created_at >= month_start,
                Clinic.created_at < next_month,
            )
            .count()
        )
        signup_cohort.append({"month": month_str, "clinics": count})
    signup_cohort.reverse()

    # --- Top clinics by revenue ---
    top_clinics = []
    for c in db.query(Clinic).filter(Clinic.is_active.is_(True)).order_by(Clinic.name).all():
        if c.status == "suspended" or c.plan is None:
            continue
        bill = calculate_monthly_bill(c.id, current_month, db)
        total = bill["total_amount"]
        if total > 0:
            top_clinics.append({
                "clinic_id": c.id,
                "name": c.name,
                "plan": c.plan.name,
                "status": c.status,
                "monthly_revenue": round(total, 2),
            })
    top_clinics.sort(key=lambda x: x["monthly_revenue"], reverse=True)
    top_clinics = top_clinics[:10]

    # --- Top add-ons ---
    addon_stats = {}
    for ca in db.query(ClinicAddon).filter(ClinicAddon.enabled.is_(True)).all():
        addon = db.query(Addon).filter(Addon.code == ca.addon_code).first()
        if not addon:
            continue
        code = ca.addon_code
        if code not in addon_stats:
            price = float(ca.custom_price or addon.monthly_price or 0)
            addon_stats[code] = {
                "code": code,
                "name": addon.name,
                "clinics": 0,
                "revenue": 0.0,
            }
        addon_stats[code]["clinics"] += 1
        addon_stats[code]["revenue"] += price
    top_addons = sorted(addon_stats.values(), key=lambda x: x["revenue"], reverse=True)
    for a in top_addons:
        a["revenue"] = round(a["revenue"], 2)

    # --- Churn metrics (last 3 months) ---
    churn_metrics = []
    for i in range(2, -1, -1):
        target = now.replace(day=1) - timedelta(days=30 * i)
        month_str = target.strftime("%Y-%m")
        lost_invoices = (
            db.query(Invoice)
            .filter(Invoice.month == month_str, Invoice.status == "lost")
            .all()
        )
        lost_amount = sum(float(inv.total_amount or 0) for inv in lost_invoices)
        churn_metrics.append({
            "month": month_str,
            "lost_count": len(lost_invoices),
            "lost_amount": round(lost_amount, 2),
        })
    churn_metrics.reverse()

    # --- MRR trend (last 6 months) ---
    mrr_trend = []
    for i in range(5, -1, -1):
        target = now.replace(day=1) - timedelta(days=30 * i)
        month_str = target.strftime("%Y-%m")
        # Sum of active (non-suspended) clinics' bills for that month
        total_mrr = 0.0
        for c in db.query(Clinic).filter(Clinic.is_active.is_(True)).all():
            if c.status == "suspended" or c.plan is None:
                continue
            # Only count if the clinic existed in that month
            if c.created_at > target.replace(day=28):
                continue
            bill = calculate_monthly_bill(c.id, month_str, db)
            total_mrr += bill["total_amount"]
        mrr_trend.append({"month": month_str, "mrr": round(total_mrr, 2)})
    mrr_trend.reverse()

    # --- Overall summary ---
    total_clinics = db.query(Clinic).filter(Clinic.is_active.is_(True)).count()
    total_users = db.query(User).filter(User.clinic_id.in_(
        db.query(Clinic.id).filter(Clinic.is_active.is_(True))
    )).count()
    # Total patients across all active clinics
    patient_subq = (
        db.query(Patient.clinic_id, func.count(Patient.id).label("cnt"))
        .filter(Patient.clinic_id.in_(db.query(Clinic.id).filter(Clinic.is_active.is_(True))))
        .group_by(Patient.clinic_id)
        .subquery()
    )
    total_patients = db.query(func.coalesce(func.sum(patient_subq.c.cnt), 0)).scalar()

    # Current MRR from overview-style calculation
    current_mrr = 0.0
    for c in db.query(Clinic).filter(Clinic.is_active.is_(True)).all():
        if c.status == "suspended" or c.plan is None:
            continue
        bill = calculate_monthly_bill(c.id, current_month, db)
        current_mrr += bill["total_amount"]

    return {
        "summary": {
            "total_clinics": total_clinics,
            "total_users": total_users,
            "total_patients": total_patients,
            "current_mrr": round(current_mrr, 2),
        },
        "plan_distribution": plan_dist,
        "status_distribution": status_dist,
        "trial_conversion": trial_conversion,
        "signup_cohort": signup_cohort,
        "top_clinics": top_clinics,
        "top_addons": top_addons,
        "churn_metrics": churn_metrics,
        "mrr_trend": mrr_trend,
    }


# ─── Nuclear reset (superadmin only) ────────────────────────────────────────

@router.post("/reset-all", status_code=200)
def reset_all_db(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """
    Delete ALL data: clinics, users, patients, consultations, records, etc.
    Preserves: plans, add-ons catalog (system configuration).
    This is irreversible — use only for testing/demo purposes.
    """
    from app.models.clinic_ops import (
        ClinicService, InsuranceProvider, PatientInvoice,
        PatientInvoiceItem, PatientPackage, PatientPackageSession,
    )
    from app.models.consent import PatientConsent
    from app.models.consultation import Consultation, Payment
    from app.models.documents import Document, DocumentAccess
    from app.models.extras import (
        DataProcessingRegister, StatusIncident, SupportTicket,
    )
    from app.models.history import ClinicalRecord
    from app.models.impersonation import ImpersonationToken
    from app.models.insurance import Insurance
    from app.models.prescription import Prescription, PrescriptionItem
    from app.models.saas import (
        ClinicBilling, ClinicDiscount, ClinicPlanOverride, InvoicePaymentAttempt,
    )
    from app.models.support import SupportReply
    from app.models.template import ClinicalTemplate

    # Delete in reverse dependency order

    # 1. Deep patient data (depends on patients)
    if patient_ids := [p.id for p in db.query(User.id).filter(User.is_patient.is_(True)).all()]:
        db.query(PrescriptionItem).filter(PrescriptionItem.prescription_id.in_(
            db.query(Prescription.id).filter(Prescription.patient_id.in_(patient_ids)).all()
        )).delete(synchronize_session=False)

    db.query(Prescription).filter(Prescription.patient_id.in_(
        db.query(User.id).filter(User.is_patient.is_(True))
    )).delete(synchronize_session=False)
    db.query(ClinicalRecord).filter(ClinicalRecord.patient_id.in_(
        db.query(User.id).filter(User.is_patient.is_(True))
    )).delete(synchronize_session=False)
    db.query(PatientConsent).filter(PatientConsent.patient_id.in_(
        db.query(User.id).filter(User.is_patient.is_(True))
    )).delete(synchronize_session=False)
    db.query(Insurance).filter(Insurance.patient_id.in_(
        db.query(User.id).filter(User.is_patient.is_(True))
    )).delete(synchronize_session=False)
    db.query(Document).filter(Document.patient_id.in_(
        db.query(User.id).filter(User.is_patient.is_(True))
    )).delete(synchronize_session=False)
    db.query(DocumentAccess).filter(DocumentAccess.patient_id.in_(
        db.query(User.id).filter(User.is_patient.is_(True))
    )).delete(synchronize_session=False)

    # 2. Consultations and payments (depend on clinics)
    db.query(Payment).filter(Payment.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(Consultation).filter(Consultation.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)

    # 3. Clinic-related data
    db.query(ClinicAddon).filter(ClinicAddon.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(AddonUsage).filter(AddonUsage.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(PlanChangeLog).filter(PlanChangeLog.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(AuditLog).filter(AuditLog.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(ClinicService).filter(ClinicService.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(InsuranceProvider).filter(InsuranceProvider.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(PatientInvoice).filter(PatientInvoice.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(PatientInvoiceItem).filter(PatientInvoiceItem.invoice_id.in_(
        db.query(PatientInvoice.id)
    )).delete(synchronize_session=False)
    db.query(PatientPackage).filter(PatientPackage.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(PatientPackageSession).filter(PatientPackageSession.package_id.in_(
        db.query(PatientPackage.id)
    )).delete(synchronize_session=False)
    db.query(ClinicalTemplate).filter(ClinicalTemplate.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(ClinicBilling).filter(ClinicBilling.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(ClinicDiscount).filter(ClinicDiscount.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(InvoicePaymentAttempt).filter(InvoicePaymentAttempt.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(SupportTicket).filter(SupportTicket.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)
    db.query(SupportReply).filter(SupportReply.ticket_id.in_(
        db.query(SupportTicket.id)
    )).delete(synchronize_session=False)
    db.query(ImpersonationToken).filter(ImpersonationToken.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)

    # 4. Invoices (SaaS)
    db.query(Invoice).filter(Invoice.clinic_id.in_(
        db.query(Clinic.id)
    )).delete(synchronize_session=False)

    # 5. Users (non-superuser, linked to clinics)
    db.query(User).filter(
        User.clinic_id.in_(db.query(Clinic.id)),
        User.is_superuser.isnot(True)
    ).delete(synchronize_session=False)

    # 6. Also delete orphan users (no clinic, non-superuser) — like the old Beatriz
    db.query(User).filter(
        User.clinic_id.is_(None),
        User.is_superuser.isnot(True)
    ).delete(synchronize_session=False)

    # 7. Finally, clinics themselves
    db.query(Clinic).delete(synchronize_session=False)

    # 8. Global data (superadmin-owned)
    db.query(StatusIncident).delete(synchronize_session=False)
    db.query(DataProcessingRegister).delete(synchronize_session=False)

    db.commit()

    return {
        "status": "ok",
        "message": "All data has been reset. Plans and add-on catalog preserved.",
    }
