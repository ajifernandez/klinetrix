"""Patient consent model for RGPD compliance.

Stores explicit consent with timestamp and version of the consent text,
enabling patients to revoke consent at any time.
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, Boolean
from sqlalchemy.orm import relationship

from app.db.session import Base


class PatientConsent(Base):
    __tablename__ = "patient_consents"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True, index=True)

    # Consent type
    consent_type = Column(
        String(50), nullable=False, default="data_processing"
    )
    # e.g., "data_processing", "video_consultation", "marketing"

    # Version tracking
    version = Column(String(20), nullable=False, default="1.0")
    text_hash = Column(String(64), nullable=True)  # SHA-256 of the consent text shown

    # Status
    is_active = Column(Boolean, default=True, nullable=False)
    consented_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)

    # Context
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    notes = Column(Text, nullable=True)
    signature = Column(Text, nullable=True)  # PNG data URL drawn on screen (optional)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    patient = relationship("Patient")
    clinic = relationship("Clinic")
