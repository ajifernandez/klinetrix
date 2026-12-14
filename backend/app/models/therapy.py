from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)

from app.core.encrypted_type import EncryptedJSON, EncryptedText
from app.db.session import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TherapyEpisode(Base):
    __tablename__ = "therapy_episodes"
    __table_args__ = (
        CheckConstraint(
            "discipline IN ('speech_therapy', 'occupational_therapy', 'chiropractic')",
            name="ck_therapy_episodes_discipline",
        ),
        CheckConstraint(
            "status IN ('active', 'paused', 'completed')",
            name="ck_therapy_episodes_status",
        ),
        Index("ix_therapy_episodes_clinic_patient_started_at", "clinic_id", "patient_id", "started_at"),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    discipline = Column(String(32), nullable=False)
    title = Column(String(160), nullable=False)
    status = Column(String(16), nullable=False, default="active")
    started_at = Column(DateTime(timezone=True), nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    referral_reason = Column(EncryptedText, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True), nullable=False, default=_utc_now, server_default=func.now()
    )


class TherapyGoal(Base):
    __tablename__ = "therapy_goals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'achieved', 'deferred')",
            name="ck_therapy_goals_status",
        ),
        Index("ix_therapy_goals_clinic_episode", "clinic_id", "episode_id"),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    episode_id = Column(Integer, ForeignKey("therapy_episodes.id"), nullable=False)
    description = Column(EncryptedText, nullable=False)
    status = Column(String(16), nullable=False, default="active")
    target_date = Column(DateTime(timezone=True), nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True), nullable=False, default=_utc_now, server_default=func.now()
    )
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )


class TherapySession(Base):
    __tablename__ = "therapy_sessions"
    __table_args__ = (
        CheckConstraint(
            "duration_minutes >= 5 AND duration_minutes <= 480",
            name="ck_therapy_sessions_duration",
        ),
        UniqueConstraint(
            "clinic_id", "consultation_id", name="uq_therapy_sessions_consultation"
        ),
        Index("ix_therapy_sessions_clinic_episode_performed_at", "clinic_id", "episode_id", "performed_at"),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    episode_id = Column(Integer, ForeignKey("therapy_episodes.id"), nullable=False)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True)
    performed_at = Column(DateTime(timezone=True), nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    session_notes = Column(EncryptedText, nullable=True)
    home_program = Column(EncryptedText, nullable=True)
    goals_addressed = Column(EncryptedJSON, nullable=False, default=list)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True), nullable=False, default=_utc_now, server_default=func.now()
    )