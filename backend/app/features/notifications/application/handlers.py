from typing import Any

from sqlalchemy.orm import Session

from app.features.notifications.domain.delivery import DeliveryCommand
from app.features.notifications.domain.models import NotificationDelivery
from app.features.notifications.repositories.deliveries import (
    cancel_pending_appointment_deliveries,
    create_delivery,
)
from app.messaging.contracts import validate_event


EVENT_TEMPLATE_KEYS = {
    "BookingVerificationRequested": "BookingVerificationRequested",
    "AppointmentConfirmed": "AppointmentConfirmed",
    "AppointmentCancelled": "AppointmentCancelled",
    "AppointmentRescheduled": "AppointmentRescheduled",
    "AppointmentStaffNotificationRequested": "AppointmentStaffNotificationRequested",
}


class UnsupportedNotificationEvent(ValueError):
    """Raised when an event is not addressed to the notification consumer."""


def delivery_command(event: dict[str, Any]) -> DeliveryCommand | None:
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
    if event_type == "WhatsAppTestMessageRequested":
        return DeliveryCommand(
            channel="whatsapp",
            recipient=payload["recipient"],
            template_key="whatsapp_test",
            payload=message_payload,
        )
    if event_type in {"AppointmentCancelled", "AppointmentRescheduled"} and not payload.get(
        "recipient"
    ):
        return None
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
) -> tuple[NotificationDelivery | None, bool]:
    """Persist one idempotent, encrypted delivery in the caller's transaction."""
    validate_event(event)
    command = delivery_command(event)
    appointment_id = event["payload"].get("appointment_id")
    if appointment_id and event["event_type"] in {
        "AppointmentConfirmed",
        "AppointmentCancelled",
        "AppointmentRescheduled",
    }:
        cancel_pending_appointment_deliveries(
            session,
            tenant_id=event["tenant_id"],
            appointment_id=appointment_id,
            source_event_type=(
                "BookingVerificationRequested"
                if event["event_type"] == "AppointmentConfirmed"
                else "AppointmentReminderDue"
            ),
        )
    if command is None:
        return None, False
    return create_delivery(
        session,
        tenant_id=event["tenant_id"],
        request_id=event["request_id"],
        source_event_id=event["event_id"],
        source_event_type=event["event_type"],
        appointment_id=appointment_id,
        reminder_kind=event["payload"].get("reminder_kind"),
        notification_group_id=event["payload"].get("notification_group_id"),
        channel=command.channel,
        template_key=command.template_key,
        recipient=command.recipient,
        payload=command.payload,
    )