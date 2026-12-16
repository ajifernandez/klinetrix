import base64
from datetime import datetime

from app.api import webhooks
from app.core.config import get_settings
from app.core.security import blind_index
from app.api.rgpd import _build_patient_json
from app.models.postmark import PostmarkWebhookReceipt
from app.models.user import Patient
from tests.test_clinic_ops import H, world  # noqa: F401


def _basic_auth(username: str, password: str) -> dict[str, str]:
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def _postmark_event(patient, *, record_type: str, message_id: str, type_code: int | None = None):
    body = {
        "RecordType": record_type,
        "MessageID": message_id,
        "Email": patient.email,
        "Metadata": {
            "recipient_type": "patient",
            "clinic_id": str(patient.clinic_id),
            "patient_id": str(patient.id),
            "patient_email_hash": blind_index(patient.email),
        },
        "BouncedAt": "2026-12-15T10:00:00Z",
        "Type": "HardBounce" if type_code == 1 else "Transient",
    }
    if type_code is not None:
        body["TypeCode"] = type_code
        body["Inactive"] = type_code == 1
    return body


def configure_webhook_auth(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "POSTMARK_WEBHOOK_USERNAME", "postmark-user")
    monkeypatch.setattr(settings, "POSTMARK_WEBHOOK_PASSWORD", "x" * 48)
    monkeypatch.setattr(webhooks, "WEBHOOK_SECRET", "legacy-secret")
    return _basic_auth("postmark-user", "x" * 48)


def test_postmark_hard_bounce_suppresses_patient_and_duplicate_is_idempotent(
    client, db_session, test_patient, monkeypatch
):
    auth = configure_webhook_auth(monkeypatch)
    event = _postmark_event(test_patient, record_type="Bounce", message_id="pm-hard-1", type_code=1)
    headers = {**auth, "X-PM-Webhook-Trace-Id": "trace-hard-1"}

    response = client.post("/api/v1/webhooks/postmark", json=event, headers=headers)
    assert response.status_code == 200, response.text
    db_session.refresh(test_patient)
    assert test_patient.email_delivery_status == "bounced"
    assert test_patient.email_suppression_reason == "hard_bounce"
    assert test_patient.email_is_suppressed is True

    duplicate = client.post("/api/v1/webhooks/postmark", json=event, headers=headers)
    assert duplicate.status_code == 200
    assert duplicate.json()["status"] == "duplicate"
    assert db_session.query(PostmarkWebhookReceipt).filter_by(message_id="pm-hard-1").count() == 1


def test_postmark_complaint_is_recorded_and_legacy_secret_does_not_override_basic_auth(
    client, db_session, test_patient, monkeypatch
):
    auth = configure_webhook_auth(monkeypatch)
    event = _postmark_event(test_patient, record_type="SpamComplaint", message_id="pm-complaint-1")
    headers = {**auth, "X-PM-Webhook-Trace-Id": "trace-complaint-1"}

    response = client.post("/api/v1/webhooks/postmark", json=event, headers=headers)
    assert response.status_code == 200, response.text
    db_session.refresh(test_patient)
    assert test_patient.email_delivery_status == "complained"
    assert test_patient.email_suppression_reason == "spam_complaint"
    assert test_patient.email_is_suppressed is True

    rejected = client.post(
        "/api/v1/webhooks/postmark",
        json=event,
        headers={"X-Postmark-Secret": "legacy-secret"},
    )
    assert rejected.status_code == 403


def test_postmark_delivery_updates_patient_status_and_soft_bounce_does_not_suppress(
    client, db_session, test_patient, monkeypatch
):
    auth = configure_webhook_auth(monkeypatch)
    delivery = _postmark_event(test_patient, record_type="Delivery", message_id="pm-delivery-1")
    response = client.post(
        "/api/v1/webhooks/postmark",
        json=delivery,
        headers={**auth, "X-PM-Webhook-Trace-Id": "trace-delivery-1"},
    )
    assert response.status_code == 200, response.text
    db_session.refresh(test_patient)
    assert test_patient.email_delivery_status == "delivered"
    assert test_patient.email_last_delivered_at is not None

    soft_bounce = _postmark_event(test_patient, record_type="Bounce", message_id="pm-soft-1", type_code=4)
    response = client.post(
        "/api/v1/webhooks/postmark",
        json=soft_bounce,
        headers={**auth, "X-PM-Webhook-Trace-Id": "trace-soft-1"},
    )
    assert response.status_code == 200, response.text
    db_session.refresh(test_patient)
    assert test_patient.email_delivery_status == "bounced"
    assert test_patient.email_is_suppressed is False


def test_reception_can_correct_bounced_email_and_duplicate_emails_are_rejected(client, world):
    db = world["db"]
    patient = world["pat_a"]
    other_patient = Patient(
        full_name="Duplicate Email Patient",
        email="existing.patient@example.com",
        clinic_id=patient.clinic_id,
    )
    db.add(other_patient)
    db.commit()
    patient.email_delivery_status = "bounced"
    patient.email_bounced_at = datetime.utcnow()
    patient.email_bounce_type = "HardBounce"
    patient.email_suppressed_at = datetime.utcnow()
    patient.email_suppression_reason = "hard_bounce"
    patient.email_suppression_email_hash = patient.email_hash
    db.commit()

    updated = client.patch(
        f"/api/v1/admin/patients/{patient.id}",
        headers=H(world["owner_a"]),
        json={"email": "paciente.actualizado@example.com"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["email"] == "paciente.actualizado@example.com"
    assert updated.json()["email_delivery_status"] == "unknown"
    assert updated.json()["email_is_suppressed"] is False

    duplicate = client.patch(
        f"/api/v1/admin/patients/{patient.id}",
        headers=H(world["owner_a"]),
        json={"email": other_patient.email},
    )
    assert duplicate.status_code == 409


def test_rgpd_portability_includes_email_status_without_exposing_hash(db_session, test_patient):
    test_patient.email_delivery_status = "complained"
    test_patient.email_complained_at = datetime.utcnow()
    test_patient.email_suppressed_at = datetime.utcnow()
    test_patient.email_suppression_reason = "spam_complaint"
    test_patient.email_suppression_email_hash = test_patient.email_hash
    db_session.commit()

    exported = _build_patient_json(test_patient, [], [], [], [], [], [], [])
    patient_data = exported["paciente"]
    assert patient_data["estado_entrega_email"] == "complained"
    assert patient_data["email_suprimido"] is True
    assert patient_data["email_motivo_supresion"] == "spam_complaint"
    assert "email_suppression_email_hash" not in patient_data


def test_clinic_postmark_token_is_write_only_and_sender_emails_are_validated(client, world):
    db = world["db"]
    clinic = world["a"]
    clinic.postmark_server_token = "s" * 48
    db.commit()
    headers = H(world["owner_a"])

    current = client.get("/api/v1/clinic/settings", headers=headers)
    assert current.status_code == 200
    assert current.json()["postmark_server_token_configured"] is True
    assert "postmark_server_token" not in current.json()

    updated = client.patch(
        "/api/v1/clinic/settings",
        headers=headers,
        json={"from_email": "facturacion@example.com", "reply_to_email": "soporte@example.com"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["postmark_server_token_configured"] is True
    assert "postmark_server_token" not in updated.json()

    invalid = client.patch(
        "/api/v1/clinic/settings",
        headers=headers,
        json={"from_email": "not-an-email"},
    )
    assert invalid.status_code == 422