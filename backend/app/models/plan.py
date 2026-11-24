"""Plan, ClinicUsage, ClinicLimitOverride, and Invoice models for SaaS billing."""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db.session import Base


class InvoiceStatus(str, Enum):
    DRAFT = "draft"
    SENT = "sent"
    PAID = "paid"
    OVERDUE = "overdue"


class Plan(Base):
    """SaaS subscription plan with usage limits and pricing."""
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)

    # Pricing
    monthly_price = Column(Numeric(10, 2), nullable=False, default=0.0)
    currency = Column(String(3), default="EUR")

    # Usage limits
    consultations_limit = Column(Integer, nullable=False, default=100)
    doctors_limit = Column(Integer, nullable=False, default=5)
    included_workstations = Column(Integer, nullable=False, default=1, server_default="1")
    rooms_limit = Column(Integer, nullable=False, default=3)
    storage_limit_gb = Column(Integer, nullable=False, default=10)

    # Seats: active users (all roles) included in the base price, then billed per extra seat
    included_users = Column(Integer, nullable=False, default=10)
    excess_user_price = Column(Numeric(10, 2), nullable=False, default=0.0)

    # Excess pricing (per unit over limit)
    excess_consultation_price = Column(Numeric(10, 2), nullable=False, default=0.0)
    excess_doctor_price = Column(Numeric(10, 2), nullable=False, default=0.0)
    excess_workstation_price = Column(Numeric(10, 2), nullable=False, default=0.0, server_default="0")
    excess_room_price = Column(Numeric(10, 2), nullable=False, default=0.0)
    pricing_version = Column(Integer, nullable=False, default=2, server_default="2")

    # Free plan: no invoicing, HARD caps (doctors_limit / included_users) instead of paid overage
    is_free = Column(Boolean, nullable=True, default=False)

    # Metadata
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    clinics = relationship("Clinic", back_populates="plan")


class ClinicUsage(Base):
    """Monthly usage tracking per clinic."""
    __tablename__ = "clinic_usage"

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    month = Column(String(7), nullable=False, index=True)  # YYYY-MM format

    # Usage counters
    consultations_count = Column(Integer, default=0)
    active_doctors = Column(Integer, default=0)
    video_minutes = Column(Integer, default=0)
    storage_mb = Column(Integer, default=0)

    # Alert tracking
    yellow_alert_sent = Column(Boolean, default=False)
    red_alert_sent = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    clinic = relationship("Clinic", back_populates="usage")


class ClinicLimitOverride(Base):
    """Temporary limit override for a specific clinic."""
    __tablename__ = "clinic_limit_overrides"

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)

    # Override type: consultations, doctors, rooms
    override_type = Column(
        Enum("consultations", "doctors", "rooms", name="limit_override_types"),
        nullable=False,
    )
    extra_limit = Column(Integer, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    reason = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Relationships
    clinic = relationship("Clinic", back_populates="limit_overrides")
    created_by = relationship("User")


class Invoice(Base):
    """Monthly invoice for a clinic."""
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    month = Column(String(7), nullable=False, index=True)  # YYYY-MM format

    # Pricing breakdown
    plan_base_price = Column(Numeric(10, 2), nullable=False, default=0.0)
    excess_consultations = Column(Integer, default=0)
    excess_doctors = Column(Integer, default=0)
    excess_charges = Column(Numeric(10, 2), nullable=False, default=0.0)
    excess_users = Column(Integer, default=0)
    addons_charges = Column(Numeric(10, 2), nullable=False, default=0.0)
    lines = Column(Text, nullable=True)  # JSON breakdown [{concept, qty, unit, amount}]

    # Registered document (Plytix-style): sequential number per issuer+year, party snapshots, VAT, payment
    kind = Column(String(12), nullable=True, default="invoice")  # invoice | credit_note
    refund_of_id = Column(Integer, nullable=True)
    number = Column(Integer, nullable=True)
    name = Column(String(40), nullable=True, index=True)  # TM-2026-000001
    buyer_info = Column(Text, nullable=True)  # JSON snapshot
    seller_info = Column(Text, nullable=True)  # JSON snapshot
    vat_rate = Column(Numeric(5, 2), nullable=True, default=0)
    vat_total = Column(Numeric(10, 2), nullable=True, default=0)
    net_total = Column(Numeric(10, 2), nullable=True, default=0)
    payment_attempts = Column(Integer, nullable=True, default=0)
    refunded = Column(Numeric(10, 2), nullable=True, default=0)
    gateway_id = Column(String, nullable=True)
    gateway_status = Column(Text, nullable=True)
    billing_date = Column(DateTime, nullable=True)
    discount_total = Column(Numeric(10, 2), nullable=True, default=0)  # already subtracted from net_total
    total_amount = Column(Numeric(10, 2), nullable=False, default=0.0)
    currency = Column(String(3), default="EUR")

    # Status
    status = Column(
        Enum("draft", "sent", "paid", "overdue", "lost", name="invoice_statuses"),
        default="draft",
        nullable=False,
    )
    due_date = Column(DateTime, nullable=False)
    paid_at = Column(DateTime, nullable=True)
    pdf_url = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    clinic = relationship("Clinic", back_populates="invoices")
