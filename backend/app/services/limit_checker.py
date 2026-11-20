"""Limit checker service for verifying clinic usage against plan limits."""
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.clinic import Clinic
from app.models.plan import ClinicLimitOverride, ClinicUsage, Plan
from app.schemas.plan import LimitCheckResult


def get_warning_level(usage: int, limit: int) -> str:
    """Return warning level based on usage percentage.
    
    green: < 75%
    yellow: 75-90%
    red: > 90%
    """
    if limit <= 0:
        return "green"
    percentage = usage / limit
    if percentage > 1.0:
        return "red"
    elif percentage >= 0.9:
        return "red"
    elif percentage >= 0.75:
        return "yellow"
    return "green"


def get_effective_limit(clinic: Clinic, override_type: str, db: Session) -> int:
    """Get the effective limit for a clinic including overrides.
    
    The effective limit is the plan limit + any active overrides.
    """
    if not clinic.plan:
        return 0

    # Get base limit from plan
    plan = clinic.plan
    if override_type == "consultations":
        base_limit = plan.consultations_limit
    elif override_type == "doctors":
        base_limit = plan.doctors_limit
    elif override_type == "rooms":
        base_limit = plan.rooms_limit
    else:
        return 0

    # Add active overrides
    now = datetime.utcnow()
    active_overrides = (
        db.query(ClinicLimitOverride)
        .filter(
            ClinicLimitOverride.clinic_id == clinic.id,
            ClinicLimitOverride.override_type == override_type,
            ClinicLimitOverride.expires_at > now,
        )
        .all()
    )
    extra = sum(o.extra_limit for o in active_overrides)
    return base_limit + extra


def get_current_month_usage(clinic_id: int, db: Session) -> Optional[ClinicUsage]:
    """Get or create the current month's usage record for a clinic."""
    now = datetime.utcnow()
    month_str = now.strftime("%Y-%m")

    usage = (
        db.query(ClinicUsage)
        .filter(
            ClinicUsage.clinic_id == clinic_id,
            ClinicUsage.month == month_str,
        )
        .first()
    )
    return usage


def check_consultation_limit(clinic_id: int, db: Session) -> LimitCheckResult:
    """Check if a clinic can create a new consultation.
    
    Returns LimitCheckResult with allowed=False if limit is exceeded.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        return LimitCheckResult(
            allowed=True,
            current_usage=0,
            limit=0,
            warning_level="green",
            message="Clinic not found, allowing by default",
        )

    if not clinic.plan:
        return LimitCheckResult(
            allowed=True,
            current_usage=0,
            limit=0,
            warning_level="green",
            message="No plan assigned, allowing by default",
        )

    effective_limit = get_effective_limit(clinic, "consultations", db)
    usage = get_current_month_usage(clinic_id, db)
    current = usage.consultations_count if usage else 0

    warning = get_warning_level(current, effective_limit)
    allowed = current < effective_limit

    if not allowed:
        message = f"Consultation limit reached ({current}/{effective_limit}). Please upgrade your plan."
    elif warning == "red":
        message = f"Consultation limit almost reached ({current}/{effective_limit}). Consider upgrading."
    elif warning == "yellow":
        message = f"Consultation usage at {int(current/effective_limit*100)}% ({current}/{effective_limit})."
    else:
        message = f"Consultation usage: {current}/{effective_limit}."

    return LimitCheckResult(
        allowed=allowed,
        current_usage=current,
        limit=effective_limit,
        warning_level=warning,
        message=message,
    )


def check_doctor_limit(clinic_id: int, db: Session) -> LimitCheckResult:
    """Check if a clinic can add a new doctor.
    
    Returns LimitCheckResult with allowed=False if limit is exceeded.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        return LimitCheckResult(
            allowed=True,
            current_usage=0,
            limit=0,
            warning_level="green",
            message="Clinic not found, allowing by default",
        )

    if not clinic.plan:
        return LimitCheckResult(
            allowed=True,
            current_usage=0,
            limit=0,
            warning_level="green",
            message="No plan assigned, allowing by default",
        )

    effective_limit = get_effective_limit(clinic, "doctors", db)
    usage = get_current_month_usage(clinic_id, db)
    current = usage.active_doctors if usage else 0

    warning = get_warning_level(current, effective_limit)
    allowed = current < effective_limit

    if not allowed:
        message = f"Doctor limit reached ({current}/{effective_limit}). Please upgrade your plan."
    elif warning == "red":
        message = f"Doctor limit almost reached ({current}/{effective_limit}). Consider upgrading."
    elif warning == "yellow":
        message = f"Doctor usage at {int(current/effective_limit*100)}% ({current}/{effective_limit})."
    else:
        message = f"Doctor usage: {current}/{effective_limit}."

    return LimitCheckResult(
        allowed=allowed,
        current_usage=current,
        limit=effective_limit,
        warning_level=warning,
        message=message,
    )


def check_room_limit(clinic_id: int, db: Session) -> LimitCheckResult:
    """Check if a clinic can create a new video room.
    
    Returns LimitCheckResult with allowed=False if limit is exceeded.
    """
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        return LimitCheckResult(
            allowed=True,
            current_usage=0,
            limit=0,
            warning_level="green",
            message="Clinic not found, allowing by default",
        )

    if not clinic.plan:
        return LimitCheckResult(
            allowed=True,
            current_usage=0,
            limit=0,
            warning_level="green",
            message="No plan assigned, allowing by default",
        )

    effective_limit = get_effective_limit(clinic, "rooms", db)
    # For rooms, we count active consultations (IN_PROGRESS)
    now = datetime.utcnow()
    from app.models.consultation import Consultation, ConsultationStatus
    current = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == ConsultationStatus.IN_PROGRESS,
        )
        .count()
    )

    warning = get_warning_level(current, effective_limit)
    allowed = current < effective_limit

    if not allowed:
        message = f"Room limit reached ({current}/{effective_limit}). Please upgrade your plan."
    elif warning == "red":
        message = f"Room limit almost reached ({current}/{effective_limit}). Consider upgrading."
    elif warning == "yellow":
        message = f"Room usage at {int(current/effective_limit*100)}% ({current}/{effective_limit})."
    else:
        message = f"Room usage: {current}/{effective_limit}."

    return LimitCheckResult(
        allowed=allowed,
        current_usage=current,
        limit=effective_limit,
        warning_level=warning,
        message=message,
    )


def should_send_alert(clinic_id: int, warning_level: str, db: Session) -> bool:
    """Check if an alert should be sent for the current month.
    
    Returns True if the alert hasn't been sent yet for this month.
    """
    usage = get_current_month_usage(clinic_id, db)
    if not usage:
        return True

    if warning_level == "yellow":
        return not usage.yellow_alert_sent
    elif warning_level == "red":
        return not usage.red_alert_sent
    return False


def mark_alert_sent(clinic_id: int, warning_level: str, db: Session) -> None:
    """Mark an alert as sent for the current month."""
    usage = get_current_month_usage(clinic_id, db)
    if usage:
        if warning_level == "yellow":
            usage.yellow_alert_sent = True
        elif warning_level == "red":
            usage.red_alert_sent = True
        db.commit()
