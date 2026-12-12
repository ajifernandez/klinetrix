"""Compatibility router for financial and clinic analytics endpoints."""

from fastapi import APIRouter

from app.features.clinic_analytics.api.dashboard import (
    get_dashboard_stats,
    router as analytics_router,
)
from app.features.clinic_operations.api.financial import (
    export_financial_csv,
    get_financial_summary,
    router as financial_router,
)

__all__ = [
    "export_financial_csv",
    "financial_router",
    "get_dashboard_stats",
    "get_financial_summary",
    "router",
]

router = APIRouter()
router.include_router(financial_router)
router.include_router(analytics_router)