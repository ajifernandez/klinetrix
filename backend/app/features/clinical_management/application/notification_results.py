from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.messaging.contracts import InvalidDomainEvent, validate_event
from app.messaging.receipts import record_consumer_receipt
from app.models.consultation import Consultation, ConsultationStatus


def _clinic_id(tenant_id: str) -> int:
    try:
        clinic_id = int(tenant_id)
    except (TypeError, ValueError) as error:
        raise InvalidDomainEvent("Clinical outcome event has an invalid tenant_id.") from error
    if clinic_id <= 0:
        raise InvalidDomainEvent("Clinical outcome event has an invalid tenant_id.")
    return clinic_id


def _appointment_id(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        appointment_id = int(value)
    except (TypeError, ValueError) as error:
        raise InvalidDomainEvent("Clinical outcome event has an invalid appointment_id.") from error
    return appointment_id if appointment_id > 0 else None


def _update_reminder_state(
    session: Session,
    *,
    clinic_id: int,
    appointment_id: int,
    reminder_kind: str | None,
    channel: str,
    sent_at: datetime,
) -> None:
    consultation = (
        session.query(Consultation)
        .filter(
            Consultation.id == appointment_id,
            Consultation.clinic_id == clinic_id,
        )
        .with_for_update()
        .first()
    )
    if consultation is None:
        return

    if reminder_kind == "24h" and channel == "email":
        consultation.email_reminder_24h_sent_at = sent_at
    elif reminder_kind == "24h":
        consultation.reminder_24h_sent_at = sent_at
    elif reminder_kind == "1h":
        consultation.reminder_1h_sent_at = sent_at
    elif channel == "whatsapp":
        consultation.whatsapp_last_sent_at = sent_at

def apply_notification_result(session: Session, event: dict[str, Any]) -> bool:
    """Apply one verified, idempotent notification outcome in the caller's transaction."""
    validate_event(event)
    event_type = event["event_type"]
    if event_type not in {
        "NotificationDeliverySucceeded",
        "NotificationDeliveryFailed",
    }:
        raise InvalidDomainEvent("Only notification outcome events are accepted here.")

    if not record_consumer_receipt(
        session,
        consumer_name="clinical_management",
        event_id=event["event_id"],
    ):
        return False

    clinic_id = _clinic_id(event["tenant_id"])
    source_event_type = event["payload"]["source_event_type"]
    appointment_id = _appointment_id(event["payload"].get("appointment_id"))
    if event_type == "NotificationDeliverySucceeded":
        if appointment_id and source_event_type == "AppointmentReminderDue":
            _update_reminder_state(
                session,
                clinic_id=clinic_id,
                appointment_id=appointment_id,
                reminder_kind=event["payload"].get("reminder_kind"),
                channel=event["payload"]["channel"],
                sent_at=datetime.utcnow(),
            )
    elif source_event_type == "BookingVerificationRequested" and appointment_id:
        consultation = (
            session.query(Consultation)
            .filter(
                Consultation.id == appointment_id,
                Consultation.clinic_id == clinic_id,
            )
            .with_for_update()
            .first()
        )
        if consultation and consultation.status == ConsultationStatus.PENDING:
            consultation.status = ConsultationStatus.CANCELLED

    session.flush()
    return True