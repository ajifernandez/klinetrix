"""Billing service for calculating invoices, managing suspension, and sending alerts."""
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from app.models.clinic import Clinic
from app.models.plan import ClinicUsage, Invoice, Plan
from app.schemas.plan import UsageAlert
from app.services.email import get_email_service
from app.services.limit_checker import get_current_month_usage, get_effective_limit, get_warning_level
from app.services.usage_tracker import update_active_doctors


def clinic_licenses(clinic_id: int, db: Session) -> dict:
    """Billable licences. Pricing follows who touches clinical data:

    * doctors  = active clinical users (specialists, medical admins, anyone flagged as medical professional)
                 -> priced per licence beyond the plan's included doctors
    * admins   = active non-clinical staff (reception, administration, extra owners)
                 -> the plan includes N free (default 2), extra ones are charged
    * the FIRST owner is always free and counted in neither bucket.
    """
    from app.models.membership import ClinicMembership
    from app.models.user import User

    users = (
        db.query(ClinicMembership)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.status == "active",
            User.is_active.is_(True),
            User.is_superuser.isnot(True),
        )
        .order_by(ClinicMembership.id)
        .all()
    )
    doctors = admins = 0
    owner_free = False
    for membership in users:
        if membership.role == "owner" and not owner_free:
            owner_free = True
            continue
        if membership.role in ("specialist", "medical_admin") or membership.is_medical_professional:
            doctors += 1
        else:
            admins += 1
    return {"doctors": doctors, "admins": admins, "total": doctors + admins + (1 if owner_free else 0)}


def clinic_seats(clinic_id: int, db: Session) -> int:
    """Total active users (informational)."""
    return clinic_licenses(clinic_id, db)["total"]


def free_plan_cap_error(db: Session, clinic_id: int | None, role: str | None, is_doctor: bool, extra: int = 1) -> str | None:
    """Free plans have HARD caps. Returns the message to show when adding `extra` more users of this kind would exceed them."""
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first() if clinic_id else None
    if not clinic or not clinic.plan or not clinic.plan.is_free:
        return None
    lic = clinic_licenses(clinic_id, db)
    clinical = is_doctor or role in ("specialist", "medical_admin")
    if clinical and lic["doctors"] + extra > (clinic.plan.doctors_limit or 0):
        return f"El plan gratuito incluye {clinic.plan.doctors_limit} facultativos. Mejora tu plan para añadir más."
    if not clinical and lic["admins"] + extra > (clinic.plan.included_users if clinic.plan.included_users is not None else 2):
        return f"El plan gratuito incluye {clinic.plan.included_users} usuarios administrativos. Mejora tu plan para añadir más."
    return None


def addon_units_used(clinic_id: int, code: str, month: str, db: Session) -> int:
    from app.models.addon import AddonUsage

    row = db.query(AddonUsage).filter(
        AddonUsage.clinic_id == clinic_id, AddonUsage.addon_code == code, AddonUsage.month == month).first()
    return row.units if row else 0


def record_addon_usage(
    db: Session, clinic_id: int | None, code: str, units: int = 1, *, commit: bool = True
) -> None:
    """Meter consumption of a usage-priced, non-retired add-on."""
    from app.core.addon_catalog import BLOCKED_ADDON_CODES
    from app.models.addon import AddonUsage

    if not clinic_id or units <= 0 or code in BLOCKED_ADDON_CODES:
        return
    month = datetime.utcnow().strftime("%Y-%m")
    row = db.query(AddonUsage).filter(
        AddonUsage.clinic_id == clinic_id, AddonUsage.addon_code == code, AddonUsage.month == month).first()
    if not row:
        row = AddonUsage(clinic_id=clinic_id, addon_code=code, month=month, units=0)
        db.add(row)
    row.units = (row.units or 0) + units
    if commit:
        db.commit()


