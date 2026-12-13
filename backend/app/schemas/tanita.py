from datetime import datetime
from math import isfinite
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


TANITA_METRIC_CATALOG = {
    "weight": {
        "label": "Peso",
        "unit": "kg",
        "kind": "number",
        "aliases": ("weight", "body weight", "peso", "peso corporal"),
    },
    "body_fat_pct": {
        "label": "% Grasa",
        "unit": "%",
        "kind": "number",
        "aliases": (
            "body fat %",
            "body fat",
            "fat %",
            "% grasa",
            "grasa corporal",
            "grasa corporal %",
            "body fat percentage",
        ),
    },
    "muscle_mass": {
        "label": "Masa muscular",
        "unit": "kg",
        "kind": "number",
        "aliases": ("muscle mass", "masa muscular", "masa muscular total"),
    },
    "metabolic_age": {
        "label": "Edad metabólica",
        "unit": "años",
        "kind": "number",
        "aliases": ("metabolic age", "edad metabolica", "body age", "met age"),
    },
    "bmi": {
        "label": "IMC",
        "unit": "",
        "kind": "number",
        "aliases": ("bmi", "imc", "body mass index", "indice de masa corporal"),
    },
    "total_body_water_pct": {
        "label": "% Agua corporal",
        "unit": "%",
        "kind": "number",
        "aliases": (
            "total body water %",
            "body water %",
            "agua corporal total",
            "% agua corporal",
            "agua corporal",
        ),
    },
    "visceral_fat": {
        "label": "Grasa visceral",
        "unit": "nivel",
        "kind": "number",
        "aliases": (
            "visceral fat",
            "grasa visceral",
            "visceral fat rating",
            "visceral fat level",
        ),
    },
    "bone_mass": {
        "label": "Masa ósea",
        "unit": "kg",
        "kind": "number",
        "aliases": ("bone mass", "masa osea", "masa ósea"),
    },
    "bmr": {
        "label": "BMR",
        "unit": "kcal",
        "kind": "number",
        "aliases": ("bmr", "basal metabolic rate", "tasa metabolica basal", "tmb"),
    },
    "daily_calorie_intake": {
        "label": "Ingesta calórica",
        "unit": "kcal",
        "kind": "number",
        "aliases": (
            "daily calorie intake",
            "daily caloric intake",
            "ingesta calorica diaria",
            "recommended calorie intake",
            "ingesta calorica",
        ),
    },
    "physique_rating": {
        "label": "Clasificación física",
        "unit": "",
        "kind": "text",
        "aliases": (
            "physique rating",
            "clasificacion fisica",
            "classificacion fisica",
            "body type",
            "physique",
        ),
    },
    "abdominal_circumference": {
        "label": "Perímetro abdominal",
        "unit": "cm",
        "kind": "number",
        "aliases": (
            "abdominal circumference",
            "perimetro abdominal",
            "waist circumference",
            "circunferencia abdominal",
            "cintura",
        ),
    },
}

_SEGMENT_PARTS = (
    ("arm", "Brazo", ("left", "right")),
    ("leg", "Pierna", ("left", "right")),
    ("trunk", "Tronco", ("center",)),
)
_SEGMENT_SIDES = {"left": "izquierdo", "right": "derecho", "center": "central"}
TANITA_SEGMENTAL_CATALOG = {
    f"{family}_{part}_{side}": {
        "label": f"{family_label} · {part_label} {_SEGMENT_SIDES[side]}",
        "unit": None,
    }
    for family, family_label in (("muscle", "Masa muscular"), ("fat", "Grasa"))
    for part, part_label, sides in _SEGMENT_PARTS
    for side in sides
}
TANITA_SEGMENTAL_METRICS = frozenset(TANITA_SEGMENTAL_CATALOG)


def _validated_metric_values(
    values: dict[str, Any], *, allow_empty: bool = False
) -> dict[str, float | str]:
    unknown = set(values) - set(TANITA_METRIC_CATALOG)
    if unknown:
        raise ValueError(f"Métricas Tanita no reconocidas: {', '.join(sorted(unknown))}")
    if not values and not allow_empty:
        raise ValueError("Debe incluirse al menos una métrica Tanita.")

    validated: dict[str, float | str] = {}
    for key, value in values.items():
        if key == "physique_rating":
            text = str(value).strip()
            if not text:
                raise ValueError("La clasificación física no puede estar vacía.")
            validated[key] = text
            continue
        if isinstance(value, bool):
            raise ValueError(f"La métrica {key} debe ser numérica.")
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"La métrica {key} debe ser numérica.") from exc
        if not isfinite(number):
            raise ValueError(f"La métrica {key} debe ser un número finito.")
        validated[key] = number
    return validated


