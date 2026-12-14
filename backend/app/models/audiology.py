from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, func

from app.core.encrypted_type import EncryptedJSON, EncryptedText
from app.db.session import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AudiologyAssessment(Base):
    """Append-only pure-tone audiology assessment with explicit units and source."""

    __tablename__ = "audiology_assessments"
    __table_args__ = (
        CheckConstraint(
            "test_type IN ('air_conduction', 'bone_conduction')",
            name="ck_audiology_assessments_test_type",
        ),
        CheckConstraint(
            "source IN ('manual', 'document_review')",
            name="ck_audiology_assessments_source",
        ),
        Index(
            "ix_audiology_assessments_clinic_patient_performed_at",
            "clinic_id",
            "patient_id",
            "performed_at",
        ),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    clinical_document_id = Column(
        Integer, ForeignKey("clinical_documents.id"), nullable=True
    )
    performed_at = Column(DateTime(timezone=True), nullable=False)
    test_type = Column(String(24), nullable=False)
    threshold_unit = Column(String(16), nullable=False, default="dB HL", server_default="dB HL")
    thresholds = Column(EncryptedJSON, nullable=False)
    source = Column(String(24), nullable=False)
    provenance = Column(EncryptedText, nullable=False)
    notes = Column(EncryptedText, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True), nullable=False, default=_utc_now, server_default=func.now()
    )