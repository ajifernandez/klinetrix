def test_api_health_ok_and_503_when_db_down(client, monkeypatch):
    from tests.conftest import TestingSessionLocal

    monkeypatch.setattr("app.main.SessionLocal", TestingSessionLocal)
    assert client.get("/api/health").json() == {"status": "ok"}

    class Boom:
        def __enter__(self):
            raise RuntimeError("db down")

        def __exit__(self, *a):
            return False

    monkeypatch.setattr("app.main.SessionLocal", lambda: Boom())
    assert client.get("/api/health").status_code == 503


def _service(client, name):
    return next(s for s in client.get("/api/v1/monitoring/status").json()["services"] if s["name"] == name)


def test_status_email_mirrors_provider_selection(client, monkeypatch):
    for k in ("POSTMARK_SERVER_TOKEN", "SMTP_USER", "SMTP_PASSWORD", "SENDGRID_API_KEY", "SENDGRID_FROM_EMAIL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("EMAIL_PROVIDER", "dev")
    assert _service(client, "Email")["status"] == "degraded"
    # smtp selected, password missing, but a Postmark token exists: get_email_service() falls back to dev
    monkeypatch.setenv("EMAIL_PROVIDER", "smtp")
    monkeypatch.setenv("SMTP_USER", "u")
    monkeypatch.setenv("POSTMARK_SERVER_TOKEN", "t")
    assert _service(client, "Email")["status"] == "degraded"
    monkeypatch.setenv("SMTP_PASSWORD", "p")
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "notifications@familia-jimenez.es")
    assert _service(client, "Email")["status"] == "operational"


def test_status_jitsi_reports_unreachable(client, monkeypatch):
    monkeypatch.setenv("JITSI_DOMAIN", "meet.example")
    monkeypatch.setenv("JITSI_HEALTH_URL", "http://127.0.0.1:9/")  # nothing listens
    monkeypatch.setattr("app.api.monitoring._REACH_CACHE", {})
    assert _service(client, "Video (Jitsi)")["status"] == "error"


def test_request_id_header_is_generated_and_echoed(client):
    r = client.get("/api/v1/version")
    assert len(r.headers["x-request-id"]) == 12
    r = client.get("/api/v1/version", headers={"X-Request-ID": "abc-123"})
    assert r.headers["x-request-id"] == "abc-123"
