"""Prescription model for electronic recipes.

Allows doctors to generate prescriptions during consultations with
medication details, dosage, and duration.
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Date, ForeignKey, Integer, String, Text, Float
from sqlalchemy.orm import relationship

from app.core.encrypted_type import EncryptedText
from app.db.session import Base


class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(Integer, primary_key=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    doctor_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True, index=True)

    # Prescription details
    diagnosis = Column(EncryptedText, nullable=True)
    notes = Column(EncryptedText, nullable=True)
    prescription_date = Column(Date, default=datetime.utcnow)

    # PDF generation
    pdf_url = Column(String, nullable=True)
    generated = Column(Integer, default=0)  # Number of times PDF was generated

    # Status
    status = Column(String(20), default="active")  # active, cancelled

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    items = relationship("PrescriptionItem", back_populates="prescription", cascade="all, delete-orphan")
    patient = relationship("Patient")
    doctor = relationship("User")
    consultation = relationship("Consultation")
    clinic = relationship("Clinic")


class PrescriptionItem(Base):
    __tablename__ = "prescription_items"

    id = Column(Integer, primary_key=True, index=True)
    prescription_id = Column(Integer, ForeignKey("prescriptions.id"), nullable=False, index=True)

    # Medication details
    medication_name = Column(EncryptedText, nullable=False)
    dosage = Column(EncryptedText, nullable=False)  # e.g., "500mg"
    frequency = Column(EncryptedText, nullable=False)  # e.g., "3 veces al día"
    duration = Column(EncryptedText, nullable=True)  # e.g., "7 días"
    route = Column(EncryptedText, nullable=True)  # e.g., "oral", "topical"
    instructions = Column(EncryptedText, nullable=True)  # Additional instructions

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    prescription = relationship("Prescription", back_populates="items")
