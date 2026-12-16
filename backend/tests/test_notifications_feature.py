import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy.orm import sessionmaker

from app.features.notifications.adapters import email as email_adapter
from app.core.security import blind_index
from app.features.notifications.adapters import whatsapp
from app.features.notifications.application.handlers import register_event_deliveries
from app.features.notifications.domain.delivery import DeliveryError, DeliveryReceipt
from app.features.notifications.domain.models import NotificationDelivery
from app.features.notifications.repositories.deliveries import list_tenant_deliveries
from app.features.notifications.workers.consumer import NotificationsWorker
from app.messaging.events import create_event
from app.messaging.models import OutboxEvent


def _event(*, tenant_id: str = "clinic-opaque-14") -> dict:
    return create_event(
        event_type="BookingVerificationRequested",
        tenant_id=tenant_id,
        request_id="request-notification-test",
        producer="clinical_management",
        payload={
            "appointment_id": "14",
            "recipient": {
                "email": "patient@example.test",
                "display_name": "Test Patient",
            },
            "clinic_name": "Test Clinic",
            "verification_url": "https://example.test/booking/verify/token",
            "expires_at": (
                datetime.now(timezone.utc) + timedelta(days=1)
            ).isoformat().replace("+00:00", "Z"),
            "appointment_start_at": "2026-12-14T10:00:00Z",
            "timezone": "Europe/Madrid",
            "locale": "es",
        },
    ).model_dump(mode="json", exclude_none=True)


def _session_factory(db_session):
    return sessionmaker(bind=db_session.get_bind())


def _read_delivery(session_factory, delivery_id: str) -> dict:
    session = session_factory()
    try:
        row = session.query(NotificationDelivery).filter_by(id=delivery_id).one_or_none()
        if row is None:
            return {}
        return {
            "attempts": row.attempts,
            "available_at": row.available_at,
            "last_error": row.last_error,
            "payload_encrypted": row.payload_encrypted,
            "provider": row.provider,
            "recipient_encrypted": row.recipient_encrypted,
            "sent_at": row.sent_at,
            "status": row.status,
        }
    finally:
        session.close()


def test_notification_delivery_is_idempotent_encrypted_and_tenant_scoped(db_session):
    first_event = _event()
    first, created = register_event_deliveries(db_session, first_event)
    duplicate, duplicate_created = register_event_deliveries(db_session, first_event)
    other, other_created = register_event_deliveries(
        db_session, _event(tenant_id="clinic-opaque-29")
    )
    db_session.commit()

    assert created is True
    assert duplicate_created is False
    assert duplicate.id == first.id
    assert other_created is True
    assert "patient@example.test" not in first.recipient_encrypted
    assert "Test Clinic" not in first.payload_encrypted
    assert not NotificationDelivery.__table__.foreign_keys
    assert [row.id for row in list_tenant_deliveries(db_session, "clinic-opaque-14")] == [
        first.id
    ]
    assert [row.id for row in list_tenant_deliveries(db_session, "clinic-opaque-29")] == [
        other.id
    ]


def test_rabbit_consumer_acks_only_after_idempotent_delivery_persistence(db_session):
    event = _event()
    session_factory = _session_factory(db_session)

    class Channel:
        def __init__(self):
            self.messages = [
                (
                    SimpleNamespace(delivery_tag=1),
                    SimpleNamespace(message_id=event["event_id"]),
                    json.dumps(event).encode("utf-8"),
                ),
                (
                    SimpleNamespace(delivery_tag=2),
                    SimpleNamespace(message_id=event["event_id"]),
                    json.dumps(event).encode("utf-8"),
                ),
            ]
            self.acks = []
            self.nacks = []
            self.persisted_when_acked = []

        def basic_get(self, **kwargs):
            del kwargs
            if not self.messages:
                return None, None, None
            return self.messages.pop(0)

        def basic_ack(self, delivery_tag):
            session = session_factory()
            try:
                self.persisted_when_acked.append(
                    session.query(NotificationDelivery).count()
                )
            finally:
                session.close()
            self.acks.append(delivery_tag)

        def basic_nack(self, delivery_tag, *, requeue):
            self.nacks.append((delivery_tag, requeue))

    channel = Channel()
    worker = NotificationsWorker(session_factory, providers={})

    assert worker.consume_one(channel) is True
    assert worker.consume_one(channel) is True
    assert channel.acks == [1, 2]
    assert channel.persisted_when_acked == [1, 1]
    assert channel.nacks == []
    assert not worker.consume_one(channel)


