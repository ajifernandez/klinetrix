"""Schemas for Plan, ClinicUsage, ClinicLimitOverride, and Invoice models."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


# ─── Plan ───────────────────────────────────────────────────────────────────

class PlanBase(BaseModel):
    name: str
    description: Optional[str] = None
    monthly_price: float = 0.0
    currency: str = "EUR"
    consultations_limit: int = 100
    doctors_limit: int = 5
    included_workstations: int = Field(1, ge=1, le=500)
    rooms_limit: int = 3
    storage_limit_gb: int = 10
    included_users: int = 10
    excess_user_price: float = 0.0
    excess_consultation_price: float = 0.0
    excess_doctor_price: float = 0.0
    excess_workstation_price: float = Field(0.0, ge=0)
    excess_room_price: float = 0.0
    is_active: bool = True
    is_free: bool = False


class PlanCreate(PlanBase):
    pass


class PlanUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    monthly_price: Optional[float] = None
    currency: Optional[str] = None
    consultations_limit: Optional[int] = None
    doctors_limit: Optional[int] = None
    included_workstations: Optional[int] = Field(None, ge=1, le=500)
    rooms_limit: Optional[int] = None
    storage_limit_gb: Optional[int] = None
    included_users: Optional[int] = None
    excess_user_price: Optional[float] = None
    excess_consultation_price: Optional[float] = None
    excess_doctor_price: Optional[float] = None
    excess_workstation_price: Optional[float] = Field(None, ge=0)
    excess_room_price: Optional[float] = None
    is_active: Optional[bool] = None
    is_free: Optional[bool] = None


class PlanOut(PlanBase):
    id: int

    @field_validator("is_free", mode="before")
    @classmethod
    def _free(cls, v):
        return bool(v)

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PublicPlanOut(BaseModel):
    name: str
    description: Optional[str] = None
    monthly_price: float
    currency: str
    consultations_limit: int
    doctors_limit: int
    included_workstations: int
    storage_limit_gb: int
    included_users: int
    excess_user_price: float
    excess_doctor_price: float
    excess_workstation_price: float
    is_free: bool


# ─── ClinicUsage ────────────────────────────────────────────────────────────

class ClinicUsageOut(BaseModel):
    id: int
    clinic_id: int
    month: str
    consultations_count: int
    active_doctors: int
    video_minutes: int
    storage_mb: int
    yellow_alert_sent: bool
    red_alert_sent: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ─── ClinicLimitOverride ────────────────────────────────────────────────────

class ClinicLimitOverrideCreate(BaseModel):
    override_type: str  # consultations, doctors, rooms
    extra_limit: int
    expires_at: datetime
    reason: Optional[str] = None


class ClinicLimitOverrideOut(BaseModel):
    id: int
    clinic_id: int
    override_type: str
    extra_limit: int
    expires_at: datetime
    reason: Optional[str] = None
    created_at: datetime
    created_by_id: Optional[int] = None

    class Config:
        from_attributes = True


# ─── Invoice ────────────────────────────────────────────────────────────────

class InvoiceOut(BaseModel):
    id: int
    clinic_id: int
    month: str
    plan_base_price: float
    excess_consultations: int
    excess_doctors: int
    excess_users: int = 0
    excess_charges: float
    addons_charges: float = 0.0
    lines: list[dict] = []
    total_amount: float
    currency: str
    status: str
    kind: str = "invoice"
    name: Optional[str] = None
    number: Optional[int] = None
    net_total: float = 0.0
    vat_rate: float = 0.0
    vat_total: float = 0.0
    payment_attempts: int = 0
    refunded: float = 0.0
    discount_total: float = 0.0
    gateway_status: Optional[str] = None
    refund_of_id: Optional[int] = None
    due_date: datetime
    paid_at: Optional[datetime] = None
    pdf_url: Optional[str] = None
    created_at: datetime

    @field_validator("lines", mode="before")
    @classmethod
    def _parse_lines(cls, v):
        if v is None:
            return []
        if isinstance(v, str):
            import json

            try:
                return json.loads(v)
            except ValueError:
                return []
        return v

    @field_validator("kind", mode="before")
    @classmethod
    def _kind(cls, v):
        return v or "invoice"

    @field_validator("net_total", "vat_rate", "vat_total", "payment_attempts", "refunded", "discount_total", mode="before")
    @classmethod
    def _zero(cls, v):
        return v or 0

    @field_validator("excess_users", "addons_charges", mode="before")
    @classmethod
    def _none_to_zero(cls, v):
        return v or 0

    class Config:
        from_attributes = True


class InvoiceSummary(BaseModel):
    """Simplified invoice for clinic detail view."""
    id: int
    month: str
    total_amount: float
    status: str
    due_date: datetime
    paid_at: Optional[datetime] = None


# ─── Billing Clinic Summary ─────────────────────────────────────────────────

class BillingClinicSummary(BaseModel):
    """Summary view of a clinic for the superadmin billing dashboard."""
    clinic_id: int
    name: str
    status: str
    is_active: bool = True
    plan_name: Optional[str] = None
    consultations_used: int = 0
    consultations_limit: int = 0
    doctors_used: int = 0
    doctors_limit: int = 0
    rooms_used: int = 0
    rooms_limit: int = 0
    warning_level: str = "green"  # green, yellow, red
    monthly_revenue: float = 0.0


class BillingClinicDetail(BaseModel):
    """Detailed view of a clinic for the superadmin billing detail page."""
    clinic_id: int
    name: str
    domain: Optional[str] = None
    owner_name: Optional[str] = None
    owner_email: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    status: str
    is_active: bool = True
    plan_name: Optional[str] = None
    plan_id: Optional[int] = None
    trial_ends_at: Optional[datetime] = None
    suspended_at: Optional[datetime] = None
    suspension_reason: Optional[str] = None
    billing_access_mode: str = "active"
    read_only_until: Optional[datetime] = None
    payment_failures: int = 0
    billable_workstations: int = 1

    # Fiscal data (required before upgrade to paid plan)
    legal_name: Optional[str] = None
    tax_id: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    invoice_prefix: Optional[str] = "F"

    # Configuration status
    has_card: bool = False
    card_last4: Optional[str] = None
    email_configured: bool = False
    email_invoices_enabled: bool = False
    active_addons: list[str] = []

    # Usage
    consultations_used: int = 0
    consultations_limit: int = 0
    doctors_used: int = 0
    doctors_limit: int = 0
    rooms_used: int = 0
    rooms_limit: int = 0
    video_minutes: int = 0
    storage_mb: int = 0

    warning_level: str = "green"
    monthly_revenue: float = 0.0

    invoices: list[InvoiceSummary] = []
    overrides: list[ClinicLimitOverrideOut] = []


# ─── Usage Alert ────────────────────────────────────────────────────────────

class UsageAlert(BaseModel):
    clinic_id: int
    warning_level: str  # yellow, red
    current_usage: int
    limit: int
    message: str


# ─── Limit Check Result ─────────────────────────────────────────────────────

class LimitCheckResult(BaseModel):
    allowed: bool
    current_usage: int
    limit: int
    warning_level: str  # green, yellow, red
    message: str


# ─── Clinic with plan info ──────────────────────────────────────────────────

class ClinicWithPlan(BaseModel):
    id: int
    name: str
    domain: Optional[str] = None
    status: str
    plan_id: Optional[int] = None
    plan_name: Optional[str] = None
    trial_ends_at: Optional[datetime] = None
    suspended_at: Optional[datetime] = None
    payment_failures: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


# ─── My Plan (for clinic admin/doctor) ──────────────────────────────────────

class AddonUsageItem(BaseModel):
    """Usage info for a single activated add-on."""
    code: str
    name: str
    pricing_model: str
    used_units: int = 0
    included_units: int = 0
    unit_label: str = "unidades"
    unit_price: float = 0.0
    overage_units: int = 0
    overage_charge: float = 0.0


class MyPlanOut(BaseModel):
    plan_name: str
    monthly_price: float
    currency: str
    consultations_limit: int
    doctors_limit: int
    rooms_limit: int
    consultations_used: int
    doctors_used: int
    rooms_used: int
    warning_level: str
    month: str
    addon_usage: list[AddonUsageItem] = []


# ─── Fiscal Data (required before paid plan upgrade) ────────────────────────

class ClinicFiscalDataIn(BaseModel):
    """Fiscal/tax data for a clinic. Required fields for paid plans."""
    legal_name: Optional[str] = None
    tax_id: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    invoice_prefix: Optional[str] = None
