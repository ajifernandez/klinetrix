import asyncio
from pathlib import Path

import pytest
import yaml
from fastapi import HTTPException

from app.api import signup
from app.core.config import Settings, get_settings


def _set_production_env(monkeypatch, **overrides):
    monkeypatch.setattr(Settings, "ENV", "production")
    values = {
        "SECRET_KEY": "s" * 40,
        "ENCRYPTION_KEY": "e" * 44,
        "EMAIL_PROVIDER": "postmark",
        "POSTMARK_SERVER_TOKEN": "postmark-test-token",
        "SENDGRID_FROM_EMAIL": "beta@familia-jimenez.es",
        "PAYMENTS_ENABLED": "0",
        "STRIPE_SECRET_KEY": "",
        "TURNSTILE_REQUIRED": "1",
        "TURNSTILE_SITE_KEY": "turnstile-site-key",
        "TURNSTILE_SECRET_KEY": "turnstile-secret-key",
    }
    for key, value in {**values, **overrides}.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()


def test_production_public_signup_requires_turnstile_credentials(monkeypatch):
    _set_production_env(
        monkeypatch,
        TURNSTILE_SITE_KEY="",
        TURNSTILE_SECRET_KEY="",
    )

    try:
        with pytest.raises(RuntimeError, match="TURNSTILE"):
            get_settings()
    finally:
        get_settings.cache_clear()


def test_turnstile_verification_fails_closed_when_cloudflare_unavailable(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "TURNSTILE_SECRET_KEY", "configured-secret")

    class UnavailableClient:
        def __init__(self, timeout):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, *args, **kwargs):
            raise signup.httpx.TimeoutException("Cloudflare unavailable")

    monkeypatch.setattr(signup.httpx, "Client", UnavailableClient)

    with pytest.raises(HTTPException) as exc:
        signup._verify_turnstile("valid-looking-token")

    assert exc.value.status_code == 503


def test_public_signup_rejects_missing_turnstile_token(client, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "TURNSTILE_SECRET_KEY", "configured-secret")
    signup._hits.clear()

    response = client.post(
        "/api/v1/public/signup",
        headers={"X-Workstation-ID": "e2e-browser-profile-00000000000000000000000000000000"},
        json={
            "clinic_name": "Turnstile Clinic",
            "owner_name": "Demo Owner",
            "email": "turnstile@test.es",
            "password": "valid-demo-password",
            "demo_data": False,
        },
    )

    assert response.status_code == 400
    assert "verificación" in response.json()["detail"]


