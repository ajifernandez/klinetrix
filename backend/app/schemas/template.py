from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ClinicalTemplate(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    specialty: Optional[str] = None
    layout_config: Optional[dict[str, Any]] = None
    chief_complaint: Optional[str] = None
    background: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    allergies: Optional[str] = None
    medications: Optional[str] = None
    created_at: datetime
    created_by_id: Optional[int] = None
    clinic_id: Optional[int] = None

    class Config:
        from_attributes = True


class ClinicalTemplateCreate(BaseModel):
    name: str
    description: Optional[str] = None
    specialty: Optional[str] = None
    layout_config: Optional[dict[str, Any]] = None
    chief_complaint: Optional[str] = None
    background: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    allergies: Optional[str] = None
    medications: Optional[str] = None


class ClinicalTemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    specialty: Optional[str] = None
    layout_config: Optional[dict[str, Any]] = None
    chief_complaint: Optional[str] = None
    background: Optional[str] = None
    assessment: Optional[str] = None
    plan: Optional[str] = None
    allergies: Optional[str] = None
    medications: Optional[str] = None


class ClinicalLayoutPreferenceItem(BaseModel):
    key: str = Field(min_length=1, max_length=100)
    visible: bool = True
    width: Literal["full", "half", "third"] = "full"


class ClinicalLayoutPreferencesIn(BaseModel):
    summary_sections: list[ClinicalLayoutPreferenceItem] = Field(
        default_factory=list, max_length=50
    )
    note_fields: list[ClinicalLayoutPreferenceItem] = Field(
        default_factory=list, max_length=100
    )
