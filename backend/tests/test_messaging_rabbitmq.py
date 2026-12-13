import json
import os
import time

import pika
import pytest

from app.messaging.events import create_event
from app.messaging.rabbitmq import (
    DEAD_LETTER_EXCHANGE,
    EVENT_EXCHANGE,
    NOTIFICATIONS_QUEUE,
    NOTIFICATIONS_DEAD_QUEUE,
    RabbitMQPublisher,
)


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("RABBITMQ_TEST_URL"),
        reason="Dedicated RabbitMQ integration URL not configured",
    ),
]


def test_publisher_confirms_and_routes_a_persistent_event():
    url = os.environ["RABBITMQ_TEST_URL"]
    publisher = RabbitMQPublisher(url)
    event = create_event(
        event_type="BookingVerificationRequested",
        tenant_id="clinic-integration-test",
        request_id="request-integration-test",
        producer="clinical_management",
        payload={
            "appointment_id": "14",
            "recipient": {"email": "patient@example.test"},
            "clinic_name": "Integration Test Clinic",
            "verification_url": "https://example.test/verify/token",
            "expires_at": "2026-12-14T09:00:00Z",
            "appointment_start_at": "2026-12-14T10:00:00Z",
            "timezone": "Europe/Madrid",
            "locale": "es",
        },
    )
    envelope = event.model_dump(mode="json", exclude_none=True)

    connection = pika.BlockingConnection(pika.URLParameters(url))
    try:
        channel = connection.channel()
        publisher._declare_topology(channel)
        channel.queue_purge(queue=NOTIFICATIONS_QUEUE)
        channel.queue_purge(queue=NOTIFICATIONS_DEAD_QUEUE)
    finally:
        connection.close()

    publisher.publish(envelope)

    connection = pika.BlockingConnection(pika.URLParameters(url))
    try:
        channel = connection.channel()
        method, properties, body = channel.basic_get(
            queue=NOTIFICATIONS_QUEUE, auto_ack=False
        )
        assert method is not None
        assert method.exchange == EVENT_EXCHANGE
        assert properties.message_id == str(event.event_id)
        assert properties.delivery_mode == 2
        assert json.loads(body) == envelope
        channel.basic_ack(method.delivery_tag)
    finally:
        connection.close()


def test_rejected_notification_is_routed_to_dead_letter_queue():
    url = os.environ["RABBITMQ_TEST_URL"]
    publisher = RabbitMQPublisher(url)
    envelope = create_event(
        event_type="BookingVerificationRequested",
        tenant_id="clinic-integration-test",
        request_id="request-dead-letter-test",
        producer="clinical_management",
        payload={
            "appointment_id": "14",
            "recipient": {"email": "patient@example.test"},
            "clinic_name": "Integration Test Clinic",
            "verification_url": "https://example.test/verify/token",
            "expires_at": "2026-12-14T09:00:00Z",
            "appointment_start_at": "2026-12-14T10:00:00Z",
            "timezone": "Europe/Madrid",
            "locale": "es",
        },
    ).model_dump(mode="json", exclude_none=True)

    connection = pika.BlockingConnection(pika.URLParameters(url))
    try:
        channel = connection.channel()
        publisher._declare_topology(channel)
        channel.queue_purge(queue=NOTIFICATIONS_QUEUE)
        channel.queue_purge(queue=NOTIFICATIONS_DEAD_QUEUE)
    finally:
        connection.close()

    publisher.publish(envelope)

    connection = pika.BlockingConnection(pika.URLParameters(url))
    try:
        channel = connection.channel()
        method, _, _ = channel.basic_get(queue=NOTIFICATIONS_QUEUE, auto_ack=False)
        assert method is not None
        channel.basic_nack(method.delivery_tag, requeue=False)

        deadline = time.monotonic() + 5
        dead_method = dead_properties = dead_body = None
        while time.monotonic() < deadline:
            dead_method, dead_properties, dead_body = channel.basic_get(
                queue=NOTIFICATIONS_DEAD_QUEUE, auto_ack=False
            )
            if dead_method is not None:
                break
            time.sleep(0.1)

        assert dead_method is not None
        assert dead_method.exchange == DEAD_LETTER_EXCHANGE
        assert dead_properties.message_id == envelope["event_id"]
        assert json.loads(dead_body) == envelope
        channel.basic_ack(dead_method.delivery_tag)
    finally:
        connection.close()