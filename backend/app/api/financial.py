"""Compatibility router for financial and clinic analytics endpoints."""
import csv
import io
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.features.identity.dependencies import get_current_user
from app.db.session import get_db
from app.models.consultation import Consultation, Payment
from app.models.clinic_ops import InsuranceCollection, PatientInvoice
from app.models.user import User
from app.schemas.financial import FinancialSummary
from app.features.clinic_analytics.api.dashboard import (
    get_dashboard_stats,
    router as analytics_router,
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
        .filter(
            Consultation.doctor_id == current_user.id,
            Consultation.consultation_type != "video",
            or_(Payment.method != "insurance", Payment.method.is_(None)),
        )
    )

    # Collected payments use their receipt date; pending amounts use the consultation date.
    if start_date:
        start = datetime.combine(start_date, datetime.min.time())
        query = query.filter(or_(
            and_(Payment.status == "completed", or_(
                Payment.completed_at >= start,
                and_(Payment.completed_at.is_(None), Consultation.scheduled_at >= start),
            )),
            and_(Payment.status != "completed", Consultation.scheduled_at >= start),
        ))
    if end_date:
        end = datetime.combine(end_date + timedelta(days=1), datetime.min.time())
        query = query.filter(or_(
            and_(Payment.status == "completed", or_(
                Payment.completed_at < end,
                and_(Payment.completed_at.is_(None), Consultation.scheduled_at < end),
            )),
            and_(Payment.status != "completed", Consultation.scheduled_at < end),
        ))

    payments = query.all()

    # Calculate totals
    total_revenue = 0.0
    pending_revenue = 0.0
    completed_consultation_ids = set()
    pending_consultation_ids = set()

    # Group by patient
    patient_data: dict[int, dict] = {}
    # Group by month
    monthly_data: dict[str, dict] = {}

    for payment in payments:
        consultation = payment.consultation
        amount = float(payment.amount)

        if payment.status == "completed":
            total_revenue += amount
        elif payment.status == "pending":
            pending_revenue += amount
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
                    "consultation_ids": set(),
                    "total_amount": 0.0,
                }
            patient_data[pid]["consultation_ids"].add(consultation.id)
            if payment.status == "completed":
                patient_data[pid]["total_amount"] += amount

        # Monthly grouping
        received_at = payment.completed_at if payment.status == "completed" and payment.completed_at else consultation.scheduled_at
        month_key = received_at.strftime("%Y-%m")
        if month_key not in monthly_data:
            monthly_data[month_key] = {
                "month": month_key,
                "consultation_ids": set(),
                "total_amount": 0.0,
            }
        monthly_data[month_key]["consultation_ids"].add(consultation.id)
        if payment.status == "completed":
            monthly_data[month_key]["total_amount"] += amount

        if payment.status == "completed":
            completed_consultation_ids.add(consultation.id)
        elif payment.status in ("pending", "processing"):
            pending_consultation_ids.add(consultation.id)

    collection_query = (
        db.query(InsuranceCollection, Consultation)
        .join(Consultation, Consultation.id == InsuranceCollection.consultation_id)
        .filter(Consultation.doctor_id == current_user.id, Consultation.consultation_type != "video")
    )
    if start_date:
        collection_query = collection_query.filter(InsuranceCollection.collection_date >= start_date)
    if end_date:
        collection_query = collection_query.filter(InsuranceCollection.collection_date < end_date + timedelta(days=1))
    for collection, consultation in collection_query.all():
        amount = float(collection.amount)
        total_revenue += amount
        completed_consultation_ids.add(consultation.id)
        patient = consultation.patient
        if patient:
            pid = patient.id
            if pid not in patient_data:
                patient_data[pid] = {
                    "patient_id": pid,
                    "patient_name": patient.full_name or "Desconocido",
                    "consultation_ids": set(),
                    "total_amount": 0.0,
                }
            patient_data[pid]["consultation_ids"].add(consultation.id)
            patient_data[pid]["total_amount"] += amount
        month_key = collection.collection_date.strftime("%Y-%m")
        if month_key not in monthly_data:
            monthly_data[month_key] = {"month": month_key, "consultation_ids": set(), "total_amount": 0.0}
        monthly_data[month_key]["consultation_ids"].add(consultation.id)
        monthly_data[month_key]["total_amount"] += amount

    invoice_query = (
        db.query(PatientInvoice)
        .join(Consultation, Consultation.id == PatientInvoice.consultation_id)
        .filter(
            Consultation.doctor_id == current_user.id,
            Consultation.consultation_type != "video",
            PatientInvoice.payer_type == "insurer",
            PatientInvoice.status == "issued",
        )
    )
    if start_date:
        invoice_query = invoice_query.filter(
            Consultation.scheduled_at >= datetime.combine(start_date, datetime.min.time())
        )
    if end_date:
        invoice_query = invoice_query.filter(
            Consultation.scheduled_at < datetime.combine(end_date + timedelta(days=1), datetime.min.time())
        )
    for invoice in invoice_query.all():
        received = sum((float(row.amount) for row in invoice.insurance_collections), 0.0)
        balance_due = max(float(invoice.total) - received, 0.0)
        if balance_due > 0:
            pending_revenue += balance_due
            pending_consultation_ids.add(invoice.consultation_id)

    patient_revenue = [
        {
            **{key: value for key, value in row.items() if key != "consultation_ids"},
            "consultation_count": len(row["consultation_ids"]),
        }
        for row in patient_data.values()
    ]
    monthly_revenue = [
        {
            **{key: value for key, value in row.items() if key != "consultation_ids"},
            "consultation_count": len(row["consultation_ids"]),
        }
        for row in monthly_data.values()
    ]

    patient_revenue.sort(key=lambda x: x["total_amount"], reverse=True)
    monthly_revenue.sort(key=lambda x: x["month"], reverse=True)

    return FinancialSummary(
        total_revenue=round(total_revenue, 2),
        pending_revenue=round(pending_revenue, 2),
        completed_consultations=len(completed_consultation_ids),
        pending_consultations=len(pending_consultation_ids),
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
        .filter(
            Consultation.doctor_id == current_user.id,
            Consultation.consultation_type != "video",
            or_(Payment.method != "insurance", Payment.method.is_(None)),
        )
    )

    if start_date:
        start = datetime.combine(start_date, datetime.min.time())
        query = query.filter(or_(
            and_(Payment.status == "completed", or_(
                Payment.completed_at >= start,
                and_(Payment.completed_at.is_(None), Consultation.scheduled_at >= start),
            )),
            and_(Payment.status != "completed", Consultation.scheduled_at >= start),
        ))
    if end_date:
        end = datetime.combine(end_date + timedelta(days=1), datetime.min.time())
        query = query.filter(or_(
            and_(Payment.status == "completed", or_(
                Payment.completed_at < end,
                and_(Payment.completed_at.is_(None), Consultation.scheduled_at < end),
            )),
            and_(Payment.status != "completed", Consultation.scheduled_at < end),
        ))

    payments = query.all()

    # Build CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Fecha", "Paciente", "Especialidad", "Estado", "Método / pagador", "Referencia",
        "Monto", "Moneda", "Estado Pago"
    ])

    for payment in payments:
        consultation = payment.consultation
        patient = consultation.patient
        writer.writerow([
            (payment.completed_at or consultation.scheduled_at).strftime("%Y-%m-%d") if (payment.completed_at or consultation.scheduled_at) else "",
            patient.full_name if patient else "Desconocido",
            consultation.specialty,
            consultation.status,
            payment.method or "—",
            payment.payment_reference or payment.stripe_payment_intent_id or "",
            float(payment.amount),
            payment.currency,
            payment.status,
        ])

    collection_query = (
        db.query(InsuranceCollection, Consultation)
        .join(Consultation, Consultation.id == InsuranceCollection.consultation_id)
        .filter(Consultation.doctor_id == current_user.id, Consultation.consultation_type != "video")
    )
    if start_date:
        collection_query = collection_query.filter(InsuranceCollection.collection_date >= start_date)
    if end_date:
        collection_query = collection_query.filter(InsuranceCollection.collection_date < end_date + timedelta(days=1))
    for collection, consultation in collection_query.all():
        patient = consultation.patient
        writer.writerow([
            collection.collection_date.isoformat(),
            patient.full_name if patient else "Desconocido",
            consultation.specialty,
            consultation.status,
            collection.insurer.name if collection.insurer else "Aseguradora",
            collection.reference or "",
            float(collection.amount),
            "EUR",
            "completed",
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ganancias.csv"},
    )


financial_router = router
router = APIRouter()
router.include_router(financial_router)
router.include_router(analytics_router)
