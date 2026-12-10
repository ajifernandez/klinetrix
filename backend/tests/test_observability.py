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
    monkeypatch.setenv("VIDEO_PROVIDER", "jitsi")
    monkeypatch.setenv("JITSI_DOMAIN", "meet.example")
    monkeypatch.setenv("JITSI_HEALTH_URL", "http://127.0.0.1:9/")  # nothing listens
    monkeypatch.setattr("app.api.monitoring._REACH_CACHE", {})
    assert _service(client, "Video (Jitsi)")["status"] == "error"


def test_status_reports_livekit_signaling_without_claiming_media_is_healthy(client, monkeypatch):
    monkeypatch.setenv("VIDEO_PROVIDER", "livekit")
    monkeypatch.setattr("app.api.monitoring._tcp_reachable", lambda url: True)

    service = _service(client, "Video (LiveKit)")

    assert service["status"] == "operational"
    assert "no valida medios WebRTC" in service["detail"]
    services = client.get("/api/v1/monitoring/status").json()["services"]
    assert not any(item["name"] == "Video (Jitsi)" for item in services)


def test_status_marks_disabled_video_as_disabled(client, monkeypatch):
    monkeypatch.setenv("VIDEO_PROVIDER", "disabled")

    service = _service(client, "Videoconsulta")

    assert service["status"] == "disabled"


def test_status_explains_redis_memory_fallback(client, monkeypatch):
    class MemoryFallback:
        is_redis = False

        @staticmethod
        def health_status():
            return {
                "status": "degraded",
                "detail": "Redis no está configurado; se usa memoria local.",
                "recommendation": "Configura Redis si necesitas estado compartido.",
            }

    monkeypatch.setattr("app.services.redis_store.store", MemoryFallback())
    service = _service(client, "Redis")

    assert service["status"] == "degraded"
    assert service["detail"] == "Redis no está configurado; se usa memoria local."
    assert service["recommendation"] == "Configura Redis si necesitas estado compartido."


def test_status_marks_intentionally_disabled_payments_as_disabled(client, monkeypatch):
    monkeypatch.setenv("PAYMENTS_ENABLED", "0")

    service = _service(client, "Pagos (Stripe)")

    assert service["status"] == "disabled"
    assert "desactivados intencionadamente" in service["detail"]
    assert "no procesa cargos" in service["detail"]


def test_status_explains_missing_stripe_test_key(client, monkeypatch):
    monkeypatch.setenv("PAYMENTS_ENABLED", "1")
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)

    service = _service(client, "Pagos (Stripe)")

    assert service["status"] == "degraded"
    assert service["detail"]
    assert service["recommendation"]


def test_status_reports_stripe_test_mode_without_leaking_key(client, monkeypatch):
    stripe_key = "sk" + "_test_" + "unit_test_only"
    monkeypatch.setenv("PAYMENTS_ENABLED", "1")
    monkeypatch.setenv("STRIPE_SECRET_KEY", stripe_key)

    service = _service(client, "Pagos (Stripe)")

    assert service["status"] == "operational"
    assert "no se realizan cobros reales" in service["detail"]
    assert "no se comprueba" in service["detail"]
    assert stripe_key not in str(service)


def test_redis_health_distinguishes_unconfigured_and_unavailable_fallback():
    from app.services.redis_store import RedisStore

    store = RedisStore()
    unconfigured = store.health_status()
    assert unconfigured["status"] == "degraded"
    assert "no está configurado" in unconfigured["detail"]

    class UnavailableRedis:
        @staticmethod
        def ping():
            raise RuntimeError("redis://private-user:private-password@redis:6379")

    unavailable_store = RedisStore()
    unavailable_store._redis_configured = True
    unavailable_store._redis = UnavailableRedis()
    unavailable = unavailable_store.health_status()
    assert unavailable["status"] == "degraded"
    assert "no responde" in unavailable["detail"]
    assert "private-password" not in str(unavailable)

    class HealthyRedis:
        @staticmethod
        def ping():
            return True

    healthy_store = RedisStore()
    healthy_store._redis_configured = True
    healthy_store._redis = HealthyRedis()
    healthy = healthy_store.health_status()
    assert healthy["status"] == "operational"


def test_startup_configures_the_imported_store_singleton(monkeypatch):
    import sys
    from types import SimpleNamespace

    from app.services import redis_store

    class RedisClient:
        @staticmethod
        def ping():
            return True

    monkeypatch.setitem(
        sys.modules,
        "redis",
        SimpleNamespace(from_url=lambda *args, **kwargs: RedisClient()),
    )
    initial_store = redis_store.RedisStore()
    monkeypatch.setattr(redis_store, "_store", initial_store)
    monkeypatch.setattr(redis_store, "store", initial_store)

    configured_store = redis_store.get_store("redis://redis:6379/0")

    assert configured_store is initial_store
    assert redis_store.store is configured_store
    assert configured_store.is_redis
    assert configured_store.health_status()["status"] == "operational"


def test_request_id_header_is_generated_and_echoed(client):
    r = client.get("/api/v1/version")
    assert len(r.headers["x-request-id"]) == 12
    r = client.get("/api/v1/version", headers={"X-Request-ID": "abc-123"})
    assert r.headers["x-request-id"] == "abc-123"
