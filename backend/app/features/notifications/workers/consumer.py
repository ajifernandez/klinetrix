import json
import logging
import os
import signal
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import pika
from sqlalchemy.orm import sessionmaker

from app.core.security import decrypt_data
from app.db.session import SessionLocal
from app.features.notifications.adapters.email import EmailDeliveryAdapter
from app.features.notifications.adapters.whatsapp import WhatsAppDeliveryAdapter
from app.features.notifications.application.handlers import (
    UnsupportedNotificationEvent,
    register_event_deliveries,
)
from app.features.notifications.application.ports import DeliveryProvider
from app.features.notifications.domain.delivery import (
    DeliveryCommand,
    DeliveryError,
    DeliveryReceipt,
)
from app.features.notifications.domain.models import NotificationDelivery
from app.features.notifications.repositories.deliveries import (
    claim_next_delivery,
)
from app.messaging.contracts import InvalidDomainEvent
from app.messaging.events import create_event
from app.messaging.outbox import enqueue_event
from app.messaging.rabbitmq import NOTIFICATIONS_QUEUE, RabbitMQPublisher


logger = logging.getLogger(__name__)
RETRY_DELAYS_SECONDS = (60, 300, 900, 1800)
LEASE_SECONDS = max(120, int(os.getenv("NOTIFICATION_DELIVERY_LEASE_SECONDS", "180")))
POLL_SECONDS = max(0.1, float(os.getenv("NOTIFICATIONS_POLL_SECONDS", "1")))


@dataclass(frozen=True)
class _ClaimedDelivery:
    id: str
    tenant_id: str
    request_id: str
    source_event_id: str
    channel: str
    recipient_encrypted: str | None
    payload_encrypted: str | None
    template_key: str
    attempts: int
    max_attempts: int


