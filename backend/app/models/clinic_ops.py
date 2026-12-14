"""Clinic-side operations: service tariffs, insurers, and patient invoicing."""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.db.session import Base


class ClinicService(Base):
    """Billable service / tariff (e.g. 'Primera consulta', 'Revisión')."""
    __tablename__ = "clinic_services"

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    specialty = Column(String(100), nullable=True)
    price = Column(Numeric(10, 2), nullable=False, default=0)
    tax_pct = Column(Numeric(5, 2), nullable=False, default=0)
    duration_minutes = Column(Integer, default=30)
    # % off the patient's FIRST visit with the clinic (100 = free first consultation)
    first_visit_discount_pct = Column(Numeric(5, 2), nullable=True, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PatientPackage(Base):
    """Prepaid bundle of sessions (bono): sold once (one invoice), consumed one session per invoiced consultation."""
    __tablename__ = "patient_packages"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    service_id = Column(Integer, ForeignKey("clinic_services.id"), nullable=True)  # NULL = valid for any service
    name = Column(String(150), nullable=False)
    total_sessions = Column(Integer, nullable=False)
    used_sessions = Column(Integer, nullable=False, default=0)
    price = Column(Numeric(10, 2), nullable=False, default=0)  # whole bundle
    valid_until = Column(Date, nullable=True)
    invoice_id = Column(Integer, ForeignKey("patient_invoices.id"), nullable=True)
    status = Column(String(12), default="active")  # active | exhausted | expired | cancelled
    created_at = Column(DateTime, default=datetime.utcnow)


class InsuranceProvider(Base):
    """Insurer (aseguradora) the clinic has an agreement with."""
    __tablename__ = "insurance_providers"

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    tax_id = Column(String(30), nullable=True)
    email = Column(String(200), nullable=True)
    phone = Column(String(50), nullable=True)
    address = Column(String(300), nullable=True)
    payment_days = Column(Integer, default=30)
    default_coverage_pct = Column(Numeric(5, 2), default=100)
    notes = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PatientInvoice(Base):
    """Invoice issued BY the clinic to a patient or to an insurer."""
    __tablename__ = "patient_invoices"
    __table_args__ = (
        Index("uq_patient_invoices_clinic_number", "clinic_id", "number", unique=True),
    )

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    number = Column(String(40), nullable=False, index=True)  # F-2026-0001
    issue_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=True)

    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    payer_type = Column(String(10), nullable=False, default="patient")  # patient | insurer
    insurer_id = Column(Integer, ForeignKey("insurance_providers.id"), nullable=True, index=True)

    subtotal = Column(Numeric(10, 2), nullable=False, default=0)
    tax_total = Column(Numeric(10, 2), nullable=False, default=0)
    total = Column(Numeric(10, 2), nullable=False, default=0)
    currency = Column(String(3), default="EUR")

    status = Column(String(12), nullable=False, default="issued")  # issued | paid | cancelled
    paid_at = Column(DateTime, nullable=True)
    payment_method = Column(String(20), nullable=True)  # cash | card | transfer | insurance
    payment_reference = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    # Tamper-evident chain (groundwork for VeriFactu): sha256 over this invoice + the previous record's hash
    record_hash = Column(String(64), nullable=True)
    prev_hash = Column(String(64), nullable=True)
    # Email delivery tracking (Postmark)
    email_status = Column(String(12), default='pending', index=True)  # pending|sent|delivered|bounced|failed
    postmark_message_id = Column(String, nullable=True, index=True)
    email_sent_at = Column(DateTime, nullable=True)
    email_error_detail = Column(String, nullable=True)

    lines = relationship("PatientInvoiceLine", back_populates="invoice", cascade="all, delete-orphan")
    insurance_collections = relationship("InsuranceCollection", back_populates="invoice")
    patient = relationship("Patient")
    insurer = relationship("InsuranceProvider")
    consultation = relationship("Consultation")


class PrivateConsultationRate(Base):
    """Monthly private consultation rate per specialty (used when no insurance covers the visit)."""
    __tablename__ = "private_consultation_rates"

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    month = Column(String(7), nullable=False)  # YYYY-MM
    specialty = Column(String(100), nullable=True)  # NULL = applies to all specialties
    price = Column(Numeric(10, 2), nullable=False, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class PatientInvoiceLine(Base):
    __tablename__ = "patient_invoice_lines"

    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("patient_invoices.id"), nullable=False, index=True)
    description = Column(String(300), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False, default=1)
    unit_price = Column(Numeric(10, 2), nullable=False, default=0)
    tax_pct = Column(Numeric(5, 2), nullable=False, default=0)

    invoice = relationship("PatientInvoice", back_populates="lines")


class InsuranceCollection(Base):
    """Manual record of money received from an insurer for specific consultations.

    Insurers pay in batches by day, sometimes weeks or months after the consultation.
    This model tracks which consultations were actually paid, on what date, and for
    how much (which may differ from the invoiced amount).
    """
    __tablename__ = "insurance_collections"

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    insurer_id = Column(Integer, ForeignKey("insurance_providers.id"), nullable=True, index=True)
    invoice_id = Column(Integer, ForeignKey("patient_invoices.id"), nullable=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=False, index=True)

    # The date the insurer actually paid (not the consultation date)
    collection_date = Column(Date, nullable=False)
    # Amount actually received from the insurer (may differ from invoiced amount)
    amount = Column(Numeric(10, 2), nullable=False)
    # Reference number from the insurer (batch ID, payment reference, etc.)
    reference = Column(String(100), nullable=True)
    # Notes about this collection
    notes = Column(Text, nullable=True)

    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    consultation = relationship("Consultation")
    insurer = relationship("InsuranceProvider")
    invoice = relationship("PatientInvoice", back_populates="insurance_collections")


class CashRegisterClose(Base):
    """Immutable daily reconciliation of cash received at the clinic."""
    __tablename__ = "cash_register_closes"
    __table_args__ = (UniqueConstraint("clinic_id", "business_date", name="uq_cash_register_close_day"),)

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    business_date = Column(Date, nullable=False, index=True)
    opening_balance = Column(Numeric(10, 2), nullable=False, default=0)
    cash_received = Column(Numeric(10, 2), nullable=False, default=0)
    withdrawals = Column(Numeric(10, 2), nullable=False, default=0)
    expected_balance = Column(Numeric(10, 2), nullable=False, default=0)
    counted_balance = Column(Numeric(10, 2), nullable=False, default=0)
    difference = Column(Numeric(10, 2), nullable=False, default=0)
    notes = Column(Text, nullable=True)
    closed_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
