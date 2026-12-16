"""Clinic model for multi-tenancy support."""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from app.core.clinic_config import default_modules_for, resolve_modules
from app.core.encrypted_type import EncryptedString
from app.db.session import Base


def _default_clinic_specialties(context) -> list[str]:
    clinic_type = context.get_current_parameters().get("clinic_type") or "general_medicine"
    clinic_type = getattr(clinic_type, "value", clinic_type)
    return [] if clinic_type == "polyclinic" else [clinic_type]


def _default_enabled_modules(context) -> list[str]:
    params = context.get_current_parameters()
    clinic_type = params.get("clinic_type") or "general_medicine"
    specialties = params.get("clinic_specialties")
    if specialties:
        return resolve_modules(
            specialties,
            params.get("module_overrides"),
            clinic_type,
        )
    return default_modules_for(clinic_type)


class Clinic(Base):
    __tablename__ = "clinics"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    domain = Column(String, unique=True, nullable=True)
    logo_url = Column(String, nullable=True)
    primary_color = Column(String, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Public booking slug + fiscal data (printed on invoices the clinic issues)
    slug = Column(String, nullable=True, index=True)
    legal_name = Column(String, nullable=True)
    tax_id = Column(String, nullable=True)
    address = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    email = Column(String, nullable=True)
    invoice_prefix = Column(String, nullable=True, default="F")
    default_tax_pct = Column(Numeric(5, 2), nullable=True, default=0)
    # Logo (served by /clinic/logo/{id}); stored in DB so no extra volume is needed
    logo_data = Column(LargeBinary, nullable=True)
    logo_mime = Column(String, nullable=True)
    email_invoices = Column(Boolean, nullable=True, default=False)  # e-mail every issued invoice to the patient
    # Postmark multi-tenant email config (NULL = use global defaults)
    postmark_server_token = Column(EncryptedString, nullable=True)  # NULL = use POSTMARK_SERVER_TOKEN
    from_email = Column(String, nullable=True)  # NULL = use PLATFORM_BILLING_EMAIL
    from_name = Column(String, nullable=True)  # NULL = use "{clinic_name} - Facturación"
    reply_to_email = Column(String, nullable=True)  # NULL = use clinic.email
    custom_domain_verified = Column(Boolean, default=False)
    # Agenda grid
    agenda_start_hour = Column(Integer, nullable=True, default=8)
    agenda_end_hour = Column(Integer, nullable=True, default=21)
    slot_minutes = Column(Integer, nullable=True, default=30)

    # SaaS billing
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=True)
    billable_workstations = Column(Integer, nullable=False, default=1, server_default="1")
    status = Column(
        Enum("active", "suspended", "trial", name="clinic_statuses"),
        default="active",
        nullable=False,
    )
    trial_ends_at = Column(DateTime, nullable=True)
    suspended_at = Column(DateTime, nullable=True)
    suspension_reason = Column(Text, nullable=True)
    payment_failures = Column(Integer, default=0)
    read_only_until = Column(DateTime, nullable=True)
    clinic_type = Column(
        String(32), nullable=False, default="general_medicine", server_default="general_medicine"
    )
    enabled_modules = Column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=_default_enabled_modules,
        server_default="[]",
    )
    clinic_specialties = Column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=_default_clinic_specialties,
        server_default="[]",
    )
    module_overrides = Column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=lambda: {"enabled": [], "disabled": []},
        server_default="{}",
    )

    # Relationships
    users = relationship("User", back_populates="clinic")
    memberships = relationship("ClinicMembership", back_populates="clinic", cascade="all, delete-orphan")
    patients = relationship("Patient", back_populates="clinic")
    consultations = relationship("Consultation", back_populates="clinic")
    workstation_sessions = relationship(
        "ClinicWorkstationSession", back_populates="clinic", cascade="all, delete-orphan"
    )
    plan = relationship("Plan", back_populates="clinics")
    usage = relationship("ClinicUsage", back_populates="clinic")
    limit_overrides = relationship("ClinicLimitOverride", back_populates="clinic")
    invoices = relationship("Invoice", back_populates="clinic")


class ClinicWorkstationSession(Base):
    __tablename__ = "clinic_workstation_sessions"
    __table_args__ = (
        UniqueConstraint("clinic_id", "device_key", name="uq_clinic_workstation_device"),
        Index("ix_workstation_clinic_expiry", "clinic_id", "expires_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_key = Column(String(64), nullable=False)
    session_key = Column(String(64), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    last_seen_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False, index=True)

    clinic = relationship("Clinic", back_populates="workstation_sessions")
    user = relationship("User")
