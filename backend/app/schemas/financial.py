"""Schemas for financial summary endpoints."""
from datetime import date
from typing import Optional

from pydantic import BaseModel


class FinancialSummaryFilter(BaseModel):
    """Filters for the financial summary endpoint."""
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class PatientRevenue(BaseModel):
    """Revenue grouped by patient."""
    patient_id: int
    patient_name: str
    consultation_count: int
    total_amount: float


class MonthlyRevenue(BaseModel):
    """Revenue grouped by month."""
    month: str  # YYYY-MM format
    consultation_count: int
    total_amount: float


class FinancialSummary(BaseModel):
    """Complete financial summary response."""
    total_revenue: float
    pending_revenue: float
    completed_consultations: int
    pending_consultations: int
    patient_revenue: list[PatientRevenue]
    monthly_revenue: list[MonthlyRevenue]
