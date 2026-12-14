from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DiagnosticOrderStatus = Literal["requested", "scheduled", "completed", "cancelled"]
DiagnosticResultSource = Literal["manual", "document_review"]


class DiagnosticOrderCreate(BaseModel):
    test_code: str | None = Field(default=None, max_length=64)
    test_name: str = Field(min_length=2, max_length=160)
    indication: str | None = Field(default=None, max_length=5000)

    @field_validator("test_code", "test_name", "indication", mode="before")
    @classmethod
    def trim_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class DiagnosticOrderUpdate(BaseModel):
    status: Literal["scheduled", "cancelled"]
    scheduled_at: datetime | None = None

    @model_validator(mode="after")
    def validate_schedule(self) -> "DiagnosticOrderUpdate":
        if self.status == "scheduled" and self.scheduled_at is None:
            raise ValueError("Indica la fecha de programación de la prueba.")
        if self.status == "cancelled" and self.scheduled_at is not None:
            raise ValueError("Una prueba cancelada no puede conservar una fecha programada.")
        return self


class DiagnosticResultValue(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    value: str = Field(min_length=1, max_length=240)
    unit: str | None = Field(default=None, max_length=40)

    @field_validator("label", "value", "unit", mode="before")
    @classmethod
    def trim_value(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class DiagnosticResultCreate(BaseModel):
    performed_at: datetime
    result_summary: str | None = Field(default=None, max_length=5000)
    structured_values: list[DiagnosticResultValue] = Field(default_factory=list, max_length=100)
    source: DiagnosticResultSource
    provenance: str = Field(min_length=2, max_length=240)
    clinical_document_id: int | None = Field(default=None, ge=1)

    @field_validator("result_summary", "provenance", mode="before")
    @classmethod
    def trim_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_result(self) -> "DiagnosticResultCreate":
        if not (self.result_summary or self.structured_values):
            raise ValueError("Registra un resumen o al menos un resultado estructurado.")
        if self.source == "document_review" and self.clinical_document_id is None:
            raise ValueError("Vincula el informe revisado como procedencia del resultado.")
        return self


class DiagnosticResultRead(DiagnosticResultCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    order_id: int
    created_by_id: int
    created_at: datetime


class DiagnosticOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    test_code: str | None
    test_name: str
    indication: str | None
    status: DiagnosticOrderStatus
    requested_at: datetime
    scheduled_at: datetime | None
    created_by_id: int
    created_at: datetime
    result: DiagnosticResultRead | None = None