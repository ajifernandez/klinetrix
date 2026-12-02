from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, UniqueConstraint

from app.db.session import Base


class ClinicalLayoutPreference(Base):
    __tablename__ = "clinical_layout_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", "clinic_id", name="uq_clinical_layout_user_clinic"),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    clinic_id = Column(
        Integer,
        ForeignKey("clinics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    preferences = Column(JSON, nullable=False)
    updated_at = Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )
