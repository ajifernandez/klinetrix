"""Tests for impersonation (account emulation) functionality."""
import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch
import jwt

from app.core.config import get_settings
from app.models.audit import AuditLog
from app.models.impersonation import ImpersonationSession
from app.models.membership import ClinicMembership
from app.models.user import User
from app.models.clinic import Clinic
from app.services.impersonation import (
    create_impersonation_session,
    find_clinic_admin,
    get_active_session,
    get_active_impersonations,
    get_impersonation_history,
    list_clinics_for_impersonation,
    stop_impersonation_session,
    stop_all_impersonations_for_user,
)
from app.core.security import create_access_token
from app.api.auth import get_impersonation_info


# ─── Service tests ───────────────────────────────────────────────────────────


class TestImpersonationService:
    """Test the impersonation service functions."""

    def test_create_impersonation_session(self, db_session):
        """Creating an impersonation session persists it and generates a token."""
        impersonator = User(
            id=1,
            email="super@telemed.com",
            hashed_password="hashed",
            is_superuser=True,
            is_active=True,
            role="it_admin",
        )
        target = User(
            id=2,
            email="doctor@clinic.com",
            hashed_password="hashed",
            is_active=True,
            role="specialist",
            clinic_id=1,
        )
        db_session.add_all([impersonator, target])
        db_session.commit()

        session = create_impersonation_session(
            db=db_session,
            impersonator=impersonator,
            target_user=target,
            reason="Debug ticket #123",
            ip_address="127.0.0.1",
        )

        assert session.id is not None
        assert session.impersonator_id == 1
        assert session.target_user_id == 2
        assert session.target_clinic_id == 1
        assert session.session_token is not None
        assert len(session.session_token) > 0
        assert session.is_active is True
        assert session.reason == "Debug ticket #123"
        assert session.impersonator_email == "super@telemed.com"
        assert session.target_user_email == "doctor@clinic.com"

    def test_get_active_session_by_token(self, db_session):
        """Retrieving an active session by token returns the correct session."""
        impersonator = User(
            id=1, email="super@telemed.com", hashed_password="h",
            is_superuser=True, is_active=True,
        )
        target = User(
            id=2, email="doc@clinic.com", hashed_password="h",
            is_active=True, role="specialist", clinic_id=1,
        )
        db_session.add_all([impersonator, target])
        db_session.commit()

        session = create_impersonation_session(
            db=db_session, impersonator=impersonator, target_user=target
        )

        found = get_active_session(db_session, session.session_token)
        assert found is not None
        assert found.id == session.id

    def test_get_active_session_returns_none_for_invalid_token(self, db_session):
        """A non-existent token returns None."""
        found = get_active_session(db_session, "nonexistent-token")
        assert found is None

    def test_stop_impersonation_session(self, db_session):
        """Stopping a session marks it inactive and sets ended_at."""
        impersonator = User(
            id=1, email="super@telemed.com", hashed_password="h",
            is_superuser=True, is_active=True,
        )
        target = User(
            id=2, email="doc@clinic.com", hashed_password="h",
            is_active=True, clinic_id=1,
        )
        db_session.add_all([impersonator, target])
        db_session.commit()

        session = create_impersonation_session(
            db=db_session, impersonator=impersonator, target_user=target
        )

        stopped = stop_impersonation_session(db_session, session.session_token)
        assert stopped is True

        db_session.expire_all()
        updated = db_session.query(ImpersonationSession).filter(
            ImpersonationSession.id == session.id
        ).first()
        assert updated.is_active is False
        assert updated.ended_at is not None

    def test_stop_nonexistent_session_returns_false(self, db_session):
        """Stopping a non-existent session returns False."""
        stopped = stop_impersonation_session(db_session, "fake-token")
        assert stopped is False

    def test_stop_already_stopped_session_returns_false(self, db_session):
        """Stopping an already-stopped session returns False."""
        impersonator = User(
            id=1, email="super@telemed.com", hashed_password="h",
            is_superuser=True, is_active=True,
        )
        target = User(
            id=2, email="doc@clinic.com", hashed_password="h",
            is_active=True,
        )
        db_session.add_all([impersonator, target])
        db_session.commit()

        session = create_impersonation_session(
            db=db_session, impersonator=impersonator, target_user=target
        )
        stop_impersonation_session(db_session, session.session_token)

        stopped_again = stop_impersonation_session(db_session, session.session_token)
        assert stopped_again is False

    def test_stop_all_impersonations_for_user(self, db_session):
        """Stopping all impersonations for a target user stops all active sessions."""
        impersonator1 = User(
            id=1, email="super1@telemed.com", hashed_password="h",
            is_superuser=True, is_active=True,
        )
        impersonator2 = User(
            id=3, email="super2@telemed.com", hashed_password="h",
            is_superuser=True, is_active=True,
        )
        target = User(
            id=2, email="doc@clinic.com", hashed_password="h",
            is_active=True,
        )
        db_session.add_all([impersonator1, impersonator2, target])
        db_session.commit()

        create_impersonation_session(
            db=db_session, impersonator=impersonator1, target_user=target
        )
        create_impersonation_session(
            db=db_session, impersonator=impersonator2, target_user=target
        )

        count = stop_all_impersonations_for_user(db_session, target.id)
        assert count == 2

        active = get_active_impersonations(db_session)
        assert len(active) == 0

    def test_get_active_impersonations(self, db_session):
        """Listing active impersonations returns only active sessions."""
        impersonator = User(
            id=1, email="super@telemed.com", hashed_password="h",
            is_superuser=True, is_active=True,
        )
        target1 = User(
            id=2, email="doc1@clinic.com", hashed_password="h",
            is_active=True,
        )
        target2 = User(
            id=3, email="doc2@clinic.com", hashed_password="h",
            is_active=True,
        )
        db_session.add_all([impersonator, target1, target2])
        db_session.commit()

        s1 = create_impersonation_session(
            db=db_session, impersonator=impersonator, target_user=target1
        )
        s2 = create_impersonation_session(
            db=db_session, impersonator=impersonator, target_user=target2
        )
        # Stop one
        stop_impersonation_session(db_session, s1.session_token)

        active = get_active_impersonations(db_session)
        assert len(active) == 1
        assert active[0].id == s2.id

    def test_get_impersonation_history(self, db_session):
        """History includes both active and inactive sessions."""
        impersonator = User(
            id=1, email="super@telemed.com", hashed_password="h",
            is_superuser=True, is_active=True,
        )
        target = User(
            id=2, email="doc@clinic.com", hashed_password="h",
            is_active=True,
        )
        db_session.add_all([impersonator, target])
        db_session.commit()

        s1 = create_impersonation_session(
            db=db_session, impersonator=impersonator, target_user=target
        )
        stop_impersonation_session(db_session, s1.session_token)
        s2 = create_impersonation_session(
            db=db_session, impersonator=impersonator, target_user=target
        )

        history = get_impersonation_history(db_session, target_user_id=target.id)
        assert len(history) == 2


