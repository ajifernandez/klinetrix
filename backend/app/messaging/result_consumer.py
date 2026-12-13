import json
import logging
import os
import signal
import threading
import time
from typing import Any

import pika

from app.db.session import SessionLocal
from app.features.clinical_management.application.notification_results import (
    apply_notification_result,
)
from app.messaging.contracts import InvalidDomainEvent, validate_event
from app.messaging.heartbeat import write_process_heartbeat
from app.messaging.rabbitmq import DOMAIN_RESULTS_QUEUE, RabbitMQPublisher
from app.services.notification_usage import apply_notification_usage


logger = logging.getLogger(__name__)


def apply_domain_result(session, event: dict[str, Any]) -> None:
    validate_event(event)
    apply_notification_result(session, event)
    apply_notification_usage(session, event)


def consume_one(channel: Any) -> bool:
    method, _, body = channel.basic_get(queue=DOMAIN_RESULTS_QUEUE, auto_ack=False)
    if method is None:
        return False
    session = SessionLocal()
    try:
        event = json.loads(body.decode("utf-8"))
        if not isinstance(event, dict):
            raise InvalidDomainEvent("An event must be a JSON object.")
        apply_domain_result(session, event)
        session.commit()
    except (InvalidDomainEvent, UnicodeDecodeError, json.JSONDecodeError):
        session.rollback()
        logger.warning("Rejected invalid notification result; routing to dead letter.")
        channel.basic_nack(method.delivery_tag, requeue=False)
    except Exception as error:
        session.rollback()
        logger.warning(
            "Could not persist notification result (%s); requeueing.",
            type(error).__name__,
        )
        channel.basic_nack(method.delivery_tag, requeue=True)
        time.sleep(1)
    else:
        channel.basic_ack(method.delivery_tag)
    finally:
        session.close()
    return True


def run_worker(channel: Any, stop_event: threading.Event, *, poll_seconds: float = 1) -> None:
    while not stop_event.is_set():
        write_process_heartbeat(
            "notification-outcome-consumer", redis_url=os.getenv("REDIS_URL") or None
        )
        if not consume_one(channel):
            stop_event.wait(poll_seconds)


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    rabbitmq_url = os.getenv("RABBITMQ_URL", "")
    if not rabbitmq_url:
        raise RuntimeError("RABBITMQ_URL must be configured for result-consumer.")
    publisher = RabbitMQPublisher(rabbitmq_url)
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
            run_worker(channel, stop_event)
        except Exception as error:
            logger.warning(
                "Notification result-consumer connection failed (%s).",
                type(error).__name__,
            )
            stop_event.wait(5)
        finally:
            if connection is not None and connection.is_open:
                connection.close()


if __name__ == "__main__":
    main()