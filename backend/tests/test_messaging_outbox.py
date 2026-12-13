import json
from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest
from jsonschema import Draft202012Validator
from sqlalchemy.orm import sessionmaker

from app.messaging.contracts import (
    EVENT_SCHEMA_FILES,
    SCHEMA_DIR,
    InvalidDomainEvent,
    validate_event,
)
from app.messaging.events import create_event
from app.messaging.models import OutboxEvent
from app.messaging.outbox import enqueue_event
from app.messaging.relay import OutboxRelay
from app.models.clinic import Clinic


def _booking_event() -> dict:
    return create_event(
        event_type="BookingVerificationRequested",
        tenant_id="clinic-opaque-14",
        request_id="request-test-1",
        producer="clinical_management",
        payload={
            "appointment_id": "14",
            "recipient": {"email": "patient@example.test"},
            "clinic_name": "Test Clinic",
            "verification_url": "https://example.test/booking/verify/token",
            "expires_at": "2026-12-14T09:00:00Z",
            "appointment_start_at": "2026-12-14T10:00:00Z",
            "timezone": "Europe/Madrid",
            "locale": "es",
        },
    ).model_dump(mode="json", exclude_none=True)


def _persist_event(session_factory: sessionmaker) -> str:
    event = _booking_event()
    session = session_factory()
    try:
        enqueue_event(session, event)
        session.commit()
    finally:
        session.close()
    return event["event_id"]


def _outbox_state(session_factory: sessionmaker, event_id: str) -> dict:
    session = session_factory()
    try:
        row = session.query(OutboxEvent).filter_by(event_id=event_id).one_or_none()
        if row is None:
            return {}
        return {
            "attempts": row.attempts,
            "last_error": row.last_error,
            "next_attempt_at": row.next_attempt_at,
            "published_at": row.published_at,
        }
    finally:
        session.close()


def test_versioned_contract_accepts_payload_and_rejects_invalid_envelope():
    event = _booking_event()

    assert validate_event(event) is event

    missing_tenant = deepcopy(event)
    del missing_tenant["tenant_id"]
    with pytest.raises(InvalidDomainEvent):
        validate_event(missing_tenant)

    unsupported_version = deepcopy(event)
    unsupported_version["schema_version"] = 2
    with pytest.raises(InvalidDomainEvent):
        validate_event(unsupported_version)

    unsupported_type = deepcopy(event)
    unsupported_type["event_type"] = "UnknownEvent"
    with pytest.raises(InvalidDomainEvent):
        validate_event(unsupported_type)


def test_all_checked_in_event_schemas_are_valid_json_schemas():
    for schema_path in [
        SCHEMA_DIR / "envelope.v1.schema.json",
        *(SCHEMA_DIR / filename for filename in EVENT_SCHEMA_FILES.values()),
    ]:
        with schema_path.open(encoding="utf-8") as schema_file:
            Draft202012Validator.check_schema(json.load(schema_file))


def test_outbox_event_rolls_back_with_the_domain_transaction(db_session):
    db_session.add(Clinic(name="Atomicity Test Clinic"))
    enqueue_event(db_session, _booking_event())
    db_session.flush()

    assert db_session.query(Clinic).filter_by(name="Atomicity Test Clinic").count() == 1
    assert db_session.query(OutboxEvent).count() == 1
    db_session.rollback()
    assert db_session.query(Clinic).filter_by(name="Atomicity Test Clinic").count() == 0
    assert db_session.query(OutboxEvent).count() == 0


def test_outbox_enqueue_does_not_commit_the_callers_transaction(db_session):
    event = _booking_event()
    row = enqueue_event(db_session, event)
    db_session.flush()

    assert row.event_id == event["event_id"]
    assert row.published_at is None
    assert row.tenant_id == event["tenant_id"]
    assert not OutboxEvent.__table__.foreign_keys
    assert db_session.query(OutboxEvent).count() == 1


def test_outbox_relay_marks_only_confirmed_events_and_deduplicates(db_session):
    session_factory = sessionmaker(bind=db_session.get_bind())
    event_id = _persist_event(session_factory)

    class Publisher:
        def __init__(self):
            self.events = []

        def publish(self, event):
            self.events.append(event)

    publisher = Publisher()
    relay = OutboxRelay(
        session_factory,
        publisher,
        clock=lambda: datetime.now(timezone.utc) + timedelta(seconds=2),
    )

    assert relay.publish_batch() == 1
    assert relay.publish_batch() == 0
    assert len(publisher.events) == 1

    row = db_session.query(OutboxEvent).filter_by(event_id=event_id).one()
    assert row.published_at is not None
    assert row.attempts == 0


def test_outbox_retries_after_publish_failure_and_purges_expired_success(db_session):
    session_factory = sessionmaker(bind=db_session.get_bind())
    event_id = _persist_event(session_factory)
    now = [datetime.now(timezone.utc) + timedelta(seconds=2)]

    class Publisher:
        fail = True

        def publish(self, event):
            if self.fail:
                raise ConnectionError("broker unavailable")

    publisher = Publisher()
    relay = OutboxRelay(
        session_factory,
        publisher,
        retry_base_seconds=5,
        retry_max_seconds=20,
        clock=lambda: now[0],
    )

    assert relay.publish_batch() == 0
    failed_state = _outbox_state(session_factory, event_id)
    assert failed_state["attempts"] == 1
    assert failed_state["published_at"] is None
    assert failed_state["last_error"] == "ConnectionError"
    retry_at = failed_state["next_attempt_at"].replace(tzinfo=timezone.utc)
    assert retry_at >= now[0] + timedelta(seconds=5)

    publisher.fail = False
    now[0] = retry_at + timedelta(seconds=1)
    assert relay.publish_batch() == 1

    now[0] += timedelta(days=31)
    assert relay.purge_published() == 1
    assert _outbox_state(session_factory, event_id) == {}