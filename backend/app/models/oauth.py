"""Explicitly linked external identities for staff and patient portal accounts."""

from datetime import datetime

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, text

from app.core.encrypted_type import EncryptedString
from app.db.session import Base


class OAuthIdentity(Base):
    __tablename__ = "oauth_identities"
    __table_args__ = (
        UniqueConstraint("provider", "user_id", name="uq_oauth_provider_user"),
        UniqueConstraint("provider", "patient_email_hash", name="uq_oauth_provider_patient"),
        Index(
            "uq_oauth_staff_subject",
            "provider",
            "subject",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
            sqlite_where=text("user_id IS NOT NULL"),
        ),
        Index(
            "uq_oauth_patient_subject",
            "provider",
            "subject",
            unique=True,
            postgresql_where=text("patient_email_hash IS NOT NULL"),
            sqlite_where=text("patient_email_hash IS NOT NULL"),
        ),
        CheckConstraint(
            "(user_id IS NOT NULL AND patient_email_hash IS NULL) OR "
            "(user_id IS NULL AND patient_email_hash IS NOT NULL)",
            name="ck_oauth_identity_owner",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(32), nullable=False, default="google", server_default="google")
    subject = Column(String(255), nullable=False)
    provider_email = Column(EncryptedString, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    patient_email_hash = Column(String(64), nullable=True, index=True)
    linked_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    last_used_at = Column(DateTime, nullable=True)