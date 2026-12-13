import json
from datetime import datetime, timezone
from typing import Any

import pika

from app.messaging.contracts import EVENT_SCHEMA_FILES, validate_event


EVENT_EXCHANGE = "telemed.domain.events"
DEAD_LETTER_EXCHANGE = "telemed.events.dead"
NOTIFICATIONS_QUEUE = "telemed.notifications"
DOMAIN_RESULTS_QUEUE = "telemed.domain-results"
NOTIFICATIONS_DEAD_QUEUE = "telemed.notifications.dead"
DOMAIN_RESULTS_DEAD_QUEUE = "telemed.domain-results.dead"

NOTIFICATION_EVENT_TYPES = {
    "BookingVerificationRequested",
    "AppointmentConfirmed",
    "AppointmentCancelled",
    "AppointmentRescheduled",
    "AppointmentReminderDue",
}
DOMAIN_RESULT_EVENT_TYPES = {
    "NotificationDeliverySucceeded",
    "NotificationDeliveryFailed",
}


class RabbitMQPublisher:
    """Publish persistent, confirmed domain events to durable RabbitMQ queues."""

    def __init__(self, url: str) -> None:
        if not url:
            raise ValueError("RABBITMQ_URL must be configured for the outbox relay.")
        self.url = url

    @staticmethod
    def _declare_dead_letter_queue(channel: Any, queue: str, dead_queue: str) -> None:
        channel.queue_declare(
            queue=queue,
            durable=True,
            arguments={
                "x-dead-letter-exchange": DEAD_LETTER_EXCHANGE,
                "x-dead-letter-routing-key": dead_queue,
                "x-max-length-bytes": 268435456,
                "x-overflow": "reject-publish",
            },
        )
        channel.queue_declare(
            queue=dead_queue,
            durable=True,
            arguments={"x-message-ttl": 2592000000},
        )
        channel.queue_bind(
            queue=dead_queue,
            exchange=DEAD_LETTER_EXCHANGE,
            routing_key=dead_queue,
        )

    @classmethod
    def _declare_topology(cls, channel: Any) -> None:
        channel.exchange_declare(
            exchange=EVENT_EXCHANGE, exchange_type="topic", durable=True
        )
        channel.exchange_declare(
            exchange=DEAD_LETTER_EXCHANGE, exchange_type="direct", durable=True
        )
        cls._declare_dead_letter_queue(
            channel, NOTIFICATIONS_QUEUE, NOTIFICATIONS_DEAD_QUEUE
        )
        cls._declare_dead_letter_queue(
            channel, DOMAIN_RESULTS_QUEUE, DOMAIN_RESULTS_DEAD_QUEUE
        )
        for event_type in NOTIFICATION_EVENT_TYPES:
            channel.queue_bind(
                queue=NOTIFICATIONS_QUEUE,
                exchange=EVENT_EXCHANGE,
                routing_key=event_type,
            )
        for event_type in DOMAIN_RESULT_EVENT_TYPES:
            channel.queue_bind(
                queue=DOMAIN_RESULTS_QUEUE,
                exchange=EVENT_EXCHANGE,
                routing_key=event_type,
            )

    def publish(self, event: dict[str, Any]) -> None:
        validate_event(event)
        event_type = event["event_type"]
        if event_type not in EVENT_SCHEMA_FILES:
            raise ValueError(f"No RabbitMQ route is configured for {event_type}.")

        parameters = pika.URLParameters(self.url)
        parameters.connection_attempts = 1
        parameters.socket_timeout = 5
        parameters.blocked_connection_timeout = 5
        connection = pika.BlockingConnection(parameters)
        try:
            channel = connection.channel()
            self._declare_topology(channel)
            channel.confirm_delivery()
            confirmed = channel.basic_publish(
                exchange=EVENT_EXCHANGE,
                routing_key=event_type,
                body=json.dumps(event, separators=(",", ":")).encode("utf-8"),
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=2,
                    message_id=event["event_id"],
                    correlation_id=event["request_id"],
                    timestamp=int(datetime.now(timezone.utc).timestamp()),
                    headers={
                        "event_type": event_type,
                        "schema_version": event["schema_version"],
                    },
                ),
                mandatory=True,
            )
            if not confirmed:
                raise RuntimeError("RabbitMQ did not confirm the event publish.")
        finally:
            if connection.is_open:
                connection.close()