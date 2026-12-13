import json
from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy.orm import sessionmaker

from app.features.clinical_management.application.notification_results import (
    apply_notification_result,
)
from app.messaging.events import create_event
from app.messaging.outbox import enqueue_event
from app.messaging.result_consumer import consume_one
from app.models.addon import AddonUsage
from app.models.consultation import ConsultationStatus


def _result_event(source_event, *, channel: str, outcome: str = "success"):
    event_type = (
        "NotificationDeliverySucceeded"
        if outcome == "success"
        else "NotificationDeliveryFailed"
    )
    payload = {
        "notification_id": str(uuid4()),
        "source_event_id": source_event["event_id"],
        "source_event_type": source_event["event_type"],
        "appointment_id": source_event["payload"]["appointment_id"],
        "channel": channel,
        "provider": channel,
    }
    if outcome == "failure":
        payload.update({"error_code": "provider_rejected", "attempts": 5})
    else:
        payload["metered"] = channel == "whatsapp"
        payload["reminder_kind"] = source_event["payload"].get("reminder_kind")
    return create_event(
        event_type=event_type,
        tenant_id=source_event["tenant_id"],
        request_id=source_event["request_id"],
        producer="notifications",
        payload=payload,
    ).model_dump(mode="json", exclude_none=True)


def _reminder_event(consultation, *, channel: str):
    recipient = (
        {"email": "patient@example.test"}
        if channel == "email"
        else {"phone": "+34600000001"}
    )
    payload = {
        "appointment_id": str(consultation.id),
        "reminder_kind": "24h",
        "channel": channel,
        "recipient": recipient,
        "template_key": "appointment_reminder",
        "clinic_name": "Test Clinic",
        "appointment_start_at": "2026-12-14T10:00:00Z",
        "timezone": "Europe/Madrid",
        "locale": "es",
    }
    if channel == "whatsapp":
        payload["message"] = "Recordatorio de cita"
    return create_event(
        event_type="AppointmentReminderDue",
        tenant_id=str(consultation.clinic_id),
        request_id="request-clinical-outcome",
        producer="clinical_management",
        payload=payload,
    ).model_dump(mode="json", exclude_none=True)


def test_clinical_outcome_updates_reminder_marker_once(db_session, test_consultation):
    source_event = _reminder_event(test_consultation, channel="email")
    enqueue_event(db_session, source_event)
    db_session.commit()
    result_event = _result_event(source_event, channel="email")

    assert apply_notification_result(db_session, result_event) is True
    assert apply_notification_result(db_session, result_event) is False
    db_session.commit()

    db_session.refresh(test_consultation)
    assert test_consultation.email_reminder_24h_sent_at is not None
    assert test_consultation.reminder_24h_sent_at is None


def test_terminal_verification_failure_compensates_only_pending_booking(
    db_session, test_consultation
):
    test_consultation.status = ConsultationStatus.PENDING
    test_consultation.verification_expires_at = datetime.utcnow()
    source_event = create_event(
        event_type="BookingVerificationRequested",
        tenant_id=str(test_consultation.clinic_id),
        request_id="request-booking-verification",
        producer="patient_engagement",
        payload={
            "appointment_id": str(test_consultation.id),
            "recipient": {"email": "patient@example.test"},
            "clinic_name": "Test Clinic",
            "verification_url": "https://example.test/booking/verify/token",
            "expires_at": "2026-12-14T09:00:00Z",
            "appointment_start_at": "2026-12-14T10:00:00Z",
            "timezone": "Europe/Madrid",
            "locale": "es",
        },
    ).model_dump(mode="json", exclude_none=True)
    enqueue_event(db_session, source_event)
    db_session.commit()
    result_event = _result_event(source_event, channel="email", outcome="failure")

    assert apply_notification_result(db_session, result_event) is True
    assert apply_notification_result(db_session, result_event) is False
    db_session.commit()

    db_session.refresh(test_consultation)
    assert test_consultation.status == ConsultationStatus.CANCELLED


def test_result_consumer_commits_clinical_and_backoffice_effects_before_ack(
    db_session, test_consultation, monkeypatch
):
    source_event = _reminder_event(test_consultation, channel="whatsapp")
    enqueue_event(db_session, source_event)
    db_session.commit()
    result_event = _result_event(source_event, channel="whatsapp")
    session_factory = sessionmaker(bind=db_session.get_bind())
    monkeypatch.setattr("app.messaging.result_consumer.SessionLocal", session_factory)

    class Channel:
        def __init__(self):
            self.messages = [
                (
                    SimpleNamespace(delivery_tag=1),
                    None,
                    json.dumps(result_event).encode("utf-8"),
                ),
                (
                    SimpleNamespace(delivery_tag=2),
                    None,
                    json.dumps(result_event).encode("utf-8"),
                ),
            ]
            self.acks = []
            self.nacks = []
            self.effects_when_acked = []

        def basic_get(self, **kwargs):
            del kwargs
            if not self.messages:
                return None, None, None
            return self.messages.pop(0)

        def basic_ack(self, delivery_tag):
            session = session_factory()
            try:
                consultation = session.get(type(test_consultation), test_consultation.id)
                usage = (
                    session.query(AddonUsage)
                    .filter_by(
                        clinic_id=test_consultation.clinic_id,
                        addon_code="whatsapp_reminders",
                        month=datetime.utcnow().strftime("%Y-%m"),
                    )
                    .one()
                )
                self.effects_when_acked.append(
                    (consultation.reminder_24h_sent_at is not None, usage.units)
                )
            finally:
                session.close()
            self.acks.append(delivery_tag)

        def basic_nack(self, delivery_tag, *, requeue):
            self.nacks.append((delivery_tag, requeue))

    channel = Channel()
    assert consume_one(channel) is True
    assert consume_one(channel) is True
    assert channel.acks == [1, 2]
    assert channel.nacks == []
    assert channel.effects_when_acked == [(True, 1), (True, 1)]
    assert consume_one(channel) is False