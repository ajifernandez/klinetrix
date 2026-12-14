from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, func

from app.core.encrypted_type import EncryptedJSON, EncryptedText
from app.db.session import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NutritionAssessment(Base):
    """Append-only nutrition assessment or follow-up linked to one patient."""

    __tablename__ = "nutrition_assessments"
    __table_args__ = (
        CheckConstraint(
            "assessment_type IN ('initial', 'follow_up')",
            name="ck_nutrition_assessments_type",
        ),
        Index(
            "ix_nutrition_assessments_clinic_patient_recorded_at",
            "clinic_id",
            "patient_id",
            "recorded_at",
        ),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    tanita_measurement_id = Column(
        Integer, ForeignKey("tanita_measurements.id"), nullable=True
    )
    assessment_type = Column(String(16), nullable=False)
    recorded_at = Column(DateTime(timezone=True), nullable=False)
    dietary_pattern = Column(EncryptedText, nullable=True)
    goals = Column(EncryptedJSON, nullable=False, default=list)
    professional_notes = Column(EncryptedText, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True), nullable=False, default=_utc_now, server_default=func.now()
    )