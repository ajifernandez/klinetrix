from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


TherapyDiscipline = Literal["speech_therapy", "occupational_therapy", "chiropractic"]
EpisodeStatus = Literal["active", "paused", "completed"]
GoalStatus = Literal["active", "achieved", "deferred"]


class TherapyEpisodeCreate(BaseModel):
    discipline: TherapyDiscipline
    title: str = Field(min_length=2, max_length=160)
    started_at: datetime
    referral_reason: str | None = Field(default=None, max_length=5000)

    @field_validator("title", "referral_reason", mode="before")
    @classmethod
    def trim_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class TherapyGoalCreate(BaseModel):
    description: str = Field(min_length=2, max_length=500)
    target_date: datetime | None = None

    @field_validator("description", mode="before")
    @classmethod
    def trim_description(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class TherapyGoalUpdate(BaseModel):
    status: GoalStatus | None = None
    target_date: datetime | None = None

    @model_validator(mode="after")
    def require_update(self) -> "TherapyGoalUpdate":
        if not self.model_fields_set or (
            "status" in self.model_fields_set
            and self.status is None
            and "target_date" not in self.model_fields_set
        ):
            raise ValueError("Debes indicar un cambio para el objetivo.")
        return self


class TherapyEpisodeUpdate(BaseModel):
    status: EpisodeStatus
    ended_at: datetime | None = None


class TherapySessionCreate(BaseModel):
    performed_at: datetime
    duration_minutes: int = Field(ge=5, le=480)
    session_notes: str | None = Field(default=None, max_length=5000)
    home_program: str | None = Field(default=None, max_length=5000)
    goals_addressed: list[int] = Field(default_factory=list, max_length=30)
    consultation_id: int | None = Field(default=None, ge=1)

    @field_validator("session_notes", "home_program", mode="before")
    @classmethod
    def trim_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("goals_addressed")
    @classmethod
    def validate_goals(cls, goals: list[int]) -> list[int]:
        if any(goal_id < 1 for goal_id in goals) or len(goals) != len(set(goals)):
            raise ValueError("Los objetivos vinculados no son válidos.")
        return goals

    @model_validator(mode="after")
    def require_session_content(self) -> "TherapySessionCreate":
        if not (self.session_notes or self.home_program or self.goals_addressed):
            raise ValueError("Registra notas, un programa acordado o los objetivos trabajados.")
        return self


class TherapyGoalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    episode_id: int
    description: str
    status: GoalStatus
    target_date: datetime | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime


class TherapySessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    episode_id: int
    consultation_id: int | None
    performed_at: datetime
    duration_minutes: int
    session_notes: str | None
    home_program: str | None
    goals_addressed: list[int]
    created_by_id: int
    created_at: datetime


class TherapyEpisodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    discipline: TherapyDiscipline
    title: str
    status: EpisodeStatus
    started_at: datetime
    ended_at: datetime | None
    referral_reason: str | None
    created_by_id: int
    created_at: datetime
    goals: list[TherapyGoalRead] = Field(default_factory=list)
    sessions: list[TherapySessionRead] = Field(default_factory=list)