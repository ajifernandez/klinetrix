from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel


class ClinicalRecord(BaseModel):
    id: int
    patient_id: int

    chief_complaint: Optional[str] = None
    background: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    allergies: Optional[str] = None
    medications: Optional[str] = None
    custom_fields: Optional[dict[str, Any]] = None

    created_at: datetime
    author_id: Optional[int] = None
    author_name: Optional[str] = None
    amends_id: Optional[int] = None
    amended_by: list[int] = []
    short_hash: Optional[str] = None

    class Config:
        from_attributes = True


class ClinicalRecordCreate(BaseModel):
    amends_id: Optional[int] = None  # set when this note CORRECTS an earlier one
    chief_complaint: Optional[str] = None
    background: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    allergies: Optional[str] = None
    medications: Optional[str] = None
    custom_fields: Optional[dict[str, Any]] = None


class ClinicalRecordUpdate(BaseModel):
    chief_complaint: Optional[str] = None
    background: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    allergies: Optional[str] = None
    medications: Optional[str] = None
