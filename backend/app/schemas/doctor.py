from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas.history import ClinicalRecord


class DoctorPatient(BaseModel):
    id: int
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    phone_secondary: Optional[str] = None
    email_delivery_status: str = "unknown"
    email_bounced_at: Optional[datetime] = None
    email_complained_at: Optional[datetime] = None
    email_suppressed_at: Optional[datetime] = None
    email_suppression_reason: Optional[str] = None
    email_is_suppressed: bool = False
    created_at: datetime
    latest_record: Optional[ClinicalRecord] = None
    records_count: int = 0
    latest_record_date: Optional[datetime] = None
    has_data_processing_consent: bool = False

    class Config:
        from_attributes = True
