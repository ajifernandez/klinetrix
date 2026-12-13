from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    event_type: str = Field(min_length=1, max_length=100)
    schema_version: Literal[1] = 1
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    producer: str = Field(min_length=1, max_length=80)
    tenant_id: str = Field(min_length=1, max_length=128)
    request_id: str = Field(min_length=1, max_length=128)
    actor_user_id: str | None = Field(default=None, max_length=128)
    payload: dict[str, Any]

    @field_validator("occurred_at")
    @classmethod
    def normalize_occurred_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


def create_event(
    *,
    event_type: str,
    tenant_id: str,
    request_id: str,
    producer: str,
    payload: dict[str, Any],
    actor_user_id: str | None = None,
    occurred_at: datetime | None = None,
) -> EventEnvelope:
    """Build a versioned envelope for validation before persistence."""
    values: dict[str, Any] = {
        "event_type": event_type,
        "tenant_id": tenant_id,
        "request_id": request_id,
        "producer": producer,
        "payload": payload,
        "actor_user_id": actor_user_id,
    }
    if occurred_at is not None:
        values["occurred_at"] = occurred_at
    return EventEnvelope(**values)


def event_timestamp(value: datetime) -> str:
    """Serialize an application timestamp as an explicit UTC RFC 3339 value."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")