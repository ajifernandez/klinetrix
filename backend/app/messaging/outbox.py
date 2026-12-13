from typing import Any

from sqlalchemy.orm import Session

from app.messaging.contracts import validate_event
from app.messaging.events import EventEnvelope
from app.messaging.models import OutboxEvent


def enqueue_event(
    session: Session, event: EventEnvelope | dict[str, Any]
) -> OutboxEvent:
    """Add an event to the caller's transaction without committing it."""
    envelope = (
        event.model_dump(mode="json", exclude_none=True)
        if isinstance(event, EventEnvelope)
        else event
    )
    validate_event(envelope)

    row = OutboxEvent(
        event_id=envelope["event_id"],
        event_type=envelope["event_type"],
        schema_version=envelope["schema_version"],
        tenant_id=envelope["tenant_id"],
        request_id=envelope["request_id"],
        envelope=envelope,
    )
    session.add(row)
    return row