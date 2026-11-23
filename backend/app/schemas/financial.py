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


class MonthlyConsultationCount(BaseModel):
    """Consultations completed per month for the last 6 months."""
    month: str  # YYYY-MM
    completed: int


class DashboardStats(BaseModel):
    """Analytics dashboard stats for a clinic."""
    # Consultations completed this month
    consultations_this_month: int
    # Consultations completed last month (for comparison)
    consultations_last_month: int
    # Monthly trend: list of last 6 months
    monthly_trend: list[MonthlyConsultationCount]
    # No-show rate this month (% of scheduled that were no_show)
    no_show_rate_this_month: float
    # No-show rate last month
    no_show_rate_last_month: float
    # Total revenue this month (completed payments)
    revenue_this_month: float
    # Average revenue per consultation this month
    avg_revenue_this_month: float
    # Active patients this month (patients with at least one consultation)
    active_patients_this_month: int
    # New patients this month (created this month)
    new_patients_this_month: int
    # Average consultation duration in minutes (completed consultations)
    avg_duration_minutes: float
