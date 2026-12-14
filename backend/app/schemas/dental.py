"""Validated API contracts for dental charts, treatment plans, and clinic resources."""

import base64
import binascii
from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator


ADULT_TEETH = frozenset(
    tooth for quadrant in (1, 2, 3, 4) for tooth in range(quadrant * 10 + 1, quadrant * 10 + 9)
)
PRIMARY_TEETH = frozenset(
    tooth for quadrant in (5, 6, 7, 8) for tooth in range(quadrant * 10 + 1, quadrant * 10 + 6)
)
VALID_TEETH = ADULT_TEETH | PRIMARY_TEETH
DENTAL_SURFACES = frozenset(
    {"vestibular", "lingual_palatino", "mesial", "distal", "oclusal_incisal"}
)
PERIODONTAL_SITES = frozenset(
    {"mesiobuccal", "buccal", "distobuccal", "mesiolingual", "lingual", "distolingual"}
)


class DentalFinding(str, Enum):
    HEALTHY = "sano"
    CARIES = "caries"
    FILLING = "obturacion"
    CROWN = "corona"
    ROOT_CANAL = "endodoncia"
    IMPLANT = "implante"
    EXTRACTION_INDICATED = "extraccion_indicada"
    ABSENT = "ausente"
    BRIDGE = "puente"


class ToothSurfaceState(BaseModel):
    finding: DentalFinding
    planned: bool = False
    note: str | None = Field(None, max_length=1000)


class PeriodontalSiteState(BaseModel):
    pocket_depth_mm: int | None = Field(None, ge=0, le=20)
    recession_mm: int | None = Field(None, ge=0, le=20)
    bleeding: bool | None = None
    plaque: bool | None = None


class DentalChartUpdate(BaseModel):
    odontogram: dict[str, dict[str, ToothSurfaceState]] = Field(default_factory=dict)
    periodontogram: dict[str, dict[str, PeriodontalSiteState]] = Field(default_factory=dict)
    note: str | None = Field(None, max_length=5000)

    @model_validator(mode="after")
    def validate_fdi_maps(self):
        for raw_tooth, surfaces in self.odontogram.items():
            if not raw_tooth.isdigit() or int(raw_tooth) not in VALID_TEETH:
                raise ValueError(f"Número FDI no válido: {raw_tooth}.")
            invalid = set(surfaces) - DENTAL_SURFACES
            if invalid:
                raise ValueError(f"Cara dental no válida: {sorted(invalid)[0]}.")
        for raw_tooth, sites in self.periodontogram.items():
            if not raw_tooth.isdigit() or int(raw_tooth) not in VALID_TEETH:
                raise ValueError(f"Número FDI no válido: {raw_tooth}.")
            invalid = set(sites) - PERIODONTAL_SITES
            if invalid:
                raise ValueError(f"Sitio periodontal no válido: {sorted(invalid)[0]}.")
        return self


class LocationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    address: str | None = Field(None, max_length=300)


class ChairCreate(BaseModel):
    location_id: int
    name: str = Field(min_length=1, max_length=100)


class TreatmentCatalogCreate(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{2,40}$")
    name: str = Field(min_length=2, max_length=180)
    specialty: str = Field(default="Odontología", max_length=100)
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    tax_pct: Decimal = Field(default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2)
    duration_minutes: int = Field(default=30, ge=5, le=480)


class TreatmentPlanCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    notes: str | None = Field(None, max_length=5000)


class TreatmentPlanUpdate(BaseModel):
    title: str | None = Field(None, min_length=2, max_length=180)
    notes: str | None = Field(None, max_length=5000)


class TreatmentPlanItemCreate(BaseModel):
    phase_id: int
    catalog_item_id: int
    tooth_number: int | None = None
    surface: str | None = None
    quantity: Decimal = Field(default=Decimal("1"), gt=0, max_digits=8, decimal_places=2)
    notes: str | None = Field(None, max_length=1000)

    @model_validator(mode="after")
    def validate_tooth_reference(self):
        if self.tooth_number is not None and self.tooth_number not in VALID_TEETH:
            raise ValueError(f"Número FDI no válido: {self.tooth_number}.")
        if self.surface is not None and self.surface not in DENTAL_SURFACES:
            raise ValueError(f"Cara dental no válida: {self.surface}.")
        if self.surface is not None and self.tooth_number is None:
            raise ValueError("La cara requiere una pieza dental.")
        return self


class TreatmentPlanStatusUpdate(BaseModel):
    status: str = Field(pattern="^(delivered|rejected)$")


class TreatmentPlanAccept(BaseModel):
    signature: str = Field(min_length=20, max_length=200000)

    @field_validator("signature")
    @classmethod
    def validate_signature_image(cls, signature: str) -> str:
        prefix = "data:image/png;base64,"
        if not signature.startswith(prefix):
            raise ValueError("La firma debe ser una imagen PNG válida.")
        try:
            image = base64.b64decode(signature[len(prefix):], validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("La firma debe ser una imagen PNG válida.") from exc
        if not image or len(image) > 100_000:
            raise ValueError("El tamaño de la firma no es válido.")
        return signature


class InstallmentCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    due_date: date


class InstallmentPayment(BaseModel):
    method: str = Field(pattern="^(cash|card|transfer)$")
    reference: str | None = Field(None, max_length=100)


class AppointmentDentalFields(BaseModel):
    location_id: int | None = None
    chair_id: int | None = None

    @field_validator("chair_id")
    @classmethod
    def chair_requires_location(cls, chair_id, info):
        location_id = info.data.get("location_id")
        if chair_id is not None and location_id is None:
            raise ValueError("La asignación de sillón requiere una sede.")
        return chair_id