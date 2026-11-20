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


def calculate_monthly_bill(clinic_id: int, month: str, db: Session) -> dict:
    """Calculate the monthly bill for a clinic.
    
    Bill = plan.base_price + (excess_consultations × excess_price) + (excess_doctors × excess_price)
    
    Returns a dict with the breakdown.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic or not clinic.plan:
        return {
            "plan_base_price": 0.0,
            "excess_consultations": 0,
            "excess_doctors": 0,
            "excess_charges": 0.0,
            "total_amount": 0.0,
        }

    plan = clinic.plan

    # Get usage for the specified month
    usage = (
        db.query(ClinicUsage)
        .filter(
            ClinicUsage.clinic_id == clinic_id,
            ClinicUsage.month == month,
        )
        .first()
    )

    if not usage:
        return {
            "plan_base_price": float(plan.monthly_price),
            "excess_consultations": 0,
            "excess_doctors": 0,
            "excess_charges": 0.0,
            "total_amount": float(plan.monthly_price),
        }

    # Calculate effective limits (including overrides)
    consultations_limit = get_effective_limit(clinic, "consultations", db)
    doctors_limit = get_effective_limit(clinic, "doctors", db)

    # Calculate excess
    excess_consultations = max(0, usage.consultations_count - consultations_limit)
    excess_doctors = max(0, usage.active_doctors - doctors_limit)

    excess_charges = (
        Decimal(str(excess_consultations)) * Decimal(str(plan.excess_consultation_price))
        + Decimal(str(excess_doctors)) * Decimal(str(plan.excess_doctor_price))
    )

    total = Decimal(str(plan.monthly_price)) + excess_charges

    return {
        "plan_base_price": float(plan.monthly_price),
        "excess_consultations": excess_consultations,
        "excess_doctors": excess_doctors,
        "excess_charges": float(excess_charges),
        "total_amount": float(total),
    }


def generate_invoice(clinic_id: int, month: str, db: Session) -> Optional[Invoice]:
    """Generate an invoice for a clinic for a specific month.
    
    If an invoice already exists for that month, returns it.
    """
    existing = (
        db.query(Invoice)
        .filter(
            Invoice.clinic_id == clinic_id,
            Invoice.month == month,
        )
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

    invoice = Invoice(
        clinic_id=clinic_id,
        month=month,
        plan_base_price=Decimal(str(bill["plan_base_price"])),
        excess_consultations=bill["excess_consultations"],
        excess_doctors=bill["excess_doctors"],
        excess_charges=Decimal(str(bill["excess_charges"])),
        total_amount=Decimal(str(bill["total_amount"])),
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
    """Generate and send invoices for all active clinics for a given month.
    
    Returns the number of invoices sent.
    """
    clinics = db.query(Clinic).filter(
        Clinic.status == "active"
    ).all()

    count = 0
    for clinic in clinics:
        if not clinic.plan:
            continue

        invoice = generate_invoice(clinic.id, month, db)
        if invoice and invoice.status == "draft":
            invoice.status = "sent"
            count += 1

    if count > 0:
        db.commit()

    return count