# ─── JWT impersonation info tests ────────────────────────────────────────────


class TestImpersonationJWT:
    """Test JWT token creation and impersonation info extraction."""

    def test_create_token_with_impersonation_metadata(self):
        """A token created with impersonation metadata can be decoded."""
        token_data = {
            "sub": "2",
            "impersonated_by": "1",
            "impersonation_session": "test-session-token",
        }
        token = create_access_token(data=token_data)
        assert token is not None
        assert len(token) > 0

    def test_extract_impersonation_info_from_token(self):
        """Impersonation info is correctly extracted from a JWT token."""
        token_data = {
            "sub": "2",
            "impersonated_by": "1",
            "impersonation_session": "abc123-session",
        }
        token = create_access_token(data=token_data)
        info = get_impersonation_info(token)

        assert info["impersonated_by"] == 1
        assert info["impersonation_session"] == "abc123-session"

    def test_extract_impersonation_info_from_normal_token(self):
        """A normal token without impersonation metadata returns empty dict."""
        token_data = {"sub": "2"}
        token = create_access_token(data=token_data)
        info = get_impersonation_info(token)

        assert info == {}

    def test_extract_impersonation_info_from_invalid_token(self):
        """An invalid token returns empty dict without raising."""
        info = get_impersonation_info("invalid.token.here")
        assert info == {}


# ─── API endpoint tests ──────────────────────────────────────────────────────


