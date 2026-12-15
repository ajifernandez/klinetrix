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
    ical_token = Column(String, nullable=True, index=True)  # secret URL token for the calendar feed (add-on calendar_sync)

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


def _set_email_hash(mapper, connection, target):
    from app.core.security import blind_index

    target.email_hash = blind_index(target.email)


event.listen(Patient, "before_insert", _set_email_hash)
event.listen(Patient, "before_update", _set_email_hash)
