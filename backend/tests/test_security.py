"""Unit tests for core/security.py - password hashing, JWT tokens, encryption."""
import os
from datetime import datetime, timedelta

import pytest
from jose import jwt

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decrypt_data,
    encrypt_data,
    get_password_hash,
    verify_password,
    settings,
)


class TestPasswordHashing:
    """Tests for password hashing functions."""

    def test_hash_password(self):
        """Hashed password should not equal plain text."""
        password = "mysecretpassword"
        hashed = get_password_hash(password)
        assert hashed != password
        assert hashed.startswith("$pbkdf2") or hashed.startswith("$2b$") or hashed.startswith("$2a$")

    def test_verify_correct_password(self):
        """Correct password should verify successfully."""
        password = "mysecretpassword"
        hashed = get_password_hash(password)
        assert verify_password(password, hashed) is True

    def test_verify_wrong_password(self):
        """Wrong password should fail verification."""
        password = "mysecretpassword"
        wrong_password = "wrongpassword"
        hashed = get_password_hash(password)
        assert verify_password(wrong_password, hashed) is False

    def test_hash_uniqueness(self):
        """Same password should produce different hashes (salt)."""
        password = "mysecretpassword"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)
        assert hash1 != hash2
        # Both should verify
        assert verify_password(password, hash1)
        assert verify_password(password, hash2)


class TestJWT:
    """Tests for JWT token creation and validation."""

    def test_create_access_token(self):
        """Access token should be created with correct type."""
        token = create_access_token(data={"sub": "123"})
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        assert payload["sub"] == "123"
        assert payload["type"] == "access"
        assert "exp" in payload

    def test_access_token_expiration(self):
        """Access token should expire after configured minutes."""
        token = create_access_token(data={"sub": "123"})
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        exp = datetime.utcfromtimestamp(payload["exp"])
        now = datetime.utcnow()
        assert exp > now
        assert exp - now <= timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES + 1)

    def test_create_refresh_token(self):
        """Refresh token should be created with correct type."""
        token = create_refresh_token(data={"sub": "123"})
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        assert payload["sub"] == "123"
        assert payload["type"] == "refresh"

    def test_refresh_token_longer_expiration(self):
        """Refresh token should have longer expiration than access token."""
        access_token = create_access_token(data={"sub": "123"})
        refresh_token = create_refresh_token(data={"sub": "123"})

        access_payload = jwt.decode(access_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        refresh_payload = jwt.decode(refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])

        access_exp = datetime.fromtimestamp(access_payload["exp"])
        refresh_exp = datetime.fromtimestamp(refresh_payload["exp"])
        assert refresh_exp > access_exp

    def test_token_with_custom_expiration(self):
        """Token should respect custom expiration delta."""
        custom_delta = timedelta(minutes=60)
        token = create_access_token(data={"sub": "456"}, expires_delta=custom_delta)
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        exp = datetime.utcfromtimestamp(payload["exp"])
        now = datetime.utcnow()
        assert exp - now <= timedelta(minutes=61)


class TestEncryption:
    """Tests for PII encryption/decryption."""

    def test_encrypt_decrypt_roundtrip(self):
        """Encrypted data should decrypt to original value."""
        original = "Juan García"
        encrypted = encrypt_data(original)
        assert encrypted is not None
        assert encrypted != original
        decrypted = decrypt_data(encrypted)
        assert decrypted == original

    def test_encrypt_email(self):
        """Email should be encrypted and decrypted correctly."""
        email = "patient@example.com"
        encrypted = encrypt_data(email)
        assert decrypt_data(encrypted) == email

    def test_encrypt_phone(self):
        """Phone number should be encrypted and decrypted correctly."""
        phone = "612345678"
        encrypted = encrypt_data(phone)
        assert decrypt_data(encrypted) == phone

    def test_encrypt_none_returns_none(self):
        """Encrypting None should return None."""
        assert encrypt_data(None) is None

    def test_decrypt_none_returns_none(self):
        """Decrypting None should return None."""
        assert decrypt_data(None) is None

    def test_encrypt_different_values(self):
        """Same value encrypted twice should produce different ciphertexts."""
        value = "test data"
        enc1 = encrypt_data(value)
        enc2 = encrypt_data(value)
        assert enc1 != enc2
        assert decrypt_data(enc1) == value
        assert decrypt_data(enc2) == value
