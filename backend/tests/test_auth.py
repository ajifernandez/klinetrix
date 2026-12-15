"""Integration tests for auth endpoints."""
from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User


class TestAuthLogin:
    """Tests for /api/v1/auth/login."""

    def test_login_success(self, client: TestClient, test_doctor: User):
        """Login with valid credentials should return tokens."""
        response = client.post(
            "/api/v1/auth/login",
            headers={"X-Workstation-ID": "test-browser-profile"},
            json={"email": "doctor@test.com", "password": "password123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["dashboard_url"] == "/doctor"

    def test_login_wrong_password(self, client: TestClient, test_doctor: User):
        """Login with wrong password should return 401."""
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "doctor@test.com", "password": "wrongpassword"},
        )
        assert response.status_code == 401

    def test_login_nonexistent_user(self, client: TestClient):
        """Login with nonexistent email should return 401."""
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@test.com", "password": "password123"},
        )
        assert response.status_code == 401

    def test_login_inactive_user(self, db_session: Session, client: TestClient):
        """Inactive user should not be able to login."""
        from app.core.security import get_password_hash

        inactive = User(
            email="inactive@test.com",
            full_name="Inactive User",
            hashed_password=get_password_hash("password123"),
            is_active=False,
            role="specialist",
        )
        db_session.add(inactive)
        db_session.commit()

        response = client.post(
            "/api/v1/auth/login",
            json={"email": "inactive@test.com", "password": "password123"},
        )
        assert response.status_code == 400

    def test_login_updates_last_login(self, client: TestClient, test_doctor: User, db_session: Session):
        """Successful login should update last_login timestamp."""
        assert test_doctor.last_login is None
        client.post(
            "/api/v1/auth/login",
            headers={"X-Workstation-ID": "test-browser-profile"},
            json={"email": "doctor@test.com", "password": "password123"},
        )
        db_session.refresh(test_doctor)
        assert test_doctor.last_login is not None
        assert test_doctor.last_login <= datetime.utcnow()


class TestAuthRefresh:
    """Tests for /api/v1/auth/refresh."""

    def test_refresh_token_success(
        self, client: TestClient, doctor_refresh_token: str
    ):
        """Valid refresh token should return new tokens."""
        response = client.post(
            "/api/v1/auth/refresh",
            json={"email": "doctor@test.com", "password": doctor_refresh_token},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    def test_refresh_invalid_token(self, client: TestClient):
        """Invalid refresh token should return 401."""
        response = client.post(
            "/api/v1/auth/refresh",
            json={"email": "doctor@test.com", "password": "invalid-token"},
        )
        assert response.status_code == 401


class TestAuthMe:
    """Tests for /api/v1/auth/me."""

    def test_get_me_success(self, client: TestClient, doctor_access_token: str):
        """Authenticated user should get their info."""
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {doctor_access_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "doctor@test.com"
        assert data["preferred_language"] == "es"

    def test_get_me_unauthorized(self, client: TestClient):
        """Unauthenticated request should return 401."""
        response = client.get("/api/v1/auth/me")
        assert response.status_code in (401, 403)

    def test_get_me_invalid_token(self, client: TestClient):
        """Invalid token should return 401."""
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid-token"},
        )
        assert response.status_code == 401


class TestUserLanguagePreference:
    def test_update_preferred_language(self, client: TestClient, doctor_access_token: str):
        response = client.patch(
            "/api/v1/auth/me/preferences",
            headers={"Authorization": f"Bearer {doctor_access_token}"},
            json={"preferred_language": "en"},
        )

        assert response.status_code == 200, response.text
        assert response.json() == {"preferred_language": "en"}
        me = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {doctor_access_token}"},
        )
        assert me.status_code == 200
        assert me.json()["preferred_language"] == "en"

    def test_update_rejects_unsupported_language(self, client: TestClient, doctor_access_token: str):
        response = client.patch(
            "/api/v1/auth/me/preferences",
            headers={"Authorization": f"Bearer {doctor_access_token}"},
            json={"preferred_language": "fr"},
        )

        assert response.status_code == 422

    def test_update_requires_authentication(self, client: TestClient):
        response = client.patch(
            "/api/v1/auth/me/preferences",
            json={"preferred_language": "en"},
        )

        assert response.status_code in (401, 403)
