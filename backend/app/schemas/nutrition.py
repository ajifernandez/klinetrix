from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class NutritionAssessmentCreate(BaseModel):
    assessment_type: Literal["initial", "follow_up"]
    recorded_at: datetime
    dietary_pattern: str | None = Field(default=None, max_length=5000)
    goals: list[str] = Field(default_factory=list)
    professional_notes: str | None = Field(default=None, max_length=5000)
    tanita_measurement_id: int | None = Field(default=None, ge=1)

    @field_validator("dietary_pattern", "professional_notes", mode="before")
    @classmethod
    def normalize_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("goals")
    @classmethod
    def validate_goals(cls, goals: list[str]) -> list[str]:
        normalized = [goal.strip() for goal in goals]
        if len(normalized) > 20:
            raise ValueError("No se pueden registrar más de 20 objetivos.")
        if any(not goal or len(goal) > 240 for goal in normalized):
            raise ValueError("Cada objetivo debe tener entre 1 y 240 caracteres.")
        if len(normalized) != len(set(normalized)):
            raise ValueError("No se pueden repetir objetivos.")
        return normalized

    @model_validator(mode="after")
    def require_assessment_content(self) -> "NutritionAssessmentCreate":
        if not (
            self.dietary_pattern
            or self.goals
            or self.professional_notes
            or self.tanita_measurement_id
        ):
            raise ValueError("Registra una valoración, un objetivo, una nota o una medición Tanita.")
        return self


class NutritionAssessmentRead(NutritionAssessmentCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    created_by_id: int
    created_at: datetime