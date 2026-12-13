from typing import Any

from sqlalchemy.orm import Session

from app.messaging.contracts import InvalidDomainEvent, validate_event
from app.messaging.receipts import record_consumer_receipt
from app.services.billing import record_addon_usage


def apply_notification_usage(session: Session, event: dict[str, Any]) -> bool:
    """Record WhatsApp metering in the platform billing owner after confirmed delivery."""
    validate_event(event)
    if (
        event["event_type"] != "NotificationDeliverySucceeded"
        or event["payload"]["channel"] != "whatsapp"
        or not event["payload"]["metered"]
    ):
        return False
    if not record_consumer_receipt(
        session,
        consumer_name="backoffice_monolith",
        event_id=event["event_id"],
    ):
        return False

    try:
        clinic_id = int(event["tenant_id"])
    except (TypeError, ValueError) as error:
        raise InvalidDomainEvent("WhatsApp usage event has an invalid tenant_id.") from error
    record_addon_usage(session, clinic_id, "whatsapp_reminders", commit=False)
    return True