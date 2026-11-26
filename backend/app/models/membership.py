"""Per-clinic identities, permissions and invitations for staff accounts."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint, event, false
from sqlalchemy.orm import relationship

from app.db.session import Base
from app.models.user import User


class ClinicMembership(Base):
    __tablename__ = "clinic_memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "clinic_id", name="uq_clinic_membership_user_clinic"),
        Index("ix_clinic_membership_clinic_status", "clinic_id", "status"),
        Index("ix_clinic_membership_user_status", "user_id", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    clinic_id = Column(Integer, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(32), nullable=False, default="specialist")
    status = Column(String(16), nullable=False, default="active", server_default="active")
    is_medical_professional = Column(Boolean, nullable=False, default=False, server_default=false())
    commission_pct = Column(Numeric(5, 2), nullable=True, default=0)
    ical_token = Column(String, nullable=True, unique=True, index=True)
    invited_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", foreign_keys=[user_id], back_populates="memberships")
    clinic = relationship("Clinic", back_populates="memberships")


class ClinicInvitation(Base):
    __tablename__ = "clinic_invitations"
    __table_args__ = (
        Index("ix_clinic_invitation_clinic_email_status", "clinic_id", "email", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False)
    email = Column(String(320), nullable=False, index=True)
    role = Column(String(32), nullable=False)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    status = Column(String(16), nullable=False, default="pending", server_default="pending")
    invited_by_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    accepted_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    accepted_at = Column(DateTime, nullable=True)


def _create_initial_membership(mapper, connection, user) -> None:
    """Keep legacy user creation paths compatible while they create memberships."""
    if not user.clinic_id or user.is_superuser:
        return
    connection.execute(
        ClinicMembership.__table__.insert().values(
            user_id=user.id,
            clinic_id=user.clinic_id,
            role=user.role or "specialist",
            status="active",
            is_medical_professional=bool(user.is_medical_professional) or user.role in {"specialist", "medical_admin"},
            commission_pct=user.commission_pct,
            ical_token=user.ical_token,
            created_at=user.created_at or datetime.utcnow(),
            updated_at=user.updated_at or datetime.utcnow(),
        )
    )


event.listen(User, "after_insert", _create_initial_membership)