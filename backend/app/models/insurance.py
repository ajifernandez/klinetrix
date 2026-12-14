"""Legacy patient insurance records retained for historical exports and audits."""
from datetime import datetime

from sqlalchemy import Column, DateTime, Date, ForeignKey, Integer, String, Numeric, Boolean
from sqlalchemy.orm import relationship

from app.db.session import Base


class Insurance(Base):
    __tablename__ = "insurances"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True, index=True)
    provider_id = Column(Integer, ForeignKey("insurance_providers.id"), nullable=True)

    # Insurance details
    provider_name = Column(String(200), nullable=False)  # e.g., "Adeslas", "Sanitas"
    policy_number = Column(String(100), nullable=True)
    group_number = Column(String(100), nullable=True)

    # Coverage
    coverage_percentage = Column(Numeric(5, 2), default=0.0)  # e.g., 70.00 for 70%
    copay_amount = Column(Numeric(10, 2), nullable=True)  # Fixed copay amount

    # Validity
    is_active = Column(Boolean, default=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)

    # Additional info
    notes = Column(String(500), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    patient = relationship("Patient")
    clinic = relationship("Clinic")
