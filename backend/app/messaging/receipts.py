from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.messaging.models import ProcessedDomainEvent


def record_consumer_receipt(
    session: Session, *, consumer_name: str, event_id: str
) -> bool:
    """Record an event once per bounded-context consumer in the caller's transaction."""
    try:
        with session.begin_nested():
            session.add(
                ProcessedDomainEvent(
                    consumer_name=consumer_name,
                    event_id=event_id,
                )
            )
            session.flush()
    except IntegrityError:
        return False
    return True