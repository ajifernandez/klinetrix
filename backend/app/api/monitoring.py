"""Monitoring and health check API for system observability."""
import os
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.permissions import clinic_scoped, has_perm
from app.db.session import get_db
from app.models.consultation import Consultation, ConsultationStatus
from app.models.user import User, Patient
from app.models.clinic import Clinic

router = APIRouter()


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Public health check endpoint."""
    db_healthy = False
    try:
        db.execute(text("SELECT 1"))
        db_healthy = True
    except Exception:
        pass

    return {
        "status": "healthy" if db_healthy else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "database": "connected" if db_healthy else "disconnected",
    }


@router.get("/metrics")
def get_metrics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get system metrics. Admin only."""
    if not has_perm(current_user, "monitoring.view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    now = datetime.utcnow()
    today = now.date()
    yesterday = today - timedelta(days=1)
    week_ago = today - timedelta(days=7)

    def C():
        return clinic_scoped(db.query(Consultation), Consultation, current_user)

    # Consultation metrics
    consultations_today = C().filter(
        Consultation.scheduled_at >= today
    ).count()

    consultations_completed_today = C().filter(
        Consultation.status == ConsultationStatus.COMPLETED,
        Consultation.ended_at >= today,
    ).count()

    consultations_this_week = C().filter(
        Consultation.scheduled_at >= week_ago
    ).count()

    # Average video duration (in minutes) for completed consultations this week
    completed = (
        C()
        .filter(
            Consultation.status == ConsultationStatus.COMPLETED,
            Consultation.started_at >= week_ago,
            Consultation.ended_at.isnot(None),
            Consultation.started_at.isnot(None),
        )
        .all()
    )
    avg_duration = 0
    if completed:
        total_minutes = sum(
            (c.ended_at - c.started_at).total_seconds() / 60
            for c in completed
        )
        avg_duration = round(total_minutes / len(completed), 1)

    # User counts
    total_doctors = clinic_scoped(db.query(User), User, current_user).filter(
        User.is_medical_professional.is_(True)
    ).count()

    total_patients = clinic_scoped(db.query(Patient), Patient, current_user).count()

    total_clinics = db.query(Clinic).count()

    active_clinics = db.query(Clinic).filter(
        Clinic.status == "active"
    ).count()

    return {
        "timestamp": now.isoformat(),
        "consultations": {
            "today": consultations_today,
            "completed_today": consultations_completed_today,
            "this_week": consultations_this_week,
            "avg_duration_minutes": avg_duration,
        },
        "users": {
            "doctors": total_doctors,
            "patients": total_patients,
        },
        "clinics": {
            "total": total_clinics,
            "active": active_clinics,
        },
    }


@router.get("/usage/summary")
def get_usage_summary(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get usage summary for the last N days. Admin only."""
    if not has_perm(current_user, "monitoring.view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    since = datetime.utcnow() - timedelta(days=days)

    # Status breakdown
    status_counts = {}
    for s in ConsultationStatus:
        count = clinic_scoped(db.query(Consultation), Consultation, current_user).filter(
            Consultation.scheduled_at >= since,
            Consultation.status == s.value,
        ).count()
        if count > 0:
            status_counts[s.value] = count

    # Specialty breakdown
    specialty_counts = {}
    results = (
        clinic_scoped(db.query(Consultation.specialty, func.count(Consultation.id)), Consultation, current_user)
        .filter(Consultation.scheduled_at >= since)
        .group_by(Consultation.specialty)
        .all()
    )
    for specialty, count in results:
        specialty_counts[specialty or "General"] = count

    return {
        "period_days": days,
        "since": since.isoformat(),
        "status_breakdown": status_counts,
        "specialty_breakdown": specialty_counts,
    }
