"""Impersonation model for superadmin account emulation.

Allows superadmins to impersonate any user in any clinic for customer success
and debugging purposes. All actions during impersonation are logged in the audit trail.
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Boolean, Text
from sqlalchemy.orm import relationship

from app.db.session import Base


class ImpersonationSession(Base):
    __tablename__ = "impersonation_sessions"

    id = Column(Integer, primary_key=True, index=True)

    # Who is impersonating (the superadmin)
    impersonator_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    impersonator_email = Column(String, nullable=False)  # Denormalized

    # Who is being impersonated
    target_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    target_user_email = Column(String, nullable=False)  # Denormalized
    target_clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True, index=True)

    # Session tracking
    session_token = Column(String(64), unique=True, nullable=False, index=True)
    mode = Column(String(24), nullable=False, default="impersonation", server_default="impersonation")
    expires_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    # Context
    reason = Column(Text, nullable=True)  # Optional reason for impersonation
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)

    started_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    impersonator = relationship("User", foreign_keys=[impersonator_id], backref="impersonation_sessions_as_impersonator")
    target_user = relationship("User", foreign_keys=[target_user_id], backref="impersonation_sessions_as_target")
    clinic = relationship("Clinic")
