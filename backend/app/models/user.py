from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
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
    password_reset_token = Column(String, nullable=True)
    password_reset_expires = Column(DateTime, nullable=True)
    temporary_password = Column(String, nullable=True)
    temporary_password_expires = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)

    # Multi-tenancy
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    consultations = relationship("Consultation", back_populates="doctor")
    clinic = relationship("Clinic", back_populates="users")


class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(EncryptedString, index=True)
    email = Column(EncryptedString, unique=True, index=True)
    phone = Column(EncryptedString)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Multi-tenancy
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    consultations = relationship("Consultation", back_populates="patient")
    clinical_records = relationship("ClinicalRecord", back_populates="patient")
    clinic = relationship("Clinic", back_populates="patients")
