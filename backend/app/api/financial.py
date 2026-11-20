"""Financial summary endpoints for the gains dashboard."""
import csv
import io
from datetime import date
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
    FinancialSummary,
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
        .filter(Consultation.doctor_id == current_user.id)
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
        .filter(Consultation.doctor_id == current_user.id)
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
