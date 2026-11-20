"""Clinic model for multi-tenancy support."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.session import Base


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

    # SaaS billing
    plan_id = Column(Integer, ForeignKey("plans.id"), nullable=True)
    status = Column(
        Enum("active", "suspended", "trial", name="clinic_statuses"),
        default="active",
        nullable=False,
    )
    trial_ends_at = Column(DateTime, nullable=True)
    suspended_at = Column(DateTime, nullable=True)
    suspension_reason = Column(Text, nullable=True)
    payment_failures = Column(Integer, default=0)

    # Relationships
    users = relationship("User", back_populates="clinic")
    patients = relationship("Patient", back_populates="clinic")
    consultations = relationship("Consultation", back_populates="clinic")
    plan = relationship("Plan", back_populates="clinics")
    usage = relationship("ClinicUsage", back_populates="clinic")
    limit_overrides = relationship("ClinicLimitOverride", back_populates="clinic")
    invoices = relationship("Invoice", back_populates="clinic")
