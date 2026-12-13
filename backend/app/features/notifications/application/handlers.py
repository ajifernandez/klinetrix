from typing import Any

from sqlalchemy.orm import Session

from app.features.notifications.domain.delivery import DeliveryCommand
from app.features.notifications.domain.models import NotificationDelivery
from app.features.notifications.repositories.deliveries import create_delivery
from app.messaging.contracts import validate_event


EVENT_TEMPLATE_KEYS = {
    "BookingVerificationRequested": "BookingVerificationRequested",
    "AppointmentConfirmed": "AppointmentConfirmed",
    "AppointmentCancelled": "AppointmentCancelled",
    "AppointmentRescheduled": "AppointmentRescheduled",
}


class UnsupportedNotificationEvent(ValueError):
    """Raised when an event is not addressed to the notification consumer."""


def delivery_command(event: dict[str, Any]) -> DeliveryCommand:
    validate_event(event)
    event_type = event["event_type"]
    payload = event["payload"]
    message_payload = {
        key: value for key, value in payload.items() if key != "recipient"
    }
    if event_type == "AppointmentReminderDue":
        return DeliveryCommand(
            channel=payload["channel"],
            recipient=payload["recipient"],
            template_key=payload["template_key"],
            payload=message_payload,
        )
    template_key = EVENT_TEMPLATE_KEYS.get(event_type)
    if template_key is None:
        raise UnsupportedNotificationEvent(event_type)
    return DeliveryCommand(
        channel="email",
        recipient=payload["recipient"],
        template_key=template_key,
        payload=message_payload,
    )


def register_event_deliveries(
    session: Session, event: dict[str, Any]
) -> tuple[NotificationDelivery, bool]:
    """Persist one idempotent, encrypted delivery in the caller's transaction."""
    validate_event(event)
    command = delivery_command(event)
    return create_delivery(
        session,
        tenant_id=event["tenant_id"],
        request_id=event["request_id"],
        source_event_id=event["event_id"],
        source_event_type=event["event_type"],
        notification_group_id=event["payload"].get("notification_group_id"),
        channel=command.channel,
        template_key=command.template_key,
        recipient=command.recipient,
        payload=command.payload,
    )