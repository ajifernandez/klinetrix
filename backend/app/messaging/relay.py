import logging
import os
import signal
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy.orm import sessionmaker

from app.db.session import SessionLocal
from app.messaging.models import OutboxEvent
from app.messaging.rabbitmq import RabbitMQPublisher


logger = logging.getLogger(__name__)


class OutboxRelay:
    def __init__(
        self,
        session_factory: sessionmaker,
        publisher: RabbitMQPublisher,
        *,
        batch_size: int = 25,
        retry_base_seconds: int = 5,
        retry_max_seconds: int = 900,
        retention_days: int = 30,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be positive.")
        self.session_factory = session_factory
        self.publisher = publisher
        self.batch_size = batch_size
        self.retry_base_seconds = max(1, retry_base_seconds)
        self.retry_max_seconds = max(self.retry_base_seconds, retry_max_seconds)
        self.retention_days = max(0, retention_days)
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def publish_batch(self) -> int:
        """Publish ready events and persist ACK/retry state in the database."""
        session = self.session_factory()
        published = 0
        now = self.clock()
        try:
            rows = (
                session.query(OutboxEvent)
                .filter(
                    OutboxEvent.published_at.is_(None),
                    OutboxEvent.next_attempt_at <= now,
                )
                .order_by(OutboxEvent.created_at, OutboxEvent.event_id)
                .with_for_update(skip_locked=True)
                .limit(self.batch_size)
                .all()
            )
            for row in rows:
                try:
                    self.publisher.publish(row.envelope)
                except Exception as error:
                    row.attempts += 1
                    delay = min(
                        self.retry_base_seconds * (2 ** (row.attempts - 1)),
                        self.retry_max_seconds,
                    )
                    row.next_attempt_at = now + timedelta(seconds=delay)
                    row.last_error = type(error).__name__[:128]
                    logger.warning(
                        "Outbox publish failed for event %s (%s); retry scheduled.",
                        row.event_id,
                        type(error).__name__,
                    )
                else:
                    row.published_at = now
                    row.last_error = None
                    published += 1
            session.commit()
            return published
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def purge_published(self) -> int:
        """Remove successfully published envelopes after their configured retention."""
        if self.retention_days == 0:
            return 0
        session = self.session_factory()
        try:
            cutoff = self.clock() - timedelta(days=self.retention_days)
            deleted = (
                session.query(OutboxEvent)
                .filter(
                    OutboxEvent.published_at.is_not(None),
                    OutboxEvent.published_at < cutoff,
                )
                .delete(synchronize_session=False)
            )
            session.commit()
            return deleted
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def run_forever(
    relay: OutboxRelay,
    stop_event: threading.Event,
    *,
    poll_seconds: float = 2,
) -> None:
    last_purge = 0.0
    while not stop_event.is_set():
        try:
            if time.monotonic() - last_purge >= 86400:
                relay.purge_published()
                last_purge = time.monotonic()
            published = relay.publish_batch()
        except Exception as error:
            logger.warning("Outbox relay iteration failed (%s).", type(error).__name__)
            published = 0
        if published == 0:
            stop_event.wait(poll_seconds)


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    url = os.getenv("RABBITMQ_URL", "")
    publisher = RabbitMQPublisher(url)
    relay = OutboxRelay(
        SessionLocal,
        publisher,
        batch_size=int(os.getenv("OUTBOX_BATCH_SIZE", "25")),
        retry_base_seconds=int(os.getenv("OUTBOX_RETRY_BASE_SECONDS", "5")),
        retry_max_seconds=int(os.getenv("OUTBOX_RETRY_MAX_SECONDS", "900")),
        retention_days=int(os.getenv("OUTBOX_PUBLISHED_RETENTION_DAYS", "30")),
    )
    stop_event = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop_event.set())
    signal.signal(signal.SIGINT, lambda *_: stop_event.set())
    run_forever(
        relay,
        stop_event,
        poll_seconds=float(os.getenv("OUTBOX_POLL_SECONDS", "2")),
    )


if __name__ == "__main__":
    main()