def test_notification_worker_retries_transient_delivery_then_emits_success(db_session):
    event = _event()
    row, _ = register_event_deliveries(db_session, event)
    row.max_attempts = 2
    db_session.commit()
    session_factory = _session_factory(db_session)
    now = [datetime.utcnow() + timedelta(seconds=2)]

    class Provider:
        calls = 0

        def send(self, **kwargs):
            self.calls += 1
            assert kwargs["tenant_id"] == event["tenant_id"]
            assert kwargs["recipient"]["email"] == "patient@example.test"
            if self.calls == 1:
                raise DeliveryError("provider_timeout", retryable=True)
            return DeliveryReceipt(provider="fake-email", provider_message_id="fake-1")

    provider = Provider()
    worker = NotificationsWorker(
        session_factory,
        providers={"email": provider},
        clock=lambda: now[0],
    )

    assert worker.dispatch_one()
    retry_state = _read_delivery(session_factory, row.id)
    assert retry_state["status"] == "queued"
    assert retry_state["attempts"] == 1
    assert retry_state["last_error"] == "provider_timeout"
    assert retry_state["available_at"] > now[0]

    now[0] = retry_state["available_at"] + timedelta(seconds=1)
    assert worker.dispatch_one()
    sent_state = _read_delivery(session_factory, row.id)
    assert sent_state["status"] == "sent"
    assert sent_state["attempts"] == 2
    assert sent_state["recipient_encrypted"] is None
    assert sent_state["payload_encrypted"] is None

    result = (
        db_session.query(OutboxEvent)
        .filter_by(event_type="NotificationDeliverySucceeded")
        .one()
    )
    assert result.envelope["payload"]["source_event_id"] == event["event_id"]


def test_terminal_provider_failure_emits_result_event_without_raw_error(db_session):
    event = _event()
    row, _ = register_event_deliveries(db_session, event)
    row.max_attempts = 1
    db_session.commit()
    session_factory = _session_factory(db_session)
    now = datetime.utcnow() + timedelta(seconds=2)

    class Provider:
        def send(self, **kwargs):
            raise DeliveryError("recipient_rejected", retryable=False)

    worker = NotificationsWorker(
        session_factory,
        providers={"email": Provider()},
        clock=lambda: now,
    )

    assert worker.dispatch_one()
    failed = _read_delivery(session_factory, row.id)
    assert failed["status"] == "failed"
    assert failed["last_error"] == "recipient_rejected"
    assert failed["recipient_encrypted"] is None
    result = (
        db_session.query(OutboxEvent)
        .filter_by(event_type="NotificationDeliveryFailed")
        .one()
    )
    assert result.envelope["payload"]["error_code"] == "recipient_rejected"
    assert "patient@example.test" not in json.dumps(result.envelope)


def test_whatsapp_adapter_uses_internal_provider_and_rejects_bad_tenant(monkeypatch):
    calls = []

    def fake_send(clinic_id, phone, message):
        calls.append((clinic_id, phone, message))
        return {"ok": True}

    monkeypatch.setattr(whatsapp, "send_whatsapp_result", fake_send)
    adapter = whatsapp.WhatsAppDeliveryAdapter()
    receipt = adapter.send(
        tenant_id="73",
        recipient={"phone": "+34600000001"},
        template_key="appointment_reminder",
        payload={"message": "Recordatorio de cita"},
    )

    assert receipt.provider == "whatsapp"
    assert calls == [(73, "+34600000001", "Recordatorio de cita")]
    with pytest.raises(DeliveryError, match="tenant_id_invalid"):
        adapter.send(
            tenant_id="clinic-opaque",
            recipient={"phone": "+34600000001"},
            template_key="appointment_reminder",
            payload={"message": "Recordatorio de cita"},
        )


def test_email_adapter_formats_clinic_time_and_escapes_legacy_template_values(monkeypatch):
    class EmailService:
        sent = None

        def send_consultation_confirmation(
            self, email, full_name, consultation, clinic_name, language="es", metadata=None
        ):
            self.sent = (email, full_name, consultation.scheduled_at, clinic_name, metadata)

    service = EmailService()
    monkeypatch.setattr(email_adapter, "get_email_service", lambda: service)

    receipt = email_adapter.EmailDeliveryAdapter().send(
        tenant_id="clinic-14",
        recipient={"email": "patient@example.test", "display_name": "<img src=x>"},
        template_key="AppointmentConfirmed",
        payload={
            "clinic_name": "<Clinic>",
            "specialty": "Cardiology",
            "appointment_start_at": "2026-12-14T10:00:00Z",
            "timezone": "Europe/Madrid",
        },
    )

    assert receipt.provider == "email"
    assert service.sent[:4] == (
        "patient@example.test",
        "&lt;img src=x&gt;",
        "14 de diciembre de 2026 a las 11:00",
        "&lt;Clinic&gt;",
    )
    assert service.sent[4]["recipient_type"] == "patient"
    assert service.sent[4]["clinic_id"] == "14"
    assert service.sent[4]["patient_email_hash"] == blind_index("patient@example.test")
    assert "patient@example.test" not in service.sent[4].values()


def test_email_adapter_blocks_a_patient_address_with_hard_bounce_status(
    db_session, test_patient
):
    test_patient.email_delivery_status = "bounced"
    test_patient.email_suppression_email_hash = test_patient.email_hash
    db_session.commit()

    adapter = email_adapter.EmailDeliveryAdapter()
    with pytest.raises(DeliveryError, match="patient_email_suppressed"):
        adapter.send(
            tenant_id=str(test_patient.clinic_id),
            recipient={"email": test_patient.email, "display_name": test_patient.full_name},
            template_key="appointment_confirmation",
            payload={
                "clinic_name": "Test Clinic",
                "appointment_start_at": "2026-12-15T12:00:00Z",
                "timezone": "UTC",
            },
        )