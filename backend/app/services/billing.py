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


def clinic_seats(clinic_id: int, db: Session) -> int:
    """Billable seats = active users of the clinic (any role, superadmins excluded)."""
    from app.models.user import User

    return (
        db.query(User)
        .filter(User.clinic_id == clinic_id, User.is_active.is_(True), User.is_superuser.isnot(True))
        .count()
    )


def addon_charges(clinic_id: int, seats: int, db: Session) -> tuple[Decimal, list[dict]]:
    """Monthly add-on cost for a clinic: negotiated price wins over catalog; per_user scales with seats."""
    from app.models.addon import Addon, ClinicAddon

    now = datetime.utcnow()
    total, lines = Decimal("0"), []
    rows = (
        db.query(ClinicAddon, Addon)
        .join(Addon, Addon.code == ClinicAddon.addon_code)
        .filter(ClinicAddon.clinic_id == clinic_id, ClinicAddon.enabled.is_(True), Addon.is_active.is_(True))
        .all()
    )
    for ca, addon in rows:
        if ca.expires_at and ca.expires_at <= now:
            continue
        unit = Decimal(str(ca.custom_price if ca.custom_price is not None else addon.monthly_price))
        qty = seats if addon.pricing_model == "per_user" else 1
        amount = unit * qty
        total += amount
        lines.append({"concept": f"Add-on: {addon.name}", "qty": qty, "unit": float(unit), "amount": float(amount)})
    return total, lines


def calculate_monthly_bill(clinic_id: int, month: str, db: Session) -> dict:
    """Monthly bill the PLATFORM charges a clinic.

    total = plan base + excess consultations + excess doctors + excess seats + add-ons
    Returns the breakdown plus invoice `lines`.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    zero = {
        "plan_base_price": 0.0, "excess_consultations": 0, "excess_doctors": 0, "excess_users": 0,
        "excess_charges": 0.0, "addons_charges": 0.0, "total_amount": 0.0, "lines": [], "seats": 0,
    }
    if not clinic or not clinic.plan:
        return zero

    plan = clinic.plan
    D = lambda v: Decimal(str(v or 0))  # noqa: E731

    usage = (
        db.query(ClinicUsage)
        .filter(ClinicUsage.clinic_id == clinic_id, ClinicUsage.month == month)
        .first()
    )
    seats = clinic_seats(clinic_id, db)

    excess_consultations = excess_doctors = 0
    if usage:
        excess_consultations = max(0, usage.consultations_count - get_effective_limit(clinic, "consultations", db))
        excess_doctors = max(0, usage.active_doctors - get_effective_limit(clinic, "doctors", db))
    excess_users = max(0, seats - (plan.included_users if plan.included_users is not None else 10))

    c_ch = D(excess_consultations) * D(plan.excess_consultation_price)
    d_ch = D(excess_doctors) * D(plan.excess_doctor_price)
    u_ch = D(excess_users) * D(plan.excess_user_price)
    excess_charges = c_ch + d_ch + u_ch
    a_total, a_lines = addon_charges(clinic_id, seats, db)

    lines = [{"concept": f"Plan {plan.name}", "qty": 1, "unit": float(D(plan.monthly_price)),
              "amount": float(D(plan.monthly_price))}]
    if excess_consultations:
        lines.append({"concept": "Consultas por encima del plan", "qty": excess_consultations,
                      "unit": float(D(plan.excess_consultation_price)), "amount": float(c_ch)})
    if excess_doctors:
        lines.append({"concept": "Médicos por encima del plan", "qty": excess_doctors,
                      "unit": float(D(plan.excess_doctor_price)), "amount": float(d_ch)})
    if excess_users:
        lines.append({"concept": "Asientos/usuarios extra", "qty": excess_users,
                      "unit": float(D(plan.excess_user_price)), "amount": float(u_ch)})
    lines += a_lines

    total = D(plan.monthly_price) + excess_charges + a_total
    return {
        "plan_base_price": float(plan.monthly_price),
        "excess_consultations": excess_consultations,
        "excess_doctors": excess_doctors,
        "excess_users": excess_users,
        "excess_charges": float(excess_charges),
        "addons_charges": float(a_total),
        "total_amount": float(total),
        "lines": lines,
        "seats": seats,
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
        total_amount=Decimal(str(bill["total_amount"])),
        lines=json.dumps(bill["lines"]),
        currency=clinic.plan.currency,
        status="draft",
        due_date=due_date,
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return invoice


def check_overdue_invoices(db: Session, max_failures: int = 3) -> list[int]:
    """Check for overdue invoices and suspend clinics if needed.
    
    Returns a list of clinic_ids that were suspended.
    """
    now = datetime.utcnow()
    suspended_clinics = []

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
        clinic = db.query(Clinic).filter(Clinic.id == invoice.clinic_id).first()
        if not clinic:
            continue

        # Mark invoice as overdue
        invoice.status = "overdue"
        clinic.payment_failures += 1

        if clinic.payment_failures >= max_failures:
            # Suspend the clinic
            if clinic.status != "suspended":
                clinic.status = "suspended"
                clinic.suspended_at = now
                clinic.suspension_reason = (
                    f"Access suspended after {max_failures} failed payment attempts. "
                    "Please contact support to resolve."
                )
                suspended_clinics.append(clinic.id)

    if overdue_invoices:
        db.commit()

    return suspended_clinics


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
        from app.models.user import User
        admins = (
            db.query(User)
            .filter(
                User.clinic_id == clinic_id,
                User.is_active == True,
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
    db.refresh(invoice)
    return invoice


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