class TestImpersonationAPI:
    """Test impersonation API endpoints."""

    def test_non_superadmin_cannot_impersonate(self, client, db_session, auth_headers):
        """A non-superadmin user cannot impersonate others."""
        resp = client.post(
            "/api/v1/impersonation/impersonate",
            json={"target_user_id": 2},
            headers=auth_headers,
        )
        assert resp.status_code in (403, 401)

    def test_superadmin_can_list_users(self, client, db_session, superadmin_auth_headers):
        """Superadmin can list users for impersonation."""
        resp = client.get(
            "/api/v1/impersonation/users",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_non_superadmin_cannot_list_users(self, client, db_session, auth_headers):
        """Non-superadmin cannot list users for impersonation."""
        resp = client.get(
            "/api/v1/impersonation/users",
            headers=auth_headers,
        )
        assert resp.status_code in (403, 401)

    def test_impersonate_nonexistent_user(self, client, db_session, superadmin_auth_headers):
        """Impersonating a non-existent user returns 404."""
        resp = client.post(
            "/api/v1/impersonation/impersonate",
            json={"target_user_id": 99999},
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 404

    def test_superadmin_can_list_active_sessions(self, client, db_session, superadmin_auth_headers):
        """Superadmin can list active impersonation sessions."""
        resp = client.get(
            "/api/v1/impersonation/active-sessions",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_superadmin_can_view_history(self, client, db_session, superadmin_auth_headers):
        """Superadmin can view impersonation history."""
        resp = client.get(
            "/api/v1/impersonation/history",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_impersonate_inactive_user_fails(self, client, db_session, superadmin_auth_headers):
        """Cannot impersonate an inactive user."""
        inactive_user = User(
            email="inactive@test.com",
            hashed_password="hashed",
            is_active=False,
            role="specialist",
        )
        db_session.add(inactive_user)
        db_session.commit()

        resp = client.post(
            "/api/v1/impersonation/impersonate",
            json={"target_user_id": inactive_user.id},
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 400

    def test_successful_impersonation_returns_token(self, client, db_session, superadmin_auth_headers):
        """Successful impersonation returns an access token and metadata."""
        db_session.add(Clinic(id=1, name="Test Clinic", is_active=True))
        target = User(
            email="doctor@test.com",
            hashed_password="hashed",
            is_active=True,
            role="specialist",
            clinic_id=1,
            full_name="Test Doctor",
        )
        db_session.add(target)
        db_session.commit()

        resp = client.post(
            "/api/v1/impersonation/impersonate",
            json={
                "target_user_id": target.id,
                "reason": "Debug issue",
            },
            headers={**superadmin_auth_headers, "X-Workstation-ID": "impersonation-test-workstation-0001"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "access_token" in data
        assert data["target_user_id"] == target.id
        assert data["target_user_email"] == "doctor@test.com"
        assert data["target_clinic_id"] == 1
        assert data["session_id"] is not None
        assert data["impersonator_email"] is not None

    def test_impersonation_with_reason_logs_reason(self, client, db_session, superadmin_auth_headers):
        """The reason field is stored in the impersonation session."""
        target = User(
            email="doctor2@test.com",
            hashed_password="hashed",
            is_active=True,
            role="specialist",
        )
        db_session.add(target)
        db_session.commit()

        resp = client.post(
            "/api/v1/impersonation/impersonate",
            json={
                "target_user_id": target.id,
                "reason": "Ticket #456 - Cannot access records",
            },
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200

        # Check the session was created with the reason
        session = db_session.query(ImpersonationSession).filter(
            ImpersonationSession.target_user_id == target.id,
            ImpersonationSession.is_active.is_(True),
        ).first()
        assert session is not None
        assert session.reason == "Ticket #456 - Cannot access records"


# ─── Clinic impersonation service tests ──────────────────────────────────────


class TestFindClinicAdmin:
    """Test find_clinic_admin service function."""

    def test_finds_medical_admin(self, db_session):
        """Returns the medical_admin when one exists."""
        clinic = Clinic(id=1, name="Test Clinic", is_active=True)
        admin = User(
            id=1, email="admin@clinic.com", hashed_password="h",
            is_active=True, role="medical_admin", clinic_id=1,
        )
        doctor = User(
            id=2, email="doctor@clinic.com", hashed_password="h",
            is_active=True, role="specialist", clinic_id=1,
        )
        db_session.add_all([clinic, admin, doctor])
        db_session.commit()

        found = find_clinic_admin(db_session, clinic.id)
        assert found is not None
        assert found.id == admin.id
        assert found.role == "medical_admin"

    def test_falls_back_to_first_user(self, db_session):
        """Falls back to first active user when no admin exists."""
        clinic = Clinic(id=1, name="Test Clinic", is_active=True)
        doctor = User(
            id=1, email="doctor@clinic.com", hashed_password="h",
            is_active=True, role="specialist", clinic_id=1,
        )
        db_session.add_all([clinic, doctor])
        db_session.commit()

        found = find_clinic_admin(db_session, clinic.id)
        assert found is not None
        assert found.id == doctor.id

    def test_returns_none_for_empty_clinic(self, db_session):
        """Returns None when clinic has no users."""
        clinic = Clinic(id=1, name="Empty Clinic", is_active=True)
        db_session.add(clinic)
        db_session.commit()

        found = find_clinic_admin(db_session, clinic.id)
        assert found is None

    def test_ignores_inactive_users(self, db_session):
        """Skips inactive users when finding admin."""
        clinic = Clinic(id=1, name="Test Clinic", is_active=True)
        inactive = User(
            id=1, email="inactive@clinic.com", hashed_password="h",
            is_active=False, role="medical_admin", clinic_id=1,
        )
        active = User(
            id=2, email="active@clinic.com", hashed_password="h",
            is_active=True, role="specialist", clinic_id=1,
        )
        db_session.add_all([clinic, inactive, active])
        db_session.commit()

        found = find_clinic_admin(db_session, clinic.id)
        assert found is not None
        assert found.id == active.id


class TestListClinicsForImpersonation:
    """Test list_clinics_for_impersonation service function."""

    def test_lists_active_clinics(self, db_session):
        """Returns only active clinics with admin info."""
        clinic1 = Clinic(id=1, name="Clinic A", is_active=True)
        clinic2 = Clinic(id=2, name="Clinic B", is_active=True)
        clinic3 = Clinic(id=3, name="Suspended", is_active=False)
        admin = User(
            id=1, email="admin@clinic-a.com", hashed_password="h",
            is_active=True, role="medical_admin", clinic_id=1,
            full_name="Admin A",
        )
        db_session.add_all([clinic1, clinic2, clinic3, admin])
        db_session.commit()

        clinics = list_clinics_for_impersonation(db_session)
        assert len(clinics) == 2
        names = [c["name"] for c in clinics]
        assert "Clinic A" in names
        assert "Clinic B" in names
        assert "Suspended" not in names

    def test_includes_admin_info(self, db_session):
        """Each clinic includes admin_user data."""
        clinic = Clinic(id=1, name="Test Clinic", is_active=True)
        admin = User(
            id=1, email="admin@test.com", hashed_password="h",
            is_active=True, role="medical_admin", clinic_id=1,
            full_name="Test Admin",
        )
        db_session.add_all([clinic, admin])
        db_session.commit()

        clinics = list_clinics_for_impersonation(db_session)
        assert len(clinics) == 1
        c = clinics[0]
        assert c["admin_user"] is not None
        assert c["admin_user"]["email"] == "admin@test.com"
        assert c["admin_user"]["role"] == "medical_admin"

    def test_search_filters_by_name(self, db_session):
        """Search query filters clinics by name."""
        clinic1 = Clinic(id=1, name="Cardiology Center", is_active=True)
        clinic2 = Clinic(id=2, name="Dermatology Plus", is_active=True)
        db_session.add_all([clinic1, clinic2])
        db_session.commit()

        clinics = list_clinics_for_impersonation(db_session, search="Cardio")
        assert len(clinics) == 1
        assert clinics[0]["name"] == "Cardiology Center"

    def test_user_count_is_correct(self, db_session):
        """User count reflects active users in the clinic."""
        clinic = Clinic(id=1, name="Test Clinic", is_active=True)
        u1 = User(id=1, email="u1@test.com", hashed_password="h", is_active=True, clinic_id=1)
        u2 = User(id=2, email="u2@test.com", hashed_password="h", is_active=True, clinic_id=1)
        u3 = User(id=3, email="u3@test.com", hashed_password="h", is_active=False, clinic_id=1)
        db_session.add_all([clinic, u1, u2, u3])
        db_session.commit()

        clinics = list_clinics_for_impersonation(db_session)
        assert clinics[0]["user_count"] == 2


# ─── Clinic impersonation API tests ──────────────────────────────────────────


class TestClinicImpersonationAPI:
    """Test clinic impersonation API endpoints."""

    def test_list_clinics_for_impersonation(self, client, db_session, superadmin_auth_headers):
        """Superadmin can list clinics for impersonation."""
        clinic = Clinic(id=1, name="Test Clinic", is_active=True)
        db_session.add(clinic)
        db_session.commit()

        resp = client.get(
            "/api/v1/impersonation/clinics",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_non_superadmin_cannot_list_clinics(self, client, db_session, auth_headers):
        """Non-superadmin cannot list clinics for impersonation."""
        resp = client.get(
            "/api/v1/impersonation/clinics",
            headers=auth_headers,
        )
        assert resp.status_code in (403, 401)

    def test_search_clinics_by_name(self, client, db_session, superadmin_auth_headers):
        """Clinics can be searched by name."""
        clinic1 = Clinic(id=1, name="Alpha Clinic", is_active=True)
        clinic2 = Clinic(id=2, name="Beta Clinic", is_active=True)
        db_session.add_all([clinic1, clinic2])
        db_session.commit()

        resp = client.get(
            "/api/v1/impersonation/clinics?q=Alpha",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["name"] == "Alpha Clinic"

    def test_impersonate_nonexistent_clinic(self, client, db_session, superadmin_auth_headers):
        """Impersonating a non-existent clinic returns 404."""
        resp = client.post(
            "/api/v1/impersonation/impersonate-clinic",
            json={"clinic_id": 99999},
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 404

    def test_impersonate_suspended_clinic_fails(self, client, db_session, superadmin_auth_headers):
        """Cannot impersonate a suspended clinic."""
        clinic = Clinic(id=1, name="Suspended Clinic", is_active=False)
        db_session.add(clinic)
        db_session.commit()

        resp = client.post(
            "/api/v1/impersonation/impersonate-clinic",
            json={"clinic_id": clinic.id},
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 400

    def test_clinic_support_access_does_not_require_clinic_users(
        self, client, db_session, superadmin_auth_headers
    ):
        """Support can access an empty clinic without impersonating a clinic user."""
        clinic = Clinic(id=1, name="Empty Clinic", is_active=True)
        db_session.add(clinic)
        db_session.commit()

        resp = client.post(
            "/api/v1/impersonation/impersonate-clinic",
            json={"clinic_id": clinic.id},
            headers={**superadmin_auth_headers, "X-Workstation-ID": "support-access-empty-clinic-0001"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["mode"] == "support_access"
        assert resp.json()["target_clinic_id"] == clinic.id

    def test_clinic_support_access_keeps_superadmin_identity_and_is_auditable(
        self, client, db_session, superadmin_auth_headers, test_admin
    ):
        """Clinic support access grants owner-level scope without impersonating its owner."""
        clinic = Clinic(id=1, name="Test Clinic", is_active=True)
        other_clinic = Clinic(id=2, name="Other Clinic", is_active=True)
        admin = User(
            email="admin@testclinic.com",
            hashed_password="hashed",
            is_active=True,
            role="medical_admin",
            clinic_id=1,
            full_name="Clinic Admin",
        )
        db_session.add_all([clinic, other_clinic, admin])
        db_session.commit()

        resp = client.post(
            "/api/v1/impersonation/impersonate-clinic",
            json={
                "clinic_id": clinic.id,
                "reason": "Customer support",
            },
            headers={**superadmin_auth_headers, "X-Workstation-ID": "impersonation-test-workstation-0001"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["mode"] == "support_access"
        assert data["target_user_id"] == test_admin.id
        assert data["target_user_email"] == test_admin.email
        assert data["target_user_role"] == "owner"
        assert data["target_clinic_id"] == clinic.id

        token_payload = jwt.decode(
            data["access_token"], get_settings().SECRET_KEY, algorithms=[get_settings().ALGORITHM]
        )
        assert token_payload["sub"] == str(test_admin.id)
        assert token_payload["support_access_session"]

        me = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert me.status_code == 200, me.text
        me_data = me.json()
        assert me_data["id"] == test_admin.id
        assert me_data["email"] == test_admin.email
        assert me_data["role"] == "owner"
        assert me_data["is_superuser"] is False
        assert me_data["clinic"]["id"] == clinic.id
        assert "billing.manage" in me_data["permissions"]
        assert me_data["support_access"] is True

        spoofed_context = client.get(
            "/api/v1/auth/me",
            headers={
                "Authorization": f"Bearer {data['access_token']}",
                "X-Clinic-ID": str(other_clinic.id),
            },
        )
        assert spoofed_context.status_code == 200
        assert spoofed_context.json()["clinic"]["id"] == clinic.id

        metrics = client.get(
            "/api/v1/monitoring/metrics",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert metrics.status_code == 200, metrics.text
        assert metrics.json()["clinics"] == {"total": 1, "active": 1}

        global_billing = client.post(
            "/api/v1/admin/billing/run",
            json={},
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert global_billing.status_code == 403

        assert db_session.query(ClinicMembership).filter_by(
            user_id=test_admin.id, clinic_id=clinic.id
        ).count() == 0
        session = db_session.query(ImpersonationSession).filter_by(
            session_token=token_payload["support_access_session"]
        ).one()
        assert session.mode == "support_access"
        start_log = db_session.query(AuditLog).filter_by(
            action="START_SUPPORT_ACCESS", clinic_id=clinic.id
        ).one()
        assert start_log.user_id == test_admin.id
        assert start_log.support_access_session_id == session.id
        assert session.expires_at is not None

        changed = client.patch(
            "/api/v1/clinic/settings",
            json={"name": "Actualizada por soporte"},
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["name"] == "Actualizada por soporte"
        change_log = db_session.query(AuditLog).filter_by(
            action="SUPPORT_ACCESS_CHANGE", clinic_id=clinic.id
        ).one()
        assert change_log.user_id == test_admin.id
        assert change_log.user_email == test_admin.email
        assert change_log.support_access_session_id == session.id

        audit_response = client.get(
            "/api/v1/rgpd/audit/logs?limit=200",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert audit_response.status_code == 200, audit_response.text
        visible_change = next(
            log for log in audit_response.json() if log["action"] == "SUPPORT_ACCESS_CHANGE"
        )
        assert visible_change["user_id"] == test_admin.id
        assert visible_change["user_email"] == test_admin.email
        assert visible_change["support_access_session_id"] == session.id

        stopped = client.post(
            "/api/v1/impersonation/stop-impersonation",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert stopped.status_code == 200, stopped.text
        db_session.expire_all()
        assert db_session.query(ImpersonationSession).filter_by(id=session.id).one().is_active is False
        stop_log = db_session.query(AuditLog).filter_by(
            action="STOP_SUPPORT_ACCESS", clinic_id=clinic.id
        ).one()
        assert stop_log.user_id == test_admin.id
        assert stop_log.support_access_session_id == session.id

        expired = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert expired.status_code == 401

    def test_clinic_support_access_does_not_impersonate_clinic_users(
        self, client, db_session, superadmin_auth_headers
    ):
        """Clinic support access retains the superadmin identity regardless of its staff."""
        clinic = Clinic(id=1, name="Test Clinic", is_active=True)
        doctor = User(
            email="doctor@testclinic.com",
            hashed_password="hashed",
            is_active=True,
            role="specialist",
            clinic_id=1,
        )
        db_session.add_all([clinic, doctor])
        db_session.commit()

        resp = client.post(
            "/api/v1/impersonation/impersonate-clinic",
            json={"clinic_id": clinic.id},
            headers={**superadmin_auth_headers, "X-Workstation-ID": "impersonation-test-workstation-0001"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["mode"] == "support_access"
        assert data["target_user_email"] == "admin@test.com"
        assert data["target_user_role"] == "owner"

    def test_non_superadmin_cannot_impersonate_clinic(
        self, client, db_session, auth_headers
    ):
        """Non-superadmin cannot impersonate a clinic."""
        resp = client.post(
            "/api/v1/impersonation/impersonate-clinic",
            json={"clinic_id": 1},
            headers=auth_headers,
        )
        assert resp.status_code in (403, 401)
