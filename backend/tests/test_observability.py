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


def test_status_email_uses_real_env_names(client, monkeypatch):
    for k in ("POSTMARK_SERVER_TOKEN", "SMTP_USER", "SENDGRID_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("EMAIL_PROVIDER", "dev")
    assert _service(client, "Email")["status"] == "degraded"
    monkeypatch.setenv("EMAIL_PROVIDER", "sendgrid")
    monkeypatch.setenv("SENDGRID_API_KEY", "SG.x")
    assert _service(client, "Email")["status"] == "operational"


def test_status_jitsi_reports_unreachable(client, monkeypatch):
    monkeypatch.setenv("JITSI_DOMAIN", "meet.example")
    monkeypatch.setenv("JITSI_HEALTH_URL", "http://127.0.0.1:9/")  # nothing listens
    monkeypatch.setattr("app.api.monitoring._REACH_CACHE", {})
    assert _service(client, "Video (Jitsi)")["status"] == "error"
