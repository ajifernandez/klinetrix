"""Billing API endpoints for superadmin panel."""
from datetime import datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.features.identity.dependencies import get_current_user
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.membership import ClinicMembership
from app.services.plan_history import log_change
from app.models.consultation import Consultation
from app.models.plan import (
    ClinicLimitOverride,
    ClinicUsage,
    Invoice,
    Plan,
)
from app.models.user import User
from app.schemas.plan import (
    AddonUsageItem,
    BillingClinicDetail,
    BillingClinicSummary,
    ClinicFiscalDataIn,
    ClinicLimitOverrideCreate,
    ClinicLimitOverrideOut,
    InvoiceOut,
    InvoiceSummary,
    LimitCheckResult,
    MyPlanOut,
    PlanCreate,
    PlanOut,
    PlanUpdate,
    PublicPlanOut,
)
from app.services.billing import (
    calculate_monthly_bill,
    check_overdue_invoices,
    generate_invoice,
    mark_invoice_paid,
    send_usage_alert,
)
from app.services.limit_checker import (
    check_consultation_limit,
    check_doctor_limit,
    get_current_month_usage,
    get_effective_limit,
    get_warning_level,
)
from app.services.usage_tracker import (
    get_or_create_monthly_usage,
    update_active_doctors,
)

router = APIRouter()


def _require_superadmin(user: User = Depends(get_current_user)):
    """Require superadmin role."""
    if not user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superadmin access required",
        )
    return user


# ─── Plans ──────────────────────────────────────────────────────────────────

@router.get("/catalog/plans", response_model=list[PublicPlanOut])
def public_plan_catalog(db: Session = Depends(get_db)):
    """List active plan prices and limits for the public website."""
    plans = db.query(Plan).filter(Plan.is_active.is_(True)).order_by(Plan.monthly_price, Plan.id).all()
    return [{
        "name": plan.name,
        "description": plan.description,
        "monthly_price": float(plan.monthly_price),
        "currency": plan.currency or "EUR",
        "consultations_limit": plan.consultations_limit,
        "doctors_limit": plan.doctors_limit,
        "included_workstations": plan.included_workstations,
        "storage_limit_gb": plan.storage_limit_gb,
        "included_users": plan.included_users,
        "excess_user_price": float(plan.excess_user_price or 0),
        "excess_doctor_price": float(plan.excess_doctor_price or 0),
        "excess_workstation_price": float(plan.excess_workstation_price or 0),
        "is_free": bool(plan.is_free),
    } for plan in plans]


@router.get("/plans", response_model=list[PlanOut])
def list_plans(
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """List all plans (superadmin only)."""
    return db.query(Plan).filter(Plan.is_active == True).all()


@router.post("/plans", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def create_plan(
    plan_in: PlanCreate,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Create a new plan (superadmin only)."""
    plan = Plan(**plan_in.model_dump())
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


@router.patch("/plans/{plan_id}", response_model=PlanOut)
def update_plan(
    plan_id: int,
    plan_in: PlanUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Update a plan (superadmin only)."""
    plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    update_data = plan_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(plan, key, value)

    db.commit()
    db.refresh(plan)
    return plan


# ─── Clinics ────────────────────────────────────────────────────────────────

@router.get("/clinics", response_model=list[BillingClinicSummary])
def list_clinics(
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """List all clinics with usage and status (superadmin only)."""
    clinics = db.query(Clinic).all()
    result = []

    for clinic in clinics:
        plan = clinic.plan
        usage = get_current_month_usage(clinic.id, db)

        consultations_limit = 0  # consultations are unlimited
        doctors_limit = plan.doctors_limit if plan else 0
        rooms_limit = plan.rooms_limit if plan else 0

        consultations_used = usage.consultations_count if usage else 0
        doctors_used = usage.active_doctors if usage else 0
        rooms_used = 0  # Would need to track active video rooms

        warning = get_warning_level(consultations_used, consultations_limit)

        # Calculate monthly revenue from invoices
        current_month = datetime.utcnow().strftime("%Y-%m")
        invoice = (
            db.query(Invoice)
            .filter(
                Invoice.clinic_id == clinic.id,
                Invoice.month == current_month,
            )
            .first()
        )
        monthly_revenue = float(invoice.total_amount) if invoice else 0.0

        result.append(BillingClinicSummary(
            clinic_id=clinic.id,
            name=clinic.name,
            status=clinic.status,
            is_active=clinic.is_active,
            plan_name=plan.name if plan else None,
            consultations_used=consultations_used,
            consultations_limit=consultations_limit,
            doctors_used=doctors_used,
            doctors_limit=doctors_limit,
            rooms_used=rooms_used,
            rooms_limit=rooms_limit,
            warning_level=warning,
            monthly_revenue=monthly_revenue,
        ))

    return result


@router.get("/clinics/{clinic_id}", response_model=BillingClinicDetail)
def get_clinic_detail(
    clinic_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Get detailed clinic info (superadmin only)."""
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")

    plan = clinic.plan
    owner = (
        db.query(User)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(
            ClinicMembership.clinic_id == clinic.id,
            ClinicMembership.role == "owner",
            ClinicMembership.status == "active",
        )
        .order_by(ClinicMembership.created_at.asc(), ClinicMembership.id.asc())
        .first()
    )
    usage = get_current_month_usage(clinic.id, db)

    # Update active doctors count
    update_active_doctors(clinic.id, db)
    usage = get_current_month_usage(clinic.id, db)

    consultations_limit = 0  # consultations are unlimited
    doctors_limit = get_effective_limit(clinic, "doctors", db)
    rooms_limit = plan.rooms_limit if plan else 0

    consultations_used = usage.consultations_count if usage else 0
    doctors_used = usage.active_doctors if usage else 0
    video_minutes = usage.video_minutes if usage else 0
    storage_mb = usage.storage_mb if usage else 0

    warning = get_warning_level(consultations_used, consultations_limit)

    # Monthly revenue
    current_month = datetime.utcnow().strftime("%Y-%m")
    invoice = (
        db.query(Invoice)
        .filter(
            Invoice.clinic_id == clinic.id,
            Invoice.month == current_month,
        )
        .first()
    )
    monthly_revenue = float(invoice.total_amount) if invoice else 0.0

    # Invoices
    invoices = (
        db.query(Invoice)
        .filter(Invoice.clinic_id == clinic.id)
        .order_by(Invoice.month.desc())
        .all()
    )
    invoice_summaries = [
        InvoiceSummary(
            id=inv.id,
            month=inv.month,
            total_amount=float(inv.total_amount),
            status=inv.status.value if hasattr(inv.status, 'value') else inv.status,
            due_date=inv.due_date,
            paid_at=inv.paid_at,
        )
        for inv in invoices
    ]

    # Overrides
    overrides = (
        db.query(ClinicLimitOverride)
        .filter(ClinicLimitOverride.clinic_id == clinic.id)
        .all()
    )
    override_outs = [
        ClinicLimitOverrideOut(
            id=o.id,
            clinic_id=o.clinic_id,
            override_type=o.override_type,
            extra_limit=o.extra_limit,
            expires_at=o.expires_at,
            reason=o.reason,
            created_at=o.created_at,
            created_by_id=o.created_by_id,
        )
        for o in overrides
    ]

    # Configuration status
    from app.models.addon import ClinicAddon
    from app.models.saas import ClinicBilling
    active_addons = [
        ca.addon_code for ca in
        db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic.id, ClinicAddon.enabled.is_(True)).all()
    ]
    billing = db.query(ClinicBilling).filter(ClinicBilling.clinic_id == clinic.id).first()
    has_card = bool(billing and billing.card_last4)
    card_last4 = billing.card_last4 if billing else None
    email_configured = bool(clinic.email)
    email_invoices_enabled = bool(clinic.email_invoices)

    from app.services.saas_billing import billing_access_mode

    return BillingClinicDetail(
        clinic_id=clinic.id,
        name=clinic.name,
        domain=clinic.domain,
        owner_name=owner.full_name if owner else None,
        owner_email=owner.email if owner else None,
        created_at=clinic.created_at,
        updated_at=clinic.updated_at,
        status=clinic.status,
        is_active=clinic.is_active,
        plan_name=plan.name if plan else None,
        plan_id=plan.id if plan else None,
        billable_workstations=clinic.billable_workstations or 1,
        trial_ends_at=clinic.trial_ends_at,
        suspended_at=clinic.suspended_at,
        suspension_reason=clinic.suspension_reason,
        billing_access_mode=billing_access_mode(clinic),
        read_only_until=clinic.read_only_until,
        payment_failures=clinic.payment_failures,
        legal_name=clinic.legal_name,
        tax_id=clinic.tax_id,
        address=clinic.address,
        phone=clinic.phone,
        email=clinic.email,
        invoice_prefix=clinic.invoice_prefix or "F",
        has_card=has_card,
        card_last4=card_last4,
        email_configured=email_configured,
        email_invoices_enabled=email_invoices_enabled,
        active_addons=active_addons,
        consultations_used=consultations_used,
        consultations_limit=consultations_limit,
        doctors_used=doctors_used,
        doctors_limit=doctors_limit,
        rooms_used=0,
        rooms_limit=rooms_limit,
        video_minutes=video_minutes,
        storage_mb=storage_mb,
        warning_level=warning,
        monthly_revenue=monthly_revenue,
        invoices=invoice_summaries,
        overrides=override_outs,
    )


@router.post("/clinics/{clinic_id}/suspend")
def suspend_clinic(
    clinic_id: int,
    reason: Optional[str] = Query(None, max_length=500),
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Suspend a clinic (superadmin only)."""
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")

    if not clinic.is_active:
        raise HTTPException(status_code=409, detail="Restaura la clínica antes de cambiar su bloqueo")

    from app.services.saas_billing import MANUAL_SUSPENSION_PREFIX

    clinic.status = "suspended"
    clinic.suspended_at = datetime.utcnow()
    clinic.read_only_until = None
    clinic.suspension_reason = f"{MANUAL_SUSPENSION_PREFIX} {reason or 'bloqueo manual'}"
    db.commit()
    log_change(db, clinic_id, user, "clinic_suspended", clinic.suspension_reason)

    return {"detail": f"Clinic '{clinic.name}' suspended", "clinic_id": clinic_id}


@router.post("/clinics/{clinic_id}/reactivate")
def reactivate_clinic(
    clinic_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Reactivate a suspended clinic (superadmin only)."""
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")
    if not clinic.is_active:
        raise HTTPException(status_code=409, detail="Restaura la clínica antes de reactivarla")

    unpaid_count = db.query(Invoice).filter(
        Invoice.clinic_id == clinic_id,
        Invoice.status.in_(["sent", "overdue", "lost"]),
        or_(Invoice.kind != "credit_note", Invoice.kind.is_(None)),
    ).count()
    if unpaid_count:
        raise HTTPException(
            status_code=409,
            detail="No se puede reactivar: primero hay que saldar todas las facturas pendientes.",
        )

    clinic.status = "active"
    clinic.suspended_at = None
    clinic.suspension_reason = None
    clinic.payment_failures = 0
    clinic.read_only_until = None
    db.commit()
    log_change(db, clinic_id, user, "clinic_reactivated", "")

    return {"detail": f"Clinic '{clinic.name}' reactivated", "clinic_id": clinic_id}


@router.post("/clinics/{clinic_id}/archive")
def archive_clinic(
    clinic_id: int,
    reason: Optional[str] = Query(None, max_length=500),
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Logically remove a clinic while retaining its clinical and billing records."""
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")
    if clinic.is_active:
        clinic.is_active = False
        db.commit()
        log_change(db, clinic_id, user, "clinic_archived", reason or "Baja lógica desde el backoffice")
    return {"detail": f"Clinic '{clinic.name}' archived", "clinic_id": clinic_id, "is_active": False}


@router.post("/clinics/{clinic_id}/restore")
def restore_clinic(
    clinic_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Restore a logically removed clinic without changing its previous billing status."""
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")
    if not clinic.is_active:
        clinic.is_active = True
        db.commit()
        log_change(db, clinic_id, user, "clinic_restored", "Clínica restaurada desde el backoffice")
    return {"detail": f"Clinic '{clinic.name}' restored", "clinic_id": clinic_id, "is_active": True}


@router.post("/clinics/{clinic_id}/override", response_model=ClinicLimitOverrideOut)
def add_limit_override(
    clinic_id: int,
    override_in: ClinicLimitOverrideCreate,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Add a temporary limit override for a clinic (superadmin only)."""
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")

    override = ClinicLimitOverride(
        clinic_id=clinic_id,
        override_type=override_in.override_type,
        extra_limit=override_in.extra_limit,
        expires_at=override_in.expires_at,
        reason=override_in.reason,
        created_by_id=user.id,
    )
    db.add(override)
    db.commit()
    db.refresh(override)
    return override


@router.post("/clinics/{clinic_id}/fiscal-data")
def update_clinic_fiscal_data(
    clinic_id: int,
    fiscal: ClinicFiscalDataIn,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Update fiscal/tax data for a clinic (superadmin acting on behalf of clinic).

    Required fields for paid plan upgrade: legal_name, tax_id, address.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")

    update_data = fiscal.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(clinic, key, value)

    db.commit()
    log_change(db, clinic_id, user, "fiscal_data_updated", f"Fields: {list(update_data.keys())}")

    return {
        "detail": f"Fiscal data updated for '{clinic.name}'",
        "fiscal_complete": all([
            clinic.legal_name,
            clinic.tax_id,
            clinic.address,
        ]),
    }


def _is_free_plan(plan: Plan) -> bool:
    """Check if a plan is free (no fiscal data required)."""
    return plan.is_free or plan.monthly_price == 0


@router.post("/clinics/{clinic_id}/assign-plan")
def assign_plan_to_clinic(
    clinic_id: int,
    plan_id: int = Query(...),
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Assign a plan to a clinic (superadmin only).

    Validates fiscal data is complete before upgrading to a paid plan.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")

    plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    # Validate fiscal data for paid plans
    if not _is_free_plan(plan):
        missing = []
        if not clinic.legal_name:
            missing.append("razón social")
        if not clinic.tax_id:
            missing.append("NIF/CIF")
        if not clinic.address:
            missing.append("dirección fiscal")
        from app.services.saas_billing import get_billing, resolve_billing_contact

        billing = get_billing(db, clinic.id)
        billing_email, _ = resolve_billing_contact(db, clinic.id, billing)
        if not billing_email:
            missing.append("correo corporativo o email del owner")
        if missing:
            raise HTTPException(
                status_code=422,
                detail=f"No se puede asignar un plan de pago sin datos fiscales completos. Faltan: {', '.join(missing)}. Rellene los datos fiscales primero.",
            )

    old = clinic.plan.name if clinic.plan else "—"
    clinic.plan_id = plan_id
    db.commit()
    log_change(db, clinic_id, user, "plan_assigned", f"{old} → {plan.name}")

    return {"detail": f"Plan '{plan.name}' assigned to clinic '{clinic.name}'"}


# ─── Invoices ───────────────────────────────────────────────────────────────

@router.get("/invoices", response_model=list[InvoiceOut])
def list_invoices(
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """List all invoices (superadmin only)."""
    return db.query(Invoice).order_by(Invoice.month.desc()).all()


@router.get("/clinics/{clinic_id}/invoices", response_model=list[InvoiceOut])
def list_clinic_invoices(
    clinic_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """List invoices for a specific clinic (superadmin only)."""
    return (
        db.query(Invoice)
        .filter(Invoice.clinic_id == clinic_id)
        .order_by(Invoice.month.desc())
        .all()
    )


@router.post("/invoices/{invoice_id}/mark-paid")
def mark_invoice_as_paid(
    invoice_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Mark an invoice as paid (superadmin only)."""
    invoice = mark_invoice_paid(invoice_id, db)
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return {"detail": f"Invoice {invoice_id} marked as paid"}


@router.post("/invoices/generate/{month}")
def generate_monthly_invoices(
    month: str,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Generate invoices for all active clinics for a given month (superadmin only)."""
    from app.services.billing import send_invoices_for_month
    count = send_invoices_for_month(month, db)
    return {"detail": f"Generated {count} invoices for {month}"}


@router.post("/invoices/check-overdue")
def check_overdue(
    max_failures: int = Query(3),
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Mark overdue invoices without bypassing the automatic retry and grace policy."""
    suspended = check_overdue_invoices(db, max_failures)
    return {
        "detail": "Overdue invoices marked; automated retries and the 48-hour read-only grace control access.",
        "suspended_clinics": suspended,
    }


# ─── Limit Checks ───────────────────────────────────────────────────────────

@router.get("/clinics/{clinic_id}/limits/consultations", response_model=LimitCheckResult)
def check_clinic_consultation_limit(
    clinic_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Check consultation limit for a clinic (superadmin only)."""
    return check_consultation_limit(clinic_id, db)


@router.get("/clinics/{clinic_id}/limits/doctors", response_model=LimitCheckResult)
def check_clinic_doctor_limit(
    clinic_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(_require_superadmin),
):
    """Check doctor limit for a clinic (superadmin only)."""
    return check_doctor_limit(clinic_id, db)


# ─── My Plan (for clinic admin/doctor) ──────────────────────────────────────

@router.get("/my-plan", response_model=MyPlanOut)
def get_my_plan(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get the current user's clinic plan, usage, and add-on consumption (clinic admin/doctor)."""
    if not user.clinic_id:
        raise HTTPException(status_code=404, detail="No clinic assigned")

    clinic = db.query(Clinic).filter(Clinic.id == user.clinic_id).first()
    if not clinic or not clinic.plan:
        raise HTTPException(status_code=404, detail="No plan assigned to your clinic")

    plan = clinic.plan
    usage = get_current_month_usage(clinic.id, db)

    consultations_limit = 0  # consultations are unlimited
    doctors_limit = get_effective_limit(clinic, "doctors", db)

    consultations_used = usage.consultations_count if usage else 0
    doctors_used = usage.active_doctors if usage else 0

    warning = get_warning_level(consultations_used, consultations_limit)

    # Gather add-on usage for the current month
    month_str = datetime.utcnow().strftime("%Y-%m")
    addon_usage_list = _get_addon_usage(clinic.id, month_str, db)

    return MyPlanOut(
        plan_name=plan.name,
        monthly_price=float(plan.monthly_price),
        currency=plan.currency,
        consultations_limit=consultations_limit,
        doctors_limit=doctors_limit,
        rooms_limit=plan.rooms_limit,
        consultations_used=consultations_used,
        doctors_used=doctors_used,
        rooms_used=0,
        warning_level=warning,
        month=month_str,
        addon_usage=addon_usage_list,
    )


def _get_addon_usage(clinic_id: int, month: str, db: Session) -> list[AddonUsageItem]:
    """Return usage info for all activated add-ons of a clinic for a given month."""
    from app.core.addon_catalog import BLOCKED_ADDON_CODES
    from app.models.addon import Addon, AddonUsage, ClinicAddon
    from app.services.billing import addon_units_used

    rows = (
        db.query(ClinicAddon, Addon)
        .join(Addon, Addon.code == ClinicAddon.addon_code)
        .filter(
            ClinicAddon.clinic_id == clinic_id,
            ClinicAddon.enabled.is_(True),
            Addon.is_active.is_(True),
            Addon.code.notin_(BLOCKED_ADDON_CODES),
        )
        .all()
    )
    items = []
    for ca, addon in rows:
        used = addon_units_used(clinic_id, addon.code, month, db)
        included = addon.included_units or 0
        overage = max(0, used - included) if addon.pricing_model == "metered" else 0
        overage_charge = float((Decimal(str(addon.unit_price or 0)) * overage).quantize(Decimal("0.01"))) if addon.pricing_model == "metered" else 0.0
        items.append(
            AddonUsageItem(
                code=addon.code,
                name=addon.name,
                pricing_model=addon.pricing_model or "flat",
                used_units=used,
                included_units=included,
                unit_label=addon.unit_label or "unidades",
                unit_price=float(addon.unit_price or 0),
                overage_units=overage,
                overage_charge=overage_charge,
            )
        )
    return items
