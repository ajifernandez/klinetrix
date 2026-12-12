"""Clinic analytics dashboard endpoint."""

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.features.identity.dependencies import get_current_user
from app.models.clinic_ops import InsuranceCollection
from app.models.consultation import Consultation, Payment
from app.models.user import Patient, User
from app.schemas.financial import DashboardStats, MonthlyConsultationCount

router = APIRouter()


@router.get("/dashboard-stats", response_model=DashboardStats)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get analytics dashboard stats for the clinic.

    Returns 5 key metrics scoped to the user's clinic:
    1. Consultations completed this month (with 6-month trend)
    2. No-show rate (% vs previous month)
    3. Revenue this month (total and average per consultation)
    4. Active patients (new vs recurrent)
    5. Average consultation duration in minutes

    Only accessible to owner and medical_admin roles.
    """
    # Authorization: only clinic owners and medical admins
    if current_user.role not in ("owner", "medical_admin", "superuser"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para ver el dashboard de analytics",
        )

    clinic_id = current_user.clinic_id
    if not clinic_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Usuario no asociado a una clínica",
        )

    now = datetime.utcnow()
    this_month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    next_month_start = (this_month_start + timedelta(days=31)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    last_month_start = (this_month_start - timedelta(days=1)).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    # Go back 6 months for the trend
    trend_months = []
    for i in range(5, -1, -1):
        m = this_month_start - timedelta(days=30 * i)
        m_start = m.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        next_m_start = (m_start + timedelta(days=31)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        # Clamp to next month start
        if next_m_start > this_month_start + timedelta(days=31):
            next_m_start = this_month_start + timedelta(days=31)
        completed_count = (
            db.query(Consultation)
            .filter(
                Consultation.clinic_id == clinic_id,
                Consultation.status == "completed",
                Consultation.consultation_type != "video",
                Consultation.scheduled_at >= m_start,
                Consultation.scheduled_at < next_m_start,
            )
            .count()
        )
        trend_months.append(
            MonthlyConsultationCount(
                month=m_start.strftime("%Y-%m"),
                completed=completed_count,
            )
        )

    # 1. Consultations completed this month
    consultations_this_month = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == "completed",
            Consultation.consultation_type != "video",
            Consultation.scheduled_at >= this_month_start,
        )
        .count()
    )
    consultations_last_month = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == "completed",
            Consultation.consultation_type != "video",
            Consultation.scheduled_at >= last_month_start,
            Consultation.scheduled_at < this_month_start,
        )
        .count()
    )

    # 2. No-show rate
    # This month
    scheduled_this_month = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.consultation_type != "video",
            Consultation.scheduled_at >= this_month_start,
        )
        .count()
    )
    no_show_this_month = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == "no_show",
            Consultation.consultation_type != "video",
            Consultation.scheduled_at >= this_month_start,
        )
        .count()
    )
    no_show_rate_this_month = (no_show_this_month / scheduled_this_month * 100) if scheduled_this_month > 0 else 0.0

    # Last month
    scheduled_last_month = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.consultation_type != "video",
            Consultation.scheduled_at >= last_month_start,
            Consultation.scheduled_at < this_month_start,
        )
        .count()
    )
    no_show_last_month = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == "no_show",
            Consultation.consultation_type != "video",
            Consultation.scheduled_at >= last_month_start,
            Consultation.scheduled_at < this_month_start,
        )
        .count()
    )
    no_show_rate_last_month = (no_show_last_month / scheduled_last_month * 100) if scheduled_last_month > 0 else 0.0

    # 3. Revenue this month
    revenue_this_month = 0.0
    revenue_consultation_ids = set()
    completed_consultations_with_payment = (
        db.query(Consultation)
        .join(Payment, Payment.consultation_id == Consultation.id)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == "completed",
            Consultation.consultation_type != "video",
            Payment.completed_at >= this_month_start,
            Payment.completed_at < next_month_start,
            Payment.status == "completed",
            or_(Payment.method != "insurance", Payment.method.is_(None)),
        )
        .all()
    )
    for c in completed_consultations_with_payment:
        revenue_this_month += float(c.payment.amount)
        revenue_consultation_ids.add(c.id)
    insurance_collections_this_month = (
        db.query(InsuranceCollection, Consultation)
        .join(Consultation, Consultation.id == InsuranceCollection.consultation_id)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == "completed",
            Consultation.consultation_type != "video",
            InsuranceCollection.collection_date >= this_month_start.date(),
            InsuranceCollection.collection_date < next_month_start.date(),
        )
        .all()
    )
    for collection, consultation in insurance_collections_this_month:
        revenue_this_month += float(collection.amount)
        revenue_consultation_ids.add(consultation.id)
    avg_revenue = (revenue_this_month / len(revenue_consultation_ids)) if revenue_consultation_ids else 0.0

    # 4. Active patients
    active_patient_ids = (
        db.query(Consultation.patient_id)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.consultation_type != "video",
            Consultation.scheduled_at >= this_month_start,
        )
        .distinct()
        .count()
    )
    new_patients_this_month = (
        db.query(Patient)
        .filter(
            Patient.clinic_id == clinic_id,
            Patient.created_at >= this_month_start,
        )
        .count()
    )

    # 5. Average consultation duration (completed with started_at and ended_at)
    completed_with_duration = (
        db.query(Consultation)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == "completed",
            Consultation.consultation_type != "video",
            Consultation.started_at.isnot(None),
            Consultation.ended_at.isnot(None),
            Consultation.scheduled_at >= this_month_start,
        )
        .all()
    )
    avg_duration = 0.0
    if completed_with_duration:
        total_minutes = 0.0
        for c in completed_with_duration:
            delta = c.ended_at - c.started_at
            total_minutes += delta.total_seconds() / 60.0
        avg_duration = total_minutes / len(completed_with_duration)

    return DashboardStats(
        consultations_this_month=consultations_this_month,
        consultations_last_month=consultations_last_month,
        monthly_trend=trend_months,
        no_show_rate_this_month=round(no_show_rate_this_month, 1),
        no_show_rate_last_month=round(no_show_rate_last_month, 1),
        revenue_this_month=round(revenue_this_month, 2),
        avg_revenue_this_month=round(avg_revenue, 2),
        active_patients_this_month=active_patient_ids,
        new_patients_this_month=new_patients_this_month,
        avg_duration_minutes=round(avg_duration, 1),
    )