import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError


_FILE_PATH = Path(__file__).resolve()
_SCHEMA_DIR_CANDIDATES = (
    _FILE_PATH.parents[3] / "packages" / "event-schemas",
    _FILE_PATH.parents[2] / "packages" / "event-schemas",
)
SCHEMA_DIR = next(
    (candidate for candidate in _SCHEMA_DIR_CANDIDATES if candidate.is_dir()),
    _SCHEMA_DIR_CANDIDATES[0],
)
EVENT_SCHEMA_FILES = {
    "BookingVerificationRequested": "booking-verification-requested.v1.schema.json",
    "AppointmentConfirmed": "appointment-confirmed.v1.schema.json",
    "AppointmentCancelled": "appointment-cancelled.v1.schema.json",
    "AppointmentRescheduled": "appointment-rescheduled.v1.schema.json",
    "AppointmentReminderDue": "appointment-reminder-due.v1.schema.json",
    "AppointmentStaffNotificationRequested": "appointment-staff-notification-requested.v1.schema.json",
    "WhatsAppTestMessageRequested": "whatsapp-test-message-requested.v1.schema.json",
    "NotificationDeliverySucceeded": "notification-delivery-succeeded.v1.schema.json",
    "NotificationDeliveryFailed": "notification-delivery-failed.v1.schema.json",
}


class InvalidDomainEvent(ValueError):
    """Raised when an event does not satisfy its versioned JSON Schema contract."""


def _load_schema(filename: str) -> dict[str, Any]:
    with (SCHEMA_DIR / filename).open(encoding="utf-8") as schema_file:
        return json.load(schema_file)


@lru_cache(maxsize=None)
def _validator(filename: str) -> Draft202012Validator:
    return Draft202012Validator(
        _load_schema(filename), format_checker=FormatChecker()
    )


def validate_event(event: dict[str, Any]) -> dict[str, Any]:
    """Validate the envelope and payload against versioned JSON Schemas."""
    if not isinstance(event, dict):
        raise InvalidDomainEvent("An event must be a JSON object.")

    event_type = event.get("event_type")
    if not isinstance(event_type, str):
        raise InvalidDomainEvent("event_type must be a string.")
    schema_file = EVENT_SCHEMA_FILES.get(event_type)
    if schema_file is None:
        raise InvalidDomainEvent(f"Unsupported event type: {event_type!r}.")

    try:
        _validator("envelope.v1.schema.json").validate(event)
        _validator(schema_file).validate(event)
    except ValidationError as error:
        location = ".".join(str(part) for part in error.absolute_path) or "event"
        raise InvalidDomainEvent(
            f"Invalid {event_type} at {location}: {error.message}"
        ) from error

    return event