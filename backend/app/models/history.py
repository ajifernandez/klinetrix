from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from app.core.encrypted_type import EncryptedJSON, EncryptedText
from app.db.session import Base


class ClinicalRecord(Base):
    __tablename__ = "clinical_records"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    chief_complaint = Column(EncryptedText, nullable=True)
    background = Column(EncryptedText, nullable=True)
    assessment = Column(EncryptedText, nullable=True)
    plan = Column(EncryptedText, nullable=True)
    allergies = Column(EncryptedText, nullable=True)
    medications = Column(EncryptedText, nullable=True)

    # Custom fields defined by specialty layout profiles (e.g., {"dermatological_exam": "...", "pain_scale": "7"})
    custom_fields = Column(EncryptedJSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Clinical notes are append-only: who wrote it, which note it corrects, and a tamper-evident hash chain per patient
    author_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)  # NULL = written before authorship was recorded
    amends_id = Column(Integer, ForeignKey("clinical_records.id"), nullable=True, index=True)
    record_hash = Column(String(64), nullable=True)
    prev_hash = Column(String(64), nullable=True)

    patient = relationship("Patient", back_populates="clinical_records")
    clinic = relationship("Clinic")
    author = relationship("User", foreign_keys=[author_id])

    @property
    def author_name(self):
        return self.author.full_name if self.author else None

    @property
    def short_hash(self):
        return (self.record_hash or "")[:12] or None
