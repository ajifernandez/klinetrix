from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import Field, BaseModel, EmailStr


class ConsultationStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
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


class ConsultationType(str, Enum):
    VIDEO = "video"
    PHONE = "phone"
    IN_PERSON = "in_person"
    IN_PERSON_HYPHEN = "in-person"  # legacy alias


# Consultation Schemas
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from decimal import Decimal

class PaymentMethod(str, Enum):
    CARD = "card"
    CASH = "cash"
    TRANSFER = "transfer"
    INSURANCE = "insurance"


class PaymentBase(BaseModel):
    amount: Decimal
    currency: str = "EUR"
    status: str
    method: Optional[PaymentMethod] = None

class PaymentCreate(PaymentBase):
    consultation_id: int

class PaymentUpdate(BaseModel):
    status: Optional[str] = None
    method: Optional[PaymentMethod] = None
    stripe_payment_intent_id: Optional[str] = None
    stripe_session_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    completed_at: Optional[datetime] = None

class Payment(PaymentBase):
    id: int
    consultation_id: int
    method: Optional[PaymentMethod] = None
    stripe_payment_intent_id: Optional[str] = None
    stripe_session_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    refund_amount: Optional[Decimal] = None
    stripe_refund_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class PaymentWithPatient(Payment):
    consultation: Optional['ConsultationWithPatient'] = None

class ConsultationWithPatient(BaseModel):
    id: int
    patient: Optional['PatientBasic'] = None

class PatientBasic(BaseModel):
    id: int
    full_name: Optional[str] = None
    email: str

    class Config:
        from_attributes = True

# Update forward references
PaymentWithPatient.model_rebuild()
ConsultationWithPatient.model_rebuild()
PatientBasic.model_rebuild()

class ConsultationBase(BaseModel):
    consultation_type: ConsultationType = ConsultationType.VIDEO
    specialty: str
    reason_for_visit: Optional[str] = None
    scheduled_at: datetime
    duration_minutes: int = 30


class ConsultationCreate(ConsultationBase):
    patient_id: int
    doctor_id: int


class ConsultationUpdate(BaseModel):
    status: Optional[ConsultationStatus] = None
    notes: Optional[str] = None
    scheduled_at: Optional[datetime] = None


class Consultation(ConsultationBase):
    id: int
    patient_id: int
    doctor_id: int
    status: ConsultationStatus
    jitsi_room_name: Optional[str] = None
    jitsi_room_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class PublicDoctor(BaseModel):
    id: int
    full_name: str
    specialty: Optional[str] = None


# Payment Schemas (duplicate block — kept for backward compatibility)
class PaymentBase2(BaseModel):
    amount: Decimal
    currency: str = "EUR"
    method: Optional[PaymentMethod] = None


class PaymentCreate2(PaymentBase2):
    consultation_id: int


class Payment2(PaymentBase2):
    id: int
    consultation_id: int
    status: PaymentStatus
    method: Optional[PaymentMethod] = None
    stripe_payment_intent_id: Optional[str] = None
    stripe_session_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    refund_amount: Optional[Decimal] = None
    stripe_refund_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# Aliases for backward compatibility
PaymentBase = PaymentBase2
PaymentCreate = PaymentCreate2
Payment = Payment2


# Stripe Checkout Session
class CheckoutSessionCreate(BaseModel):
    consultation_id: int
    success_url: str
    cancel_url: str


class CheckoutSessionResponse(BaseModel):
    session_id: str
    checkout_url: str


class PaymentLinkCreate(BaseModel):
    """Request to create a payment link for a consultation."""
    send_email: bool = True


class PaymentLinkResponse(BaseModel):
    """Response with the generated payment link."""
    payment_link: str
    consultation_id: int
    amount: float
    email_sent: bool = False


# Webhook Events
class WebhookEvent(BaseModel):
    type: str
    data: dict


# Patient Schemas
class PatientBase(BaseModel):
    full_name: str
    email: EmailStr
    phone: Optional[str] = None


class PatientCreate(PatientBase):
    pass


class Patient(PatientBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Doctor Schemas
class DoctorBase(BaseModel):
    full_name: str
    specialty: str
    license_number: str


class Doctor(DoctorBase):
    id: int
    email: EmailStr
    is_active: bool

    class Config:
        from_attributes = True


# Booking Flow Schemas
class BookingRequest(BaseModel):
    doctor_id: int
    patient_data: PatientCreate
    consultation_data: ConsultationCreate
    payment_data: PaymentCreate


class BookingResponse(BaseModel):
    consultation: Consultation
    payment: Payment
    checkout_session: CheckoutSessionResponse


# Availability Schemas
class TimeSlot(BaseModel):
    start_time: datetime
    end_time: datetime
    is_available: bool = True


class DoctorAvailability(BaseModel):
    doctor_id: int
    date: str  # YYYY-MM-DD
    available_slots: List[TimeSlot]


# Consultation with Payment
class ConsultationWithPayment(Consultation):
    payment: Optional[Payment] = None
    patient: Optional[Patient] = None
    doctor: Optional[Doctor] = None


class ConsultationWithPatient(Consultation):
    patient: Patient


class PublicBookingCreate(BaseModel):
    doctor_id: int
    clinic_id: Optional[int] = None
    patient: PatientCreate
    specialty: str
    reason_for_visit: Optional[str] = None
    scheduled_at: datetime
    duration_minutes: int = 30
    accept_privacy: bool = False  # RGPD consent captured at booking (stored with timestamp)


class StaffConsultationCreate(BaseModel):
    patient_id: Optional[int] = None
    patient: Optional[PatientCreate] = None
    doctor_id: Optional[int] = None
    consultation_type: ConsultationType = ConsultationType.IN_PERSON  # video is an add-on
    specialty: str
    reason_for_visit: Optional[str] = None
    scheduled_at: datetime
    duration_minutes: int = 30
    service_id: Optional[int] = None
    price: Optional[Decimal] = None


class PublicConsultation(Consultation):
    """Booking response for anonymous patients: never exposes the Jitsi room (the waiting-room link is the capability)."""
    jitsi_room_name: Optional[str] = Field(None, exclude=True)
    jitsi_room_url: Optional[str] = Field(None, exclude=True)


class PublicBookingResponse(BaseModel):
    consultation: PublicConsultation
    waiting_room_url: Optional[str] = None
    verification_required: bool = False  # public bookings: confirm via the emailed link
    patient_email_sent: bool = False
