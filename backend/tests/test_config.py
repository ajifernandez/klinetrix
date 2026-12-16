"""Tests for core/config.py - settings validation."""
import os

import pytest

from app.core.config import Settings, get_settings


class TestSettingsValidation:
    """Tests for settings validation logic."""

    def _clear_cache(self):
        """Clear the lru_cache so get_settings() re-evaluates."""
        get_settings.cache_clear()

    def test_missing_secret_key_fails(self, monkeypatch):
        """App should fail if SECRET_KEY is not set."""
        monkeypatch.delenv("SECRET_KEY", raising=False)
        self._clear_cache()
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            get_settings()

    def test_missing_encryption_key_fails(self, monkeypatch):
        """App should fail if ENCRYPTION_KEY is not set."""
        monkeypatch.setenv("SECRET_KEY", "valid-test-key-123456789012345678901234567890")
        monkeypatch.delenv("ENCRYPTION_KEY", raising=False)
        self._clear_cache()
        with pytest.raises(RuntimeError, match="ENCRYPTION_KEY"):
            get_settings()

    def test_placeholder_secret_key_fails(self, monkeypatch):
        """App should fail if SECRET_KEY has a placeholder value."""
        monkeypatch.setenv("SECRET_KEY", "your-secret-key-keep-it-secret")
        monkeypatch.setenv("ENCRYPTION_KEY", "valid-fernet-key-test")
        self._clear_cache()
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            get_settings()

    def test_valid_settings_succeed(self, monkeypatch):
        """Valid settings should not raise."""
        monkeypatch.setenv("SECRET_KEY", "valid-test-secret-key-12345678901234567890123456")
        monkeypatch.setenv("ENCRYPTION_KEY", "valid-fernet-key-test")
        self._clear_cache()
        settings = get_settings()
        assert settings.SECRET_KEY == "valid-test-secret-key-12345678901234567890123456"

    def test_default_algorithm(self):
        """Default algorithm should be HS256."""
        settings = get_settings()
        assert settings.ALGORITHM == "HS256"

    def test_default_token_expiration(self):
        """Default access token expiration should be 30 minutes."""
        settings = get_settings()
        assert settings.ACCESS_TOKEN_EXPIRE_MINUTES == 30

    def test_refresh_token_expiration(self):
        """Default refresh token expiration should be 7 days."""
        settings = get_settings()
        assert settings.REFRESH_TOKEN_EXPIRE_DAYS == 7


def test_production_rejects_short_secret_key(monkeypatch):
    monkeypatch.setattr(Settings, "ENV", "production")  # class attr is read at import time
    monkeypatch.setenv("SECRET_KEY", "short")
    monkeypatch.setenv("ENCRYPTION_KEY", "x" * 44)
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="at least 32"):
        get_settings()
    get_settings.cache_clear()


@pytest.mark.parametrize("name", ["compose.yaml", "docker-compose.dockge.yml"])
def test_compose_backend_defaults_to_production_env(name):
    """Dev-only features (dev-reset, /api/docs) must be off unless ENV is explicitly overridden."""
    import pathlib

    import yaml

    path = pathlib.Path(__file__).resolve().parents[2] / name
    env = yaml.safe_load(path.read_text())["services"]["backend"]["environment"]
    pairs = dict(e.split("=", 1) for e in env) if isinstance(env, list) else env
    expected_env = (
        "production" if name == "docker-compose.dockge.yml" else "${ENV:-production}"
    )
    assert pairs["ENV"] == expected_env


@pytest.mark.parametrize("name", ["compose.yaml", "docker-compose.dockge.yml"])
def test_prosody_has_jitsi_websocket_dns_alias(name):
    import pathlib

    import yaml

    path = pathlib.Path(__file__).resolve().parents[2] / name
    compose = yaml.safe_load(path.read_text())
    aliases = compose["services"]["prosody"]["networks"]["telemed_net"]["aliases"]

    assert "xmpp.meet.jitsi" in aliases


@pytest.mark.parametrize("name", ["compose.yaml", "docker-compose.dockge.yml"])
def test_jitsi_colibri_websocket_uses_resolvable_bridge(name):
    import pathlib

    import yaml

    path = pathlib.Path(__file__).resolve().parents[2] / name
    compose = yaml.safe_load(path.read_text())
    web_environment = dict(
        item.split("=", 1)
        for item in compose["services"]["jitsi-web"]["environment"]
    )
    jvb_environment = dict(
        item.split("=", 1) for item in compose["services"]["jvb"]["environment"]
    )

    assert web_environment["ENABLE_COLIBRI_WEBSOCKET"] == "1"
    assert web_environment["COLIBRI_WEBSOCKET_PORT"] == "9090"
    assert jvb_environment["ENABLE_COLIBRI_WEBSOCKET"] == "1"
    assert jvb_environment["JVB_WS_SERVER_ID"] == "jvb"
    assert jvb_environment["JVB_WS_DOMAIN"] == "${JITSI_DOMAIN:-meet.familia-jimenez.es}"


def _prod(monkeypatch, **env):
    monkeypatch.setattr(Settings, "ENV", "production")
    base = {
        "SECRET_KEY": "k" * 40,
        "ENCRYPTION_KEY": "x" * 44,
        "EMAIL_PROVIDER": "dev",
        "SENDGRID_FROM_EMAIL": "noreply@familia-jimenez.es",
        "PAYMENTS_ENABLED": "1",
        "STRIPE_SECRET_KEY": "",
        "TURNSTILE_REQUIRED": "0",
    }
    for k in ("POSTMARK_SERVER_TOKEN", "SMTP_USER", "SMTP_PASSWORD", "SENDGRID_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    for k, v in {**base, **env}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()


def test_production_fails_closed_without_email_and_stripe(monkeypatch):
    _prod(monkeypatch)
    with pytest.raises(RuntimeError) as e:
        get_settings()
    assert "email provider" in str(e.value) and "PAYMENTS_ENABLED" in str(e.value)
    get_settings.cache_clear()


def test_production_starts_with_real_email_and_stripe(monkeypatch):
    _prod(
        monkeypatch,
        EMAIL_PROVIDER="postmark",
        POSTMARK_SERVER_TOKEN="tok",
        POSTMARK_WEBHOOK_USERNAME="test-postmark-webhook",
        POSTMARK_WEBHOOK_PASSWORD="t" * 40,
        STRIPE_SECRET_KEY="sk_test_abc",
        TURNSTILE_SITE_KEY="test-site-key",
        TURNSTILE_SECRET_KEY="test-secret-key",
    )
    assert get_settings().ENV == "production"
    get_settings.cache_clear()


@pytest.mark.parametrize("name", ["compose.yaml", "docker-compose.dockge.yml"])
def test_compose_seed_demo_off_by_default_and_email_vars_wired(name):
    import pathlib

    import yaml

    env = yaml.safe_load((pathlib.Path(__file__).resolve().parents[2] / name).read_text())["services"]["backend"]["environment"]
    pairs = dict(e.split("=", 1) for e in env)
    expected_seed_demo = (
        "0" if name == "docker-compose.dockge.yml" else "${SEED_DEMO_DATA:-0}"
    )
    assert pairs["SEED_DEMO_DATA"] == expected_seed_demo
    assert pairs["PLATFORM_INFO_EMAIL"] == "${PLATFORM_INFO_EMAIL:-noreply@klinetrix.es}"
    assert pairs["PLATFORM_BILLING_EMAIL"] == "${PLATFORM_BILLING_EMAIL:-facturacion@klinetrix.es}"
    assert pairs["APP_LEGAL_NAME"] == "${APP_LEGAL_NAME:-Agustín Jiménez Fernández}"
    assert pairs["APP_LEGAL_TAX_ID"] == "${APP_LEGAL_TAX_ID:-74719636L}"
    for k in ("EMAIL_PROVIDER", "POSTMARK_SERVER_TOKEN", "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"):
        assert k in pairs, f"{k} not passed to backend in {name}"
