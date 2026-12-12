"""Financial summary and analytics dashboard endpoints."""
import csv
import io
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db.session import get_db
from app.models.consultation import Consultation, Payment
from app.models.user import Patient, User
from app.schemas.financial import (
    DashboardStats,
    FinancialSummary,
    MonthlyConsultationCount,
    MonthlyRevenue,
    PatientRevenue,
)

router = APIRouter()


@router.get("/summary", response_model=FinancialSummary)
def get_financial_summary(
    start_date: Optional[date] = Query(None, description="Filter start date (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="Filter end date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get financial summary for the authenticated doctor with optional date filters."""
    # Base query: payments for this doctor's consultations
    query = (
        db.query(Payment)
        .join(Consultation, Payment.consultation_id == Consultation.id)
        .filter(Consultation.doctor_id == current_user.id, Consultation.consultation_type != "video")
    )

    # Apply date filters
    if start_date:
        query = query.filter(Consultation.scheduled_at >= start_date)
    if end_date:
        query = query.filter(Consultation.scheduled_at <= end_date)

    payments = query.all()

    # Calculate totals
    total_revenue = 0.0
    pending_revenue = 0.0
    completed_consultations = 0
    pending_consultations = 0

    # Group by patient
    patient_data: dict[int, dict] = {}
    # Group by month
    monthly_data: dict[str, dict] = {}

    for payment in payments:
        consultation = payment.consultation
        amount = float(payment.amount)

        if payment.status == "completed":
            total_revenue += amount
            completed_consultations += 1
        elif payment.status == "pending":
            pending_revenue += amount
            pending_consultations += 1
        elif payment.status in ("processing",):
            pending_revenue += amount

        # Patient grouping
        patient = consultation.patient
        if patient:
            pid = patient.id
            if pid not in patient_data:
                patient_data[pid] = {
                    "patient_id": pid,
                    "patient_name": patient.full_name or "Desconocido",
                    "consultation_count": 0,
                    "total_amount": 0.0,
                }
            patient_data[pid]["consultation_count"] += 1
            if payment.status == "completed":
                patient_data[pid]["total_amount"] += amount

        # Monthly grouping
        month_key = consultation.scheduled_at.strftime("%Y-%m")
        if month_key not in monthly_data:
            monthly_data[month_key] = {
                "month": month_key,
                "consultation_count": 0,
                "total_amount": 0.0,
            }
        monthly_data[month_key]["consultation_count"] += 1
        if payment.status == "completed":
            monthly_data[month_key]["total_amount"] += amount

    patient_revenue = sorted(
        patient_data.values(), key=lambda x: x["total_amount"], reverse=True
    )
    monthly_revenue = sorted(
        monthly_data.values(), key=lambda x: x["month"], reverse=True
    )

    return FinancialSummary(
        total_revenue=round(total_revenue, 2),
        pending_revenue=round(pending_revenue, 2),
        completed_consultations=completed_consultations,
        pending_consultations=pending_consultations,
        patient_revenue=patient_revenue,
        monthly_revenue=monthly_revenue,
    )


@router.get("/export/csv")
def export_financial_csv(
    start_date: Optional[date] = Query(None, description="Filter start date (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="Filter end date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export financial summary as CSV."""
    # Get the same data as the summary endpoint
    query = (
        db.query(Payment)
        .join(Consultation, Payment.consultation_id == Consultation.id)
        .filter(Consultation.doctor_id == current_user.id, Consultation.consultation_type != "video")
    )

    if start_date:
        query = query.filter(Consultation.scheduled_at >= start_date)
    if end_date:
        query = query.filter(Consultation.scheduled_at <= end_date)

    payments = query.all()

    # Build CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Fecha", "Paciente", "Especialidad", "Estado",
        "Monto", "Moneda", "Estado Pago"
    ])

    for payment in payments:
        consultation = payment.consultation
        patient = consultation.patient
        writer.writerow([
            consultation.scheduled_at.strftime("%Y-%m-%d") if consultation.scheduled_at else "",
            patient.full_name if patient else "Desconocido",
            consultation.specialty,
            consultation.status,
            float(payment.amount),
            payment.currency,
            payment.status,
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ganancias.csv"},
    )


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

    now = datetime.utcnow
    this_month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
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
    completed_consultations_with_payment = (
        db.query(Consultation)
        .join(Payment, Payment.consultation_id == Consultation.id)
        .filter(
            Consultation.clinic_id == clinic_id,
            Consultation.status == "completed",
            Consultation.consultation_type != "video",
            Consultation.scheduled_at >= this_month_start,
            Payment.status == "completed",
        )
        .all()
    )
    for c in completed_consultations_with_payment:
        revenue_this_month += float(c.payment.amount)
    avg_revenue = (revenue_this_month / len(completed_consultations_with_payment)) if completed_consultations_with_payment else 0.0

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