class NotificationsWorker:
    def __init__(
        self,
        session_factory: sessionmaker = SessionLocal,
        providers: dict[str, DeliveryProvider] | None = None,
        *,
        clock=None,
        lease_seconds: int = LEASE_SECONDS,
    ) -> None:
        self.session_factory = session_factory
        self.providers = providers if providers is not None else {
            "email": EmailDeliveryAdapter(),
            "whatsapp": WhatsAppDeliveryAdapter(),
        }
        self.clock = clock or datetime.utcnow
        self.lease_seconds = lease_seconds

    def consume_one(self, channel: Any) -> bool:
        method, properties, body = channel.basic_get(
            queue=NOTIFICATIONS_QUEUE, auto_ack=False
        )
        if method is None:
            return False

        session = self.session_factory()
        try:
            event = json.loads(body.decode("utf-8"))
            if not isinstance(event, dict):
                raise InvalidDomainEvent("An event must be a JSON object.")
            message_id = getattr(properties, "message_id", None)
            if message_id and message_id != event.get("event_id"):
                raise InvalidDomainEvent("RabbitMQ message_id does not match event_id.")
            register_event_deliveries(session, event)
            session.commit()
        except (
            InvalidDomainEvent,
            UnsupportedNotificationEvent,
            UnicodeDecodeError,
            json.JSONDecodeError,
        ):
            session.rollback()
            logger.warning("Rejected invalid notification event; routing to dead letter.")
            channel.basic_nack(method.delivery_tag, requeue=False)
        except Exception as error:
            session.rollback()
            logger.warning(
                "Could not persist notification event (%s); requeueing.",
                type(error).__name__,
            )
            channel.basic_nack(method.delivery_tag, requeue=True)
            time.sleep(1)
        else:
            channel.basic_ack(method.delivery_tag)
        finally:
            session.close()
        return True

    def dispatch_one(self) -> bool:
        session = self.session_factory()
        try:
            row = claim_next_delivery(
                session,
                now=self.clock(),
                lease_seconds=self.lease_seconds,
            )
            if row is None:
                session.rollback()
                return False
            delivery = _ClaimedDelivery(
                id=row.id,
                tenant_id=row.tenant_id,
                request_id=row.request_id,
                source_event_id=row.source_event_id,
                channel=row.channel,
                recipient_encrypted=row.recipient_encrypted,
                payload_encrypted=row.payload_encrypted,
                template_key=row.template_key,
                attempts=row.attempts,
                max_attempts=row.max_attempts,
            )
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

        try:
            if delivery.attempts > delivery.max_attempts:
                raise DeliveryError("attempts_exhausted", retryable=False)
            if not delivery.recipient_encrypted or not delivery.payload_encrypted:
                raise DeliveryError("delivery_payload_unavailable", retryable=False)
            command = DeliveryCommand(
                channel=delivery.channel,
                recipient=json.loads(decrypt_data(delivery.recipient_encrypted)),
                template_key=delivery.template_key,
                payload=json.loads(decrypt_data(delivery.payload_encrypted)),
            )
            provider = self.providers.get(command.channel)
            if provider is None:
                raise DeliveryError("provider_not_configured", retryable=False)
            receipt = provider.send(
                tenant_id=delivery.tenant_id,
                recipient=command.recipient,
                template_key=command.template_key,
                payload=command.payload,
            )
        except DeliveryError as error:
            self._record_failure(delivery, error)
        except Exception as error:
            logger.warning(
                "Notification delivery %s failed (%s).",
                delivery.id,
                type(error).__name__,
            )
            self._record_failure(
                delivery, DeliveryError("provider_error", retryable=True)
            )
        else:
            self._record_success(delivery, receipt)
        return True

    def _record_success(
        self, delivery: _ClaimedDelivery, receipt: DeliveryReceipt
    ) -> None:
        session = self.session_factory()
        try:
            row = session.query(NotificationDelivery).filter_by(id=delivery.id).first()
            if row is None or row.status != "processing":
                session.rollback()
                return
            row.status = "sent"
            row.sent_at = self.clock()
            row.locked_at = None
            row.provider = receipt.provider[:80]
            row.provider_message_id = (
                receipt.provider_message_id[:160]
                if receipt.provider_message_id
                else None
            )
            row.last_error = None
            row.recipient_encrypted = None
            row.payload_encrypted = None
            enqueue_event(
                session,
                create_event(
                    event_type="NotificationDeliverySucceeded",
                    tenant_id=row.tenant_id,
                    request_id=row.request_id,
                    producer="notifications",
                    payload={
                        "notification_id": row.id,
                        "source_event_id": row.source_event_id,
                        "channel": row.channel,
                        "provider": row.provider,
                    },
                ),
            )
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def _record_failure(
        self, delivery: _ClaimedDelivery, error: DeliveryError
    ) -> None:
        session = self.session_factory()
        try:
            row = session.query(NotificationDelivery).filter_by(id=delivery.id).first()
            if row is None or row.status != "processing":
                session.rollback()
                return
            now = self.clock()
            row.locked_at = None
            row.last_error = error.error_code
            if error.retryable and row.attempts < row.max_attempts:
                delay = RETRY_DELAYS_SECONDS[
                    min(row.attempts - 1, len(RETRY_DELAYS_SECONDS) - 1)
                ]
                row.status = "queued"
                row.available_at = now + timedelta(seconds=delay)
            else:
                row.status = "failed"
                row.recipient_encrypted = None
                row.payload_encrypted = None
                enqueue_event(
                    session,
                    create_event(
                        event_type="NotificationDeliveryFailed",
                        tenant_id=row.tenant_id,
                        request_id=row.request_id,
                        producer="notifications",
                        payload={
                            "notification_id": row.id,
                            "source_event_id": row.source_event_id,
                            "channel": row.channel,
                            "provider": "email" if row.channel == "email" else "whatsapp",
                            "error_code": error.error_code,
                            "attempts": row.attempts,
                        },
                    ),
                )
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def run_worker(
    worker: NotificationsWorker,
    channel: Any,
    stop_event: threading.Event,
    *,
    poll_seconds: float = POLL_SECONDS,
) -> None:
    while not stop_event.is_set():
        consumed = worker.consume_one(channel)
        dispatched = worker.dispatch_one()
        if not consumed and not dispatched:
            stop_event.wait(poll_seconds)


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    rabbitmq_url = os.getenv("RABBITMQ_URL", "")
    if not rabbitmq_url:
        raise RuntimeError("RABBITMQ_URL must be configured for notifications-worker.")
    publisher = RabbitMQPublisher(rabbitmq_url)
    worker = NotificationsWorker()
    stop_event = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop_event.set())
    signal.signal(signal.SIGINT, lambda *_: stop_event.set())

    while not stop_event.is_set():
        connection = None
        try:
            parameters = pika.URLParameters(rabbitmq_url)
            parameters.connection_attempts = 1
            parameters.socket_timeout = 5
            parameters.blocked_connection_timeout = 5
            connection = pika.BlockingConnection(parameters)
            channel = connection.channel()
            publisher._declare_topology(channel)
            channel.basic_qos(prefetch_count=1)
            run_worker(worker, channel, stop_event)
        except Exception as error:
            logger.warning(
                "Notifications worker connection failed (%s).", type(error).__name__
            )
            stop_event.wait(5)
        finally:
            if connection is not None and connection.is_open:
                connection.close()


if __name__ == "__main__":
    main()