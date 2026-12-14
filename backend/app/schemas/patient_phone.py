from typing import Annotated

from pydantic import BeforeValidator

from app.services.reminder import _normalize_e164


def normalize_patient_phone(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    normalized = _normalize_e164(value)
    if not normalized:
        raise ValueError("Teléfono no válido")
    return normalized


PhoneNumber = Annotated[str | None, BeforeValidator(normalize_patient_phone)]


def validate_patient_phone_pair(primary: str | None, secondary: str | None) -> None:
    if secondary and not primary:
        raise ValueError("El teléfono secundario requiere un teléfono principal")
    normalized_primary = _normalize_e164(primary) or primary if primary else None
    normalized_secondary = _normalize_e164(secondary) or secondary if secondary else None
    if normalized_primary and normalized_secondary and normalized_primary == normalized_secondary:
        raise ValueError("Los teléfonos principal y secundario no pueden coincidir")