def _validated_segmental_values(values: dict[str, Any]) -> dict[str, float]:
    unknown = set(values) - TANITA_SEGMENTAL_METRICS
    if unknown:
        raise ValueError(f"Métricas segmentales no reconocidas: {', '.join(sorted(unknown))}")
    validated: dict[str, float] = {}
    for key, value in values.items():
        if isinstance(value, bool):
            raise ValueError(f"La métrica segmental {key} debe ser numérica.")
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"La métrica segmental {key} debe ser numérica.") from exc
        if not isfinite(number):
            raise ValueError(f"La métrica segmental {key} debe ser un número finito.")
        validated[key] = number
    return validated


class TanitaMeasurementValues(BaseModel):
    measured_at: datetime
    metrics: dict[str, Any]
    segmental_metrics: dict[str, Any] = Field(default_factory=dict)

    @field_validator("metrics")
    @classmethod
    def validate_metrics(cls, value: dict[str, Any]) -> dict[str, float | str]:
        return _validated_metric_values(value, allow_empty=True)

    @field_validator("segmental_metrics")
    @classmethod
    def validate_segmental_metrics(cls, value: dict[str, Any]) -> dict[str, float]:
        return _validated_segmental_values(value)

    @model_validator(mode="after")
    def validate_measurement_has_values(self) -> "TanitaMeasurementValues":
        if not self.metrics and not self.segmental_metrics:
            raise ValueError("Debe incluirse al menos una métrica Tanita.")
        return self


class TanitaMeasurementCreate(TanitaMeasurementValues):
    source: Literal["manual"] = "manual"


class TanitaMeasurementUpdate(BaseModel):
    measured_at: datetime | None = None
    metrics: dict[str, Any] | None = None
    segmental_metrics: dict[str, Any] | None = None
    correction_reason: str = Field(min_length=1, max_length=500)

    @field_validator("correction_reason", mode="before")
    @classmethod
    def normalize_correction_reason(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value

    @field_validator("metrics")
    @classmethod
    def validate_metrics(
        cls, value: dict[str, Any] | None
    ) -> dict[str, float | str] | None:
        return None if value is None else _validated_metric_values(value, allow_empty=True)

    @field_validator("segmental_metrics")
    @classmethod
    def validate_segmental_metrics(
        cls, value: dict[str, Any] | None
    ) -> dict[str, float] | None:
        return None if value is None else _validated_segmental_values(value)

    @model_validator(mode="after")
    def validate_has_changes(self) -> "TanitaMeasurementUpdate":
        if self.measured_at is None and self.metrics is None and self.segmental_metrics is None:
            raise ValueError("Debe indicarse al menos un campo para corregir.")
        return self


class TanitaMeasurementRead(TanitaMeasurementValues):
    model_config = ConfigDict(from_attributes=True)

    id: int
    clinic_id: int
    patient_id: int
    source: Literal["csv", "manual"]
    source_row_number: int | None = None
    created_by_id: int
    created_at: datetime
    updated_at: datetime
    corrected_by_id: int | None = None
    corrected_at: datetime | None = None


class TanitaImportPreviewRow(TanitaMeasurementValues):
    row_number: int


class TanitaImportIssue(BaseModel):
    row_number: int | None = None
    message: str


class TanitaDuplicateCandidate(BaseModel):
    row_number: int
    measured_at: datetime
    candidate_measurement_id: int | None = None
    matched_row_number: int | None = None


class TanitaImportPreview(BaseModel):
    rows: list[TanitaImportPreviewRow] = Field(default_factory=list)
    issues: list[TanitaImportIssue] = Field(default_factory=list)
    duplicate_candidates: list[TanitaDuplicateCandidate] = Field(default_factory=list)


class TanitaImportResult(BaseModel):
    imported: list[TanitaMeasurementRead] = Field(default_factory=list)
    issues: list[TanitaImportIssue] = Field(default_factory=list)