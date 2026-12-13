"""Tenant-scoped dental resources and clinical/treatment history."""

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
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.core.encrypted_type import EncryptedJSON, EncryptedText
from app.db.session import Base


class ClinicLocation(Base):
    __tablename__ = "clinic_locations"
    __table_args__ = (UniqueConstraint("clinic_id", "name", name="uq_clinic_location_name"),)

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    address = Column(String(300), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    clinic = relationship("Clinic")
    chairs = relationship("DentalChair", back_populates="location")


class DentalChair(Base):
    __tablename__ = "dental_chairs"
    __table_args__ = (
        UniqueConstraint("clinic_id", "location_id", "name", name="uq_dental_chair_location_name"),
        Index("ix_dental_chairs_clinic_location", "clinic_id", "location_id"),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    location_id = Column(Integer, ForeignKey("clinic_locations.id"), nullable=False)
    name = Column(String(100), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    clinic = relationship("Clinic")
    location = relationship("ClinicLocation", back_populates="chairs")


class DentalChartRevision(Base):
    __tablename__ = "dental_chart_revisions"
    __table_args__ = (Index("ix_dental_chart_patient_created", "clinic_id", "patient_id", "created_at"),)

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    odontogram = Column(EncryptedJSON, nullable=False, default=dict)
    periodontogram = Column(EncryptedJSON, nullable=False, default=dict)
    note = Column(EncryptedText, nullable=True)
    recorded_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    clinic = relationship("Clinic")
    patient = relationship("Patient")
    recorded_by = relationship("User")


class DentalTreatmentCatalog(Base):
    __tablename__ = "dental_treatment_catalog"
    __table_args__ = (
        UniqueConstraint("clinic_id", "code", name="uq_dental_catalog_clinic_code"),
        Index("ix_dental_catalog_clinic_active", "clinic_id", "is_active"),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    code = Column(String(40), nullable=False)
    name = Column(String(180), nullable=False)
    specialty = Column(String(100), nullable=False, default="Odontología")
    price = Column(Numeric(10, 2), nullable=False, default=0)
    tax_pct = Column(Numeric(5, 2), nullable=False, default=0)
    duration_minutes = Column(Integer, nullable=False, default=30)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    clinic = relationship("Clinic")


class DentalTreatmentPlan(Base):
    __tablename__ = "dental_treatment_plans"
    __table_args__ = (Index("ix_dental_plan_patient_status", "clinic_id", "patient_id", "status"),)

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    title = Column(String(180), nullable=False)
    status = Column(String(12), nullable=False, default="draft")
    notes = Column(EncryptedText, nullable=True)
    acceptance_signature = Column(EncryptedText, nullable=True)
    accepted_at = Column(DateTime, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow, server_default=func.now())

    clinic = relationship("Clinic")
    patient = relationship("Patient")
    created_by = relationship("User")
    phases = relationship("DentalTreatmentPhase", back_populates="plan", cascade="all, delete-orphan", order_by="DentalTreatmentPhase.position")
    installments = relationship("DentalInstallment", back_populates="plan", order_by="DentalInstallment.due_date")


class DentalTreatmentPhase(Base):
    __tablename__ = "dental_treatment_phases"
    __table_args__ = (UniqueConstraint("plan_id", "position", name="uq_dental_phase_position"),)

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("dental_treatment_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    position = Column(Integer, nullable=False, default=0)

    clinic = relationship("Clinic")
    plan = relationship("DentalTreatmentPlan", back_populates="phases")
    items = relationship("DentalTreatmentItem", back_populates="phase", cascade="all, delete-orphan")


class DentalTreatmentItem(Base):
    __tablename__ = "dental_treatment_items"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    phase_id = Column(Integer, ForeignKey("dental_treatment_phases.id", ondelete="CASCADE"), nullable=False, index=True)
    catalog_item_id = Column(Integer, ForeignKey("dental_treatment_catalog.id"), nullable=True)
    tooth_number = Column(EncryptedText, nullable=True)
    surface = Column(EncryptedText, nullable=True)
    name = Column(EncryptedText, nullable=False)
    notes = Column(EncryptedText, nullable=True)
    quantity = Column(Numeric(8, 2), nullable=False, default=1)
    unit_price = Column(Numeric(10, 2), nullable=False, default=0)
    tax_pct = Column(Numeric(5, 2), nullable=False, default=0)

    clinic = relationship("Clinic")
    phase = relationship("DentalTreatmentPhase", back_populates="items")
    catalog_item = relationship("DentalTreatmentCatalog")


class DentalInstallment(Base):
    __tablename__ = "dental_installments"
    __table_args__ = (
        Index("ix_dental_installment_plan_status", "clinic_id", "plan_id", "status"),
        UniqueConstraint("invoice_id", name="uq_dental_installment_invoice"),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    plan_id = Column(Integer, ForeignKey("dental_treatment_plans.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    invoice_id = Column(Integer, ForeignKey("patient_invoices.id"), nullable=True)
    amount = Column(Numeric(10, 2), nullable=False)
    due_date = Column(Date, nullable=False)
    paid_at = Column(DateTime, nullable=True)
    payment_method = Column(String(20), nullable=True)
    status = Column(String(12), nullable=False, default="scheduled")
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default=func.now())

    clinic = relationship("Clinic")
    plan = relationship("DentalTreatmentPlan", back_populates="installments")
    patient = relationship("Patient")
    invoice = relationship("PatientInvoice")
    created_by = relationship("User")