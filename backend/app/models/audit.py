"""Audit log model for RGPD compliance.

Tracks who accesses which clinical record and when, enabling:
- Audit trail for data protection officers
- Export of access logs per patient (right to information)
- Configurable log retention
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.session import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    # Who performed the action
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    user_email = Column(String, nullable=True)  # Denormalized for when user is deleted

    # What action was performed
    action = Column(String(50), nullable=False, index=True)
    # e.g., "VIEW_RECORD", "EDIT_RECORD", "DELETE_RECORD", "EXPORT_DATA", "VIEW_CONSULTATION"

    # What resource was accessed
    resource_type = Column(String(50), nullable=False)
    # e.g., "ClinicalRecord", "Consultation", "Patient"
    resource_id = Column(Integer, nullable=False, index=True)

    # Which patient data was accessed
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)

    # Multi-tenancy
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True, index=True)
    support_access_session_id = Column(Integer, ForeignKey("impersonation_sessions.id"), nullable=True, index=True)

    # Context
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    details = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    user = relationship("User")
    patient = relationship("Patient")
    clinic = relationship("Clinic")
