from datetime import datetime
from enum import Enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.core.encrypted_type import EncryptedText
from app.db.session import Base


class ConsultationStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    WAITING = "waiting"  # Patient in virtual waiting room
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class PaymentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"


class Consultation(Base):
    __tablename__ = "consultations"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    doctor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    # Consultation details
    consultation_type = Column(String, default="in_person")  # in_person, phone, video (internal only)
    specialty = Column(String, nullable=False)
    # public bookings stay PENDING until the patient confirms by email; unconfirmed ones lapse at this time
    verification_expires_at = Column(DateTime, nullable=True)
    reason_for_visit = Column(EncryptedText, nullable=True)
    notes = Column(EncryptedText, nullable=True)

    # Scheduling
    scheduled_at = Column(DateTime, nullable=False)
    duration_minutes = Column(Integer, default=30)
    status = Column(String, default=ConsultationStatus.PENDING)

    # Billing
    service_id = Column(Integer, ForeignKey("clinic_services.id"), nullable=True)
    price = Column(Numeric(10, 2), nullable=True)
    location_id = Column(Integer, ForeignKey("clinic_locations.id"), nullable=True, index=True)
    chair_id = Column(Integer, ForeignKey("dental_chairs.id"), nullable=True, index=True)

    # Reminder bookkeeping (so the scheduler never double-sends)
    whatsapp_last_sent_at = Column(DateTime, nullable=True)  # last manual/bulk WhatsApp sent for this appointment
    whatsapp_last_queued_at = Column(DateTime, nullable=True)
    remind_whatsapp = Column(Boolean, default=False)  # patient marked for WhatsApp reminders (add-on)
    email_reminder_24h_sent_at = Column(DateTime, nullable=True)
    email_reminder_24h_queued_at = Column(DateTime, nullable=True)
    reminder_24h_sent_at = Column(DateTime, nullable=True)
    reminder_24h_queued_at = Column(DateTime, nullable=True)
    reminder_1h_sent_at = Column(DateTime, nullable=True)
    reminder_1h_queued_at = Column(DateTime, nullable=True)

    # Video consultation
    jitsi_room_name = Column(String, nullable=True)
    jitsi_room_url = Column(String, nullable=True)
    video_provider = Column(String(20), nullable=True)
    video_room_name = Column(String(100), nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)

    # Relationships
    patient = relationship("Patient", back_populates="consultations")
    doctor = relationship("User", back_populates="consultations")
    payment = relationship("Payment", back_populates="consultation", uselist=False)
    clinic = relationship("Clinic", back_populates="consultations")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        Index("uq_payments_consultation", "consultation_id", unique=True),
    )

    id = Column(Integer, primary_key=True, index=True)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=False)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=True)

    # Payment details
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String, default="EUR")
    status = Column(String, default=PaymentStatus.PENDING)
    method = Column(String, nullable=True, default="card")  # card | cash | transfer | insurance
    payment_reference = Column(String(100), nullable=True)

    # Stripe integration
    stripe_payment_intent_id = Column(String, nullable=True, unique=True)
    stripe_session_id = Column(String, nullable=True, unique=True)
    stripe_customer_id = Column(String, nullable=True)

    # Refund
    refund_amount = Column(Numeric(10, 2), nullable=True)
    stripe_refund_id = Column(String, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    # Relationships
    consultation = relationship("Consultation", back_populates="payment")
    clinic = relationship("Clinic")
