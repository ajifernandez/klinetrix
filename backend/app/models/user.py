from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, event
from sqlalchemy.orm import relationship

from app.core.encrypted_type import EncryptedString
from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    is_active = Column(Boolean, default=True)
    email_verified = Column(Boolean, nullable=False, default=True, server_default="true")
    email_verification_token = Column(String(64), nullable=True)
    email_verification_expires = Column(DateTime, nullable=True)
    is_superuser = Column(Boolean, default=False)
    is_medical_professional = Column(Boolean, default=False)
    role = Column(String, default="specialist")
    full_name = Column(String)
    license_number = Column(String, unique=True, nullable=True)
    specialty = Column(String, nullable=True)
    is_first_login = Column(Boolean, default=True)
    is_demo = Column(Boolean, default=False)  # demo/test accounts with visible password
    preferred_language = Column(String(2), nullable=False, default="es", server_default="es")
    password_reset_token = Column(String, nullable=True)
    password_reset_expires = Column(DateTime, nullable=True)
    temporary_password = Column(String, nullable=True)
    temporary_password_expires = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)
    # % of each collected fee that the clinic pays this professional (settlements)
    commission_pct = Column(Numeric(5, 2), nullable=True, default=0)
    # fiscal data for self-invoices (autofacturas)
    tax_id = Column(String, nullable=True)
    address = Column(String, nullable=True)
    irpf_pct = Column(Numeric(5, 2), nullable=True)

    # Multi-tenancy
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    consultations = relationship("Consultation", back_populates="doctor")
    clinic = relationship("Clinic", back_populates="users")
    memberships = relationship(
        "ClinicMembership",
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="ClinicMembership.user_id",
    )


class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(EncryptedString, index=True)
    email = Column(EncryptedString, unique=True, index=True)
    phone = Column(EncryptedString)
    phone_secondary = Column(EncryptedString, nullable=True)
    preferred_language = Column(String(2), nullable=False, default="es", server_default="es")
    email_delivery_status = Column(String(20), nullable=False, default="unknown", server_default="unknown")
    email_last_delivered_at = Column(DateTime, nullable=True)
    email_bounced_at = Column(DateTime, nullable=True)
    email_bounce_type = Column(String(48), nullable=True)
    email_complained_at = Column(DateTime, nullable=True)
    email_suppressed_at = Column(DateTime, nullable=True)
    email_suppression_reason = Column(String(32), nullable=True)
    email_suppression_email_hash = Column(String(64), nullable=True, index=True)
    tax_id = Column(EncryptedString, nullable=True)
    address = Column(EncryptedString, nullable=True)
    # Blind index: Fernet is non-deterministic, so lookups by email use this HMAC instead.
    email_hash = Column(String(64), index=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Multi-tenancy
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    consultations = relationship("Consultation", back_populates="patient")
    clinical_records = relationship("ClinicalRecord", back_populates="patient")
    clinic = relationship("Clinic", back_populates="patients")

    @property
    def email_is_suppressed(self) -> bool:
        return bool(
            self.email_hash
            and self.email_suppression_email_hash
            and self.email_hash == self.email_suppression_email_hash
        )


def _set_email_hash(mapper, connection, target):
    from app.core.security import blind_index

    new_email_hash = blind_index(target.email) if target.email else None
    if target.email_hash and target.email_hash != new_email_hash:
        target.email_delivery_status = "unknown"
        target.email_last_delivered_at = None
        target.email_bounced_at = None
        target.email_bounce_type = None
        target.email_complained_at = None
        target.email_suppressed_at = None
        target.email_suppression_reason = None
        target.email_suppression_email_hash = None
    target.email_hash = new_email_hash


event.listen(Patient, "before_insert", _set_email_hash)
event.listen(Patient, "before_update", _set_email_hash)