def addon_charges(clinic_id: int, admins: int, db: Session, month: str | None = None) -> tuple[Decimal, list[dict]]:
    """Monthly add-on cost for a clinic. Pricing models:

    flat      price per clinic/month
    per_user  price x active administrative users
    per_unit  price x licensed quantity
    metered   flat monthly price (includes N units) + units beyond the bundle x unit_price
    A negotiated custom_price replaces the catalog monthly price.
    """
    from app.core.addon_catalog import BLOCKED_ADDON_CODES
    from app.models.addon import Addon, ClinicAddon
    from app.models.clinic import Clinic

    now = datetime.utcnow()
    month = month or now.strftime("%Y-%m")
    total, lines = Decimal("0"), []
    if db.query(Clinic.status).filter(Clinic.id == clinic_id).scalar() == "trial":
        return total, lines
    rows = (
        db.query(ClinicAddon, Addon)
        .join(Addon, Addon.code == ClinicAddon.addon_code)
        .filter(
            ClinicAddon.clinic_id == clinic_id,
            ClinicAddon.enabled.is_(True),
            Addon.is_active.is_(True),
            Addon.released.is_not(False),
            Addon.code.notin_(BLOCKED_ADDON_CODES),
        )
        .all()
    )
    for ca, addon in rows:
        if ca.expires_at and ca.expires_at <= now:
            continue
        unit = Decimal(str(ca.custom_price if ca.custom_price is not None else addon.monthly_price))
        model = addon.pricing_model
        qty = admins if model == "per_user" else (ca.quantity or 1) if model == "per_unit" else 1
        amount = unit * qty
        total += amount
        lines.append({"concept": f"Add-on: {addon.name}", "qty": qty, "unit": float(unit), "amount": float(amount)})
        if model == "metered":
            used = addon_units_used(clinic_id, addon.code, month, db)
            extra = max(0, used - (addon.included_units or 0))
            if extra:
                up = Decimal(str(addon.unit_price or 0))
                total += up * extra
                lines.append({"concept": f"{addon.name}: {extra} {addon.unit_label or 'unidades'} extra (incluidas {addon.included_units or 0})",
                              "qty": extra, "unit": float(up), "amount": float(up * extra)})
    return total, lines


def effective_terms(clinic: Clinic, db: Session) -> dict:
    """Plan terms for THIS clinic: plan values, replaced by its custom deal (ClinicPlanOverride) and
    extended by active temporary limit overrides (extra included doctors)."""
    from app.models.saas import ClinicPlanOverride

    plan = clinic.plan
    ov = db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic.id).first()
    pick = lambda mine, base: base if mine is None else mine  # noqa: E731
    extra_docs = get_effective_limit(clinic, "doctors", db) - (plan.doctors_limit or 0)  # temporary overrides only
    return {
        "monthly_price": Decimal(str(pick(ov.monthly_price if ov else None, plan.monthly_price) or 0)),
        "doctors_limit": pick(ov.doctors_limit if ov else None, plan.doctors_limit or 0) + max(0, extra_docs),
        "included_workstations": pick(ov.included_workstations if ov else None, plan.included_workstations or 0),
        "included_users": pick(ov.included_users if ov else None, plan.included_users if plan.included_users is not None else 2),
        "excess_doctor_price": Decimal(str(pick(ov.excess_doctor_price if ov else None, plan.excess_doctor_price) or 0)),
        "excess_workstation_price": Decimal(str(pick(ov.excess_workstation_price if ov else None, plan.excess_workstation_price) or 0)),
        "excess_user_price": Decimal(str(pick(ov.excess_user_price if ov else None, plan.excess_user_price) or 0)),
        "custom": bool(ov),
    }


def monthly_plan_charge(clinic: Clinic, plan: Plan, db: Session, terms: dict | None = None) -> Decimal:
    """Recurring plan and licence charge, excluding add-ons and VAT."""
    if plan.is_free:
        return Decimal("0")
    if terms is None:
        terms = {
            "monthly_price": Decimal(str(plan.monthly_price or 0)),
            "doctors_limit": plan.doctors_limit or 0,
            "included_workstations": plan.included_workstations or 0,
            "included_users": plan.included_users if plan.included_users is not None else 2,
            "excess_doctor_price": Decimal(str(plan.excess_doctor_price or 0)),
            "excess_workstation_price": Decimal(str(plan.excess_workstation_price or 0)),
            "excess_user_price": Decimal(str(plan.excess_user_price or 0)),
        }
    licenses = clinic_licenses(clinic.id, db)
    workstations = max(1, clinic.billable_workstations or 1)
    doctor_overage = max(0, licenses["doctors"] - terms["doctors_limit"])
    workstation_overage = max(0, workstations - terms["included_workstations"])
    admin_overage = max(0, licenses["admins"] - terms["included_users"])
    return (
        Decimal(str(terms["monthly_price"]))
        + doctor_overage * Decimal(str(terms["excess_doctor_price"]))
        + workstation_overage * Decimal(str(terms["excess_workstation_price"]))
        + admin_overage * Decimal(str(terms["excess_user_price"]))
    )


