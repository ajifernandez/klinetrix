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


class DiagnosticOrder(Base):
    __tablename__ = "diagnostic_orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'scheduled', 'completed', 'cancelled')",
            name="ck_diagnostic_orders_status",
        ),
        Index(
            "ix_diagnostic_orders_clinic_patient_requested_at",
            "clinic_id",
            "patient_id",
            "requested_at",
        ),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    test_code = Column(String(64), nullable=True)
    test_name = Column(EncryptedText, nullable=False)
    indication = Column(EncryptedText, nullable=True)
    status = Column(String(16), nullable=False, default="requested")
    requested_at = Column(DateTime(timezone=True), nullable=False, default=_utc_now)
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True), nullable=False, default=_utc_now, server_default=func.now()
    )


class DiagnosticResult(Base):
    __tablename__ = "diagnostic_results"
    __table_args__ = (
        UniqueConstraint("clinic_id", "order_id", name="uq_diagnostic_results_order"),
        Index("ix_diagnostic_results_clinic_patient_performed_at", "clinic_id", "patient_id", "performed_at"),
        CheckConstraint(
            "source IN ('manual', 'document_review')",
            name="ck_diagnostic_results_source",
        ),
    )

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    order_id = Column(Integer, ForeignKey("diagnostic_orders.id"), nullable=False)
    clinical_document_id = Column(
        Integer, ForeignKey("clinical_documents.id"), nullable=True
    )
    performed_at = Column(DateTime(timezone=True), nullable=False)
    result_summary = Column(EncryptedText, nullable=True)
    structured_values = Column(EncryptedJSON, nullable=False, default=list)
    source = Column(String(24), nullable=False)
    provenance = Column(EncryptedText, nullable=False)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True), nullable=False, default=_utc_now, server_default=func.now()
    )