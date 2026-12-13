from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import relationship

from app.core.encrypted_type import EncryptedJSON, EncryptedText
from app.db.session import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TanitaMeasurement(Base):
    __tablename__ = "tanita_measurements"
    __table_args__ = (
        CheckConstraint(
            "source IN ('csv', 'manual')",
            name="ck_tanita_measurements_source",
        ),
        Index(
            "ix_tanita_measurements_clinic_patient_measured_at",
            "clinic_id",
            "patient_id",
            "measured_at",
        ),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    measured_at = Column(DateTime(timezone=True), nullable=False)
    source = Column(String(10), nullable=False, default="manual")
    metrics = Column(EncryptedJSON, nullable=False, default=dict)
    segmental_metrics = Column(EncryptedJSON, nullable=False, default=dict)
    source_row_number = Column(Integer, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
    )
    corrected_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    corrected_at = Column(DateTime(timezone=True), nullable=True)
    correction_reason = Column(EncryptedText, nullable=True)

    clinic = relationship("Clinic")
    patient = relationship("Patient")
    created_by = relationship("User", foreign_keys=[created_by_id])
    corrected_by = relationship("User", foreign_keys=[corrected_by_id])