def active_discounts(clinic_id: int, db: Session) -> list:
    from app.models.saas import ClinicDiscount

    now = datetime.utcnow()
    rows = db.query(ClinicDiscount).filter(ClinicDiscount.clinic_id == clinic_id, ClinicDiscount.is_active.is_(True)).order_by(ClinicDiscount.id).all()
    return [d for d in rows
            if (d.remaining_uses is None or d.remaining_uses > 0)
            and (d.valid_from is None or d.valid_from <= now) and (d.valid_to is None or d.valid_to >= now)]


def calculate_monthly_bill(clinic_id: int, month: str, db: Session) -> dict:
    """Monthly bill the PLATFORM charges a clinic (net of VAT).

    plan (or the clinic's custom price) + extra facultativo licences + extra admin users + add-ons
    - the clinic's active discounts. Free plans bill 0. Consultations/patients are unlimited.
    Pure calculation: discounts are only *consumed* when the invoice is generated.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    zero = {
        "plan_base_price": 0.0, "excess_consultations": 0, "excess_doctors": 0, "excess_users": 0,
        "excess_workstations": 0, "excess_charges": 0.0, "addons_charges": 0.0, "discount_total": 0.0,
        "discount_ids": [], "total_amount": 0.0, "lines": [], "seats": 0, "doctors": 0, "admins": 0,
        "workstations": 0,
    }
    if not clinic or not clinic.plan:
        return zero

    plan = clinic.plan
    D = lambda v: Decimal(str(v or 0))  # noqa: E731
    lic = clinic_licenses(clinic_id, db)
    if plan.is_free:
        return {**zero, "seats": lic["total"], "doctors": lic["doctors"], "admins": lic["admins"],
                "lines": [{"concept": f"Plan {plan.name} (gratuito)", "qty": 1, "unit": 0.0, "amount": 0.0}]}

    t = effective_terms(clinic, db)
    # Consultations/patients are unlimited; the hybrid tariff prices parallel workstations and named users.
    excess_doctors = max(0, lic["doctors"] - t["doctors_limit"])
    workstations = max(1, clinic.billable_workstations or 1)
    excess_workstations = max(0, workstations - t["included_workstations"])
    excess_users = max(0, lic["admins"] - t["included_users"])

    d_ch = D(excess_doctors) * t["excess_doctor_price"]
    w_ch = D(excess_workstations) * t["excess_workstation_price"]
    u_ch = D(excess_users) * t["excess_user_price"]
    excess_charges = d_ch + w_ch + u_ch
    a_total, a_lines = addon_charges(clinic_id, lic["admins"], db, month)

    plan_label = f"Plan {plan.name}" + (" (condiciones personalizadas)" if t["custom"] else "")
    lines = [{"concept": plan_label, "qty": 1, "unit": float(t["monthly_price"]), "amount": float(t["monthly_price"])}]
    if excess_doctors:
        lines.append({"concept": f"Licencias de facultativo extra (incluidas {t['doctors_limit']})", "qty": excess_doctors,
                      "unit": float(t["excess_doctor_price"]), "amount": float(d_ch)})
    if excess_workstations:
        lines.append({"concept": f"Puestos simultáneos extra (incluidos {t['included_workstations']})", "qty": excess_workstations,
                      "unit": float(t["excess_workstation_price"]), "amount": float(w_ch)})
    if excess_users:
        lines.append({"concept": f"Usuarios administrativos extra (incluidos {t['included_users']})", "qty": excess_users,
                      "unit": float(t["excess_user_price"]), "amount": float(u_ch)})
    lines += a_lines

    gross = t["monthly_price"] + excess_charges + a_total
    discount = Decimal("0")
    ids: list[int] = []
    rules = active_discounts(clinic_id, db)
    # extra CHARGE lines first (they are part of what discounts on "all" apply to)
    for d in [r for r in rules if (r.line_type or "discount") == "charge"]:
        amt = D(d.value).quantize(Decimal("0.01"))
        gross += amt
        ids.append(d.id)
        lines.append({"concept": f"Cargo: {d.reason}", "qty": 1, "unit": float(amt), "amount": float(amt)})
    for d in [r for r in rules if (r.line_type or "discount") != "charge"]:
        base = {"plan": t["monthly_price"], "addons": a_total}.get(d.applies_to, gross)
        amt = (base * D(d.value) / 100) if d.kind == "percent" else D(d.value)
        amt = min(amt.quantize(Decimal("0.01")), gross - discount)  # never below zero
        if amt <= 0:
            continue
        discount += amt
        ids.append(d.id)
        lines.append({"concept": f"Descuento: {d.reason}", "qty": 1, "unit": float(-amt), "amount": float(-amt)})

    total = gross - discount
    return {
        "plan_base_price": float(t["monthly_price"]),
        "excess_consultations": 0,
        "excess_doctors": excess_doctors,
        "excess_workstations": excess_workstations,
        "excess_users": excess_users,
        "excess_charges": float(excess_charges),
        "addons_charges": float(a_total),
        "discount_total": float(discount),
        "discount_ids": ids,
        "total_amount": float(total),
        "lines": lines,
        "seats": lic["total"],
        "doctors": lic["doctors"],
        "admins": lic["admins"],
        "workstations": workstations,
    }


def generate_invoice(clinic_id: int, month: str, db: Session) -> Optional[Invoice]:
    """Generate an invoice for a clinic for a specific month.

    If an invoice already exists for that month, returns it.
    """
    existing = (
        db.query(Invoice)
        .filter(Invoice.clinic_id == clinic_id, Invoice.month == month)
        .first()
    )
    if existing:
        return existing

    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic or not clinic.plan:
        return None

    bill = calculate_monthly_bill(clinic_id, month, db)

    # Due date is the 15th of the next month
    year, month_num = map(int, month.split("-"))
    if month_num == 12:
        due_date = datetime(year + 1, 1, 15)
    else:
        due_date = datetime(year, month_num + 1, 15)

    import json

    invoice = Invoice(
        clinic_id=clinic_id,
        month=month,
        plan_base_price=Decimal(str(bill["plan_base_price"])),
        excess_consultations=bill["excess_consultations"],
        excess_doctors=bill["excess_doctors"],
        excess_users=bill["excess_users"],
        excess_charges=Decimal(str(bill["excess_charges"])),
        addons_charges=Decimal(str(bill["addons_charges"])),
        discount_total=Decimal(str(bill["discount_total"])),
        total_amount=Decimal(str(bill["total_amount"])),
        lines=json.dumps(bill["lines"]),
        currency=clinic.plan.currency,
        status="draft",
        due_date=due_date,
    )
    db.add(invoice)
    # the discounts used on this invoice are consumed now (a draft that is never generated consumes nothing)
    from app.models.saas import ClinicDiscount

    for did in bill["discount_ids"]:
        d = db.query(ClinicDiscount).filter(ClinicDiscount.id == did).first()
        if d and d.remaining_uses is not None:
            d.remaining_uses -= 1
            if d.remaining_uses <= 0:
                d.is_active = False
    db.commit()
    db.refresh(invoice)
    return invoice


def check_overdue_invoices(db: Session, max_failures: int = 3) -> list[int]:
    """Mark invoices overdue; retry and access restrictions are managed by SaaS billing.

    `max_failures` is retained for API compatibility but no longer suspends tenants:
    suspension is only allowed after three charge attempts plus the read-only grace.
    """
    del max_failures
    now = datetime.utcnow()

    # Find all overdue invoices
    overdue_invoices = (
        db.query(Invoice)
        .filter(
            Invoice.status == "sent",
            Invoice.due_date < now,
        )
        .all()
    )

    for invoice in overdue_invoices:
        invoice.status = "overdue"

    if overdue_invoices:
        db.commit()

    return []


def send_usage_alert(clinic_id: int, warning_level: str, db: Session) -> Optional[UsageAlert]:
    """Send a usage alert email to the clinic admin.
    
    Returns the UsageAlert if sent, None if not needed.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic or not clinic.plan:
        return None

    plan = clinic.plan
    usage = get_current_month_usage(clinic_id, db)
    if not usage:
        return None

    current = usage.consultations_count
    limit = get_effective_limit(clinic, "consultations", db)

    if warning_level == "yellow":
        message = (
            f"Your clinic is at {int(current/limit*100)}% of the consultation limit "
            f"({current}/{limit}). Consider upgrading your plan to avoid service interruption."
        )
    elif warning_level == "red":
        message = (
            f"URGENT: Your clinic is at {int(current/limit*100)}% of the consultation limit "
            f"({current}/{limit}). New consultations will be blocked until you upgrade."
        )
    else:
        return None

    alert = UsageAlert(
        clinic_id=clinic_id,
        warning_level=warning_level,
        current_usage=current,
        limit=limit,
        message=message,
    )

    # Send email
    email_service = get_email_service()
    try:
        # Find clinic admins to notify
        from app.models.membership import ClinicMembership
        from app.models.user import User
        admins = (
            db.query(User)
            .join(ClinicMembership, ClinicMembership.user_id == User.id)
            .filter(
                ClinicMembership.clinic_id == clinic_id,
                ClinicMembership.status == "active",
                ClinicMembership.role.in_(["owner", "medical_admin"]),
                User.is_active.is_(True),
            )
            .all()
        )
        for admin in admins:
            if hasattr(email_service, "send_usage_alert"):
                email_service.send_usage_alert(
                    to_email=admin.email,
                    full_name=admin.full_name or "Admin",
                    alert=alert,
                )
            else:
                # Dev mode - just print
                print(f"\n--- DEV EMAIL (usage alert) ---")
                print(f"To: {admin.email}")
                print(f"Level: {warning_level}")
                print(message)
                print("--- END DEV EMAIL ---\n")
    except Exception as e:
        print(f"Error sending usage alert: {e}")

    return alert