def test_production_email_service_never_falls_back_to_dev(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("EMAIL_PROVIDER", "postmark")
    monkeypatch.delenv("POSTMARK_SERVER_TOKEN", raising=False)

    from app.services.email import get_email_service

    with pytest.raises(RuntimeError, match="Postmark"):
        get_email_service()


def test_production_rejects_live_stripe_and_accepts_disabled_payments(monkeypatch):
    _set_production_env(monkeypatch, STRIPE_SECRET_KEY="sk_live_do_not_use")
    monkeypatch.setenv("PAYMENTS_ENABLED", "1")
    try:
        with pytest.raises(RuntimeError, match="test-mode"):
            get_settings()
    finally:
        get_settings.cache_clear()

    _set_production_env(monkeypatch, STRIPE_SECRET_KEY="", PAYMENTS_ENABLED="0")
    try:
        assert get_settings().ENV == "production"
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize("compose_name", ["compose.yaml", "docker-compose.dockge.yml"])
def test_beta_compose_wires_explicit_public_signup_and_postmark(compose_name):
    repo_root = Path(__file__).resolve().parents[2]
    compose = yaml.safe_load((repo_root / compose_name).read_text())
    backend_env = compose["services"]["backend"]["environment"]
    backend_env = dict(item.split("=", 1) for item in backend_env)
    dockge_pins_defaults = compose_name == "docker-compose.dockge.yml"
    expected_backend_env = {
        "ENV": "production" if dockge_pins_defaults else "${ENV:-production}",
        "SELF_SIGNUP": "1" if dockge_pins_defaults else "${SELF_SIGNUP:-1}",
        "SEED_DEMO_DATA": "0" if dockge_pins_defaults else "${SEED_DEMO_DATA:-0}",
        "AUTO_CREATE_TABLES": (
            "1" if dockge_pins_defaults else "${AUTO_CREATE_TABLES:-1}"
        ),
        "EMAIL_PROVIDER": (
            "postmark" if dockge_pins_defaults else "${EMAIL_PROVIDER:-postmark}"
        ),
        "TURNSTILE_REQUIRED": (
            "1" if dockge_pins_defaults else "${TURNSTILE_REQUIRED:-1}"
        ),
        "PAYMENTS_ENABLED": (
            "0" if dockge_pins_defaults else "${PAYMENTS_ENABLED:-0}"
        ),
        "FRONTEND_BASE_URL": (
            "https://telemed.familia-jimenez.es"
            if dockge_pins_defaults
            else "${FRONTEND_BASE_URL:-https://telemed.familia-jimenez.es}"
        ),
        "CORS_ORIGINS": (
            "https://telemed.familia-jimenez.es"
            if dockge_pins_defaults
            else "${CORS_ORIGINS:-https://telemed.familia-jimenez.es}"
        ),
        "JITSI_DOMAIN": "${JITSI_DOMAIN:-meet.familia-jimenez.es}",
        "PLATFORM_INFO_EMAIL": "${PLATFORM_INFO_EMAIL:-info@telemed.familia-jimenez.es}",
        "PLATFORM_BILLING_EMAIL": "${PLATFORM_BILLING_EMAIL:-facturacion@telemed.familia-jimenez.es}",
        "PUBLIC_APP_URL": (
            "https://telemed.familia-jimenez.es"
            if dockge_pins_defaults
            else "${PUBLIC_APP_URL:-https://telemed.familia-jimenez.es}"
        ),
    }
    for key, value in expected_backend_env.items():
        assert backend_env[key] == value

    assert backend_env["POSTMARK_SERVER_TOKEN"] == "${POSTMARK_SERVER_TOKEN:-}"
    assert backend_env["SENDGRID_FROM_EMAIL"] == "${SENDGRID_FROM_EMAIL:-}"
    assert backend_env["FORWARDED_ALLOW_IPS"] == "${FORWARDED_ALLOW_IPS:-*}"

    frontend_build_args = compose["services"]["frontend"]["build"]["args"]
    assert (
        frontend_build_args["NEXT_PUBLIC_TURNSTILE_SITE_KEY"]
        == "${TURNSTILE_SITE_KEY:-}"
    )
    expected_turnstile_required = (
        "1" if dockge_pins_defaults else "${TURNSTILE_REQUIRED:-1}"
    )
    assert (
        frontend_build_args["NEXT_PUBLIC_TURNSTILE_REQUIRED"]
        == expected_turnstile_required
    )
    assert frontend_build_args["NEXT_PUBLIC_JITSI_DOMAIN"] == (
        "${JITSI_DOMAIN:-meet.familia-jimenez.es}"
    )

    jitsi_web_env = compose["services"]["jitsi-web"]["environment"]
    jitsi_web_env = dict(item.split("=", 1) for item in jitsi_web_env)
    assert jitsi_web_env["PUBLIC_URL"] == "${JITSI_PUBLIC_URL:-https://meet.familia-jimenez.es}"

    jvb_env = compose["services"]["jvb"]["environment"]
    jvb_env = dict(item.split("=", 1) for item in jvb_env)
    assert jvb_env["JVB_ADVERTISE_IPS"] == "${JVB_ADVERTISE_IPS:-}"


def test_disabled_payments_use_fake_gateway_without_calling_stripe(monkeypatch):
    from app.services import gateway

    monkeypatch.setattr(gateway, "_override", None)
    monkeypatch.setenv("PAYMENTS_ENABLED", "0")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_configured-but-disabled")

    assert isinstance(gateway.get_gateway(), gateway.FakeGateway)
    assert gateway.is_live() is False


def test_patient_checkout_endpoint_is_blocked_when_payments_are_disabled(monkeypatch):
    from app.api.payments import create_checkout_session

    monkeypatch.setenv("PAYMENTS_ENABLED", "0")

    with pytest.raises(HTTPException) as exc:
        create_checkout_session(None, None, None)

    assert exc.value.status_code == 503


def test_stripe_webhook_is_blocked_when_payments_are_disabled(monkeypatch):
    from starlette.requests import Request

    from app.api.webhooks import stripe_saas_webhook

    monkeypatch.setenv("PAYMENTS_ENABLED", "0")

    async def invoke():
        request = Request({"type": "http", "headers": []}, lambda: None)
        with pytest.raises(HTTPException) as exc:
            await stripe_saas_webhook(request, "", None)
        return exc.value.status_code

    assert asyncio.run(invoke()) == 503


def test_startup_never_seeds_demo_data_into_an_existing_clinic(monkeypatch):
    from app import main

    calls = []
    monkeypatch.setattr(main.settings, "SEED_DEMO_DATA", True)
    for name in (
        "_create_tables",
        "_seed_default_plan",
        "_ensure_free_plan",
        "_seed_addons",
        "_assign_plan_to_clinic",
        "_backfill_tenancy",
    ):
        monkeypatch.setattr(main, name, lambda: None)
    monkeypatch.setattr(main, "_seed_commercial_demo", lambda: calls.append("commercial"))
    monkeypatch.setattr(main, "_seed_clinic_defaults", lambda: calls.append("clinic-defaults"))
    monkeypatch.setenv("REMINDERS_ENABLED", "0")
    monkeypatch.setenv("WHATSAPP_QUEUE_ENABLED", "0")

    async def run_lifespan():
        async with main.lifespan(main.app):
            pass

    asyncio.run(run_lifespan())

    assert calls == []