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
