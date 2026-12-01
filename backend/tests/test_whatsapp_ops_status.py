from datetime import datetime, timedelta

from app.models.extras import WhatsappMessageJob


def test_whatsapp_operations_status_is_superadmin_only(client, auth_headers):
    assert client.get("/api/v1/monitoring/status/whatsapp").status_code == 401
    assert client.get(
        "/api/v1/monitoring/status/whatsapp", headers=auth_headers
    ).status_code == 403


def test_whatsapp_operations_status_returns_safe_global_metrics(
    client, superadmin_auth_headers, test_clinic, db_session, monkeypatch
):
    from app.services import whatsapp_queue

    now = datetime.utcnow()
    db_session.add_all([
        WhatsappMessageJob(
            clinic_id=test_clinic.id,
            message_type="manual",
            status="queued",
            attempts=0,
            max_attempts=5,
            available_at=now,
            recipient_encrypted="secret-recipient",
            message_encrypted="secret-message",
            created_at=now,
            updated_at=now,
        ),
        WhatsappMessageJob(
            clinic_id=test_clinic.id,
            message_type="manual",
            status="processing",
            attempts=1,
            max_attempts=5,
            available_at=now,
            created_at=now,
            updated_at=now,
        ),
        WhatsappMessageJob(
            clinic_id=test_clinic.id,
            message_type="manual",
            status="failed",
            attempts=5,
            max_attempts=5,
            available_at=now,
            last_error="secret-error-detail",
            created_at=now,
            updated_at=now - timedelta(minutes=5),
        ),
        WhatsappMessageJob(
            clinic_id=test_clinic.id,
            message_type="manual",
            status="sent",
            attempts=1,
            max_attempts=5,
            available_at=now,
            sent_at=now - timedelta(minutes=2),
            created_at=now - timedelta(minutes=2),
            updated_at=now - timedelta(minutes=2),
        ),
    ])
    db_session.commit()
    monkeypatch.setattr(
        "app.api.monitoring._check_whatsapp_service",
        lambda: {"status": "operational", "detail": "Servicio disponible."},
    )
    monkeypatch.setattr(
        whatsapp_queue,
        "worker_health_status",
        lambda: {
            "enabled": True,
            "active": True,
            "state": "active",
            "last_heartbeat_at": now.isoformat(),
        },
    )

    response = client.get(
        "/api/v1/monitoring/status/whatsapp", headers=superadmin_auth_headers
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["service"]["status"] == "operational"
    assert payload["worker"]["active"] is True
    assert payload["queue"] == {
        "queued": 1,
        "processing": 1,
        "failed_last_24h": 1,
        "sent_last_24h": 1,
    }
    assert payload["last_success_at"] == (now - timedelta(minutes=2)).isoformat()
    assert "secret-recipient" not in str(payload)
    assert "secret-message" not in str(payload)
    assert "secret-error-detail" not in str(payload)


def test_whatsapp_worker_health_reports_disabled_and_stale_states(monkeypatch):
    from app.services import whatsapp_queue

    monkeypatch.setattr(whatsapp_queue, "_last_worker_heartbeat", None)
    monkeypatch.setenv("WHATSAPP_QUEUE_ENABLED", "0")
    assert whatsapp_queue.worker_health_status()["state"] == "disabled"

    monkeypatch.setenv("WHATSAPP_QUEUE_ENABLED", "1")
    assert whatsapp_queue.worker_health_status()["state"] == "stale"