from pydantic import BaseModel, field_serializer
from datetime import datetime
from typing import Optional
from decimal import Decimal


class PaymentBase(BaseModel):
    amount: Decimal
    currency: str = "EUR"
    status: str

    @field_serializer('amount')
    def serialize_amount(self, value: Decimal, _info) -> float:
        """Serialize Decimal as float for JSON compatibility."""
        return float(value)


class PaymentCreate(PaymentBase):
    consultation_id: int


class PaymentUpdate(BaseModel):
    status: Optional[str] = None
    stripe_payment_intent_id: Optional[str] = None
    stripe_session_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    completed_at: Optional[datetime] = None


class Payment(PaymentBase):
    id: int
    consultation_id: int
    stripe_payment_intent_id: Optional[str] = None
    stripe_session_id: Optional[str] = None
    stripe_customer_id: Optional[str] = None
    refund_amount: Optional[Decimal] = None
    stripe_refund_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    @field_serializer('refund_amount')
    def serialize_refund_amount(self, value: Optional[Decimal], _info) -> Optional[float]:
        """Serialize Decimal as float for JSON compatibility."""
        return float(value) if value is not None else None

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
