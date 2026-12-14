from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


FrequencyHz = Literal[125, 250, 500, 1000, 2000, 4000, 8000]
AudiologyTestType = Literal["air_conduction", "bone_conduction"]
AudiologySource = Literal["manual", "document_review"]


class AudiologyThreshold(BaseModel):
    frequency_hz: FrequencyHz
    left_db_hl: float | None = Field(default=None, ge=-10, le=120)
    right_db_hl: float | None = Field(default=None, ge=-10, le=120)

    @model_validator(mode="after")
    def require_ear_value(self) -> "AudiologyThreshold":
        if self.left_db_hl is None and self.right_db_hl is None:
            raise ValueError("Registra un valor para al menos un oído en cada frecuencia.")
        return self


class AudiologyAssessmentCreate(BaseModel):
    performed_at: datetime
    test_type: AudiologyTestType
    thresholds: list[AudiologyThreshold] = Field(min_length=1, max_length=7)
    source: AudiologySource
    provenance: str = Field(min_length=2, max_length=240)
    notes: str | None = Field(default=None, max_length=5000)
    clinical_document_id: int | None = Field(default=None, ge=1)

    @field_validator("provenance", "notes", mode="before")
    @classmethod
    def trim_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("thresholds")
    @classmethod
    def validate_frequencies(cls, thresholds: list[AudiologyThreshold]) -> list[AudiologyThreshold]:
        frequencies = [threshold.frequency_hz for threshold in thresholds]
        if len(frequencies) != len(set(frequencies)):
            raise ValueError("No se puede repetir la misma frecuencia en una valoración.")
        return sorted(thresholds, key=lambda threshold: threshold.frequency_hz)

    @model_validator(mode="after")
    def validate_provenance(self) -> "AudiologyAssessmentCreate":
        if self.source == "document_review" and self.clinical_document_id is None:
            raise ValueError("Vincula el informe clínico revisado como procedencia.")
        return self


class AudiologyAssessmentRead(AudiologyAssessmentCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    threshold_unit: str
    created_by_id: int
    created_at: datetime