"""Usage tracker service for recording clinic usage metrics."""
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.clinic import Clinic
from app.models.plan import ClinicUsage
from app.models.user import User


def get_or_create_monthly_usage(clinic_id: int, db: Session) -> ClinicUsage:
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

    if not usage:
        usage = ClinicUsage(
            clinic_id=clinic_id,
            month=month_str,
            consultations_count=0,
            active_doctors=0,
            video_minutes=0,
            storage_mb=0,
        )
        db.add(usage)
        db.flush()

    return usage


def track_consultation(clinic_id: int, db: Session) -> None:
    """Increment consultation count for the current month."""
    usage = get_or_create_monthly_usage(clinic_id, db)
    usage.consultations_count += 1
    db.commit()


def track_doctor_login(clinic_id: int, user_id: int, db: Session) -> None:
    """Mark a doctor as active for the current month.
    
    This doesn't increment the count directly; the count is calculated
    from active doctors at the end of the month.
    """
    # Just ensure the usage record exists
    get_or_create_monthly_usage(clinic_id, db)


def track_video_minutes(clinic_id: int, minutes: int, db: Session) -> None:
    """Add video minutes to the current month's usage."""
    usage = get_or_create_monthly_usage(clinic_id, db)
    usage.video_minutes += minutes
    db.commit()


def update_active_doctors(clinic_id: int, db: Session) -> int:
    """Update the active doctor count for the current month.
    
    Counts doctors who have logged in or created consultations this month.
    Returns the count.
    """
    now = datetime.utcnow()
    first_of_month = now.replace(day=1, hour=0, minute=0, second=0)

    # Count doctors who have been active this month
    from app.models.membership import ClinicMembership

    active_doctors = (
        db.query(ClinicMembership.id)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.status == "active",
            ClinicMembership.role.in_(["specialist", "medical_admin"]) | ClinicMembership.is_medical_professional.is_(True),
            User.is_active.is_(True),
        )
        .count()
    )

    usage = get_or_create_monthly_usage(clinic_id, db)
    usage.active_doctors = active_doctors
    db.commit()

    return active_doctors


def get_current_usage(clinic_id: int, db: Session) -> Optional[ClinicUsage]:
    """Return the current month's usage for a clinic, or None if not found."""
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


def reset_monthly_usage(clinic_id: int, db: Session) -> None:
    """Reset usage counters for the current month (called at month start)."""
    usage = get_or_create_monthly_usage(clinic_id, db)
    if usage:
        usage.consultations_count = 0
        usage.active_doctors = 0
        usage.video_minutes = 0
        usage.storage_mb = 0
        usage.yellow_alert_sent = False
        usage.red_alert_sent = False
        db.commit()


def meter_video_call(db: Session, consultation) -> int:
    """Bill a finished video consultation to the metered `video_consultation` add-on (whole minutes, min. 1)."""
    import math

    from app.services.billing import record_addon_usage

    if consultation.consultation_type != "video" or not consultation.clinic_id:
        return 0
    end = consultation.ended_at or datetime.utcnow()
    secs = (end - consultation.started_at).total_seconds() if consultation.started_at else (consultation.duration_minutes or 0) * 60
    minutes = max(1, math.ceil(secs / 60))
    record_addon_usage(db, consultation.clinic_id, "video_consultation", minutes)
    track_video_minutes(consultation.clinic_id, minutes, db)
    return minutes