def mark_invoice_paid(invoice_id: int, db: Session) -> Optional[Invoice]:
    """Mark an invoice as paid."""
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        return None

    invoice.status = "paid"
    invoice.paid_at = datetime.utcnow()

    # Reset payment failures for the clinic
    clinic = db.query(Clinic).filter(Clinic.id == invoice.clinic_id).first()
    if clinic:
        clinic.payment_failures = max(0, clinic.payment_failures - 1)

    db.commit()
    from app.services.saas_billing import reactivate_if_clear

    reactivate_if_clear(db, invoice.clinic_id)
    db.refresh(invoice)
    return invoice


def prorate_amount(old_price: Decimal, new_price: Decimal) -> Decimal:
    """Calculate the prorated difference for the remaining days of the current month.

    Returns a positive Decimal when upgrading (extra charge), negative when downgrading (credit).
    Uses the current day as the boundary: days already elapsed are billed at the old rate,
    remaining days at the new rate.
    """
    now = datetime.utcnow()
    # First day of current month
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    # First day of next month
    if now.month == 12:
        month_end = now.replace(year=now.year + 1, month=1, day=1)
    else:
        month_end = now.replace(month=now.month + 1, day=1)

    total_days = (month_end - month_start).days
    if total_days <= 0:
        return Decimal("0")

    remaining_days = (month_end - now).days
    if remaining_days <= 0:
        return Decimal("0")

    fraction = Decimal(remaining_days) / Decimal(total_days)
    diff = new_price - old_price
    return (diff * fraction).quantize(Decimal("0.01"))


def send_invoices_for_month(month: str, db: Session) -> int:
    """Generate + register (number, VAT, party snapshots, email) the month's invoices for active clinics.

    Returns the number of newly registered invoices. Card charging is a separate step
    (services.saas_billing.run_billing / charge_invoice).
    """
    from app.services.saas_billing import register_invoice

    count = 0
    for clinic in db.query(Clinic).filter(Clinic.status == "active").all():
        if not clinic.plan:
            continue
        invoice = generate_invoice(clinic.id, month, db)
        if invoice and invoice.status == "draft":
            register_invoice(db, invoice)
            count += 1
    return count
