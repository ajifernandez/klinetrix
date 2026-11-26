"""Regression tests for clinic-bound authentication contexts."""
import hashlib
import secrets
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.auth import _token_data
from app.core.security import create_access_token, get_password_hash
from app.core.user_context import AuthenticatedUser
from app.models.clinic import Clinic
from app.models.membership import ClinicInvitation, ClinicMembership
from app.models.user import User
from app.services.workstation_sessions import reserve_workstation_session


def _clinic(name: str, slug: str) -> Clinic:
    return Clinic(name=name, slug=slug, status="active", billable_workstations=2)


def test_user_switches_between_active_clinic_memberships(client: TestClient, db_session: Session):
    clinic_a = _clinic("Clínica A", "clinic-a")
    clinic_b = _clinic("Clínica B", "clinic-b")
    db_session.add_all([clinic_a, clinic_b])
    db_session.flush()
    user = User(
        email="shared.doctor@test.com",
        full_name="Médico compartido",
        hashed_password=get_password_hash("password123"),
        role="specialist",
        clinic_id=clinic_a.id,
        is_active=True,
        is_first_login=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    membership_a = db_session.query(ClinicMembership).filter_by(user_id=user.id, clinic_id=clinic_a.id).one()
    membership_b = ClinicMembership(user_id=user.id, clinic_id=clinic_b.id, role="medical_admin", status="active")
    db_session.add(membership_b)
    db_session.commit()
    db_session.refresh(membership_b)

    workstation_id = "telemed-browser-profile-00000001"
    user_context = AuthenticatedUser(user, membership_a, clinic_a)
    lease = reserve_workstation_session(db_session, user_context, workstation_id)
    db_session.commit()
    token = create_access_token(data=_token_data(user_context, lease))
    headers = {"Authorization": f"Bearer {token}", "X-Workstation-ID": workstation_id}

    forged_context = client.get(
        "/api/v1/auth/me",
        headers={**headers, "X-Clinic-ID": str(clinic_b.id)},
    )
    assert forged_context.status_code == 200
    assert forged_context.json()["clinic_id"] == clinic_a.id
    assert forged_context.json()["role"] == "specialist"

    memberships = client.get("/api/v1/auth/clinics", headers=headers)
    assert memberships.status_code == 200
    assert {item["clinic_id"] for item in memberships.json()} == {clinic_a.id, clinic_b.id}

    switched = client.post(
        "/api/v1/auth/active-clinic",
        headers=headers,
        json={"membership_id": membership_b.id},
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["clinic_id"] == clinic_b.id

    current = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {switched.json()['access_token']}",
            "X-Workstation-ID": workstation_id,
        },
    )
    assert current.status_code == 200, current.text
    assert current.json()["clinic_id"] == clinic_b.id
    assert current.json()["role"] == "medical_admin"
    assert current.json()["membership_id"] == membership_b.id

    membership_b.status = "inactive"
    db_session.commit()
    revoked_context = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {switched.json()['access_token']}",
            "X-Workstation-ID": workstation_id,
        },
    )
    assert revoked_context.status_code == 401
    assert db_session.query(ClinicMembership).filter_by(
        user_id=user.id, clinic_id=clinic_a.id, status="active"
    ).count() == 1


def test_token_cannot_select_an_unowned_clinic(client: TestClient, test_doctor: User):
    token = create_access_token(
        data={
            "sub": str(test_doctor.id),
            "membership_id": 987654,
            "clinic_id": 987654,
        }
    )
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_new_user_accepts_invitation_without_duplicate_membership(
    client: TestClient, db_session: Session
):
    clinic = _clinic("Invited Clinic", "invited-clinic")
    db_session.add(clinic)
    db_session.flush()
    raw_token = secrets.token_urlsafe(48)
    invitation = ClinicInvitation(
        clinic_id=clinic.id,
        email="new.invitee@test.com",
        role="specialist",
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        status="pending",
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db_session.add(invitation)
    db_session.commit()

    response = client.post(
        "/api/v1/clinic/invitations/accept",
        json={
            "token": raw_token,
            "full_name": "New Invitee",
            "password": "new-password-123",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["accepted"] is True
    user = db_session.query(User).filter_by(email="new.invitee@test.com").one()
    membership = db_session.query(ClinicMembership).filter_by(
        user_id=user.id, clinic_id=clinic.id
    ).one()
    assert membership.role == "specialist"
    assert membership.status == "active"
    assert membership.is_medical_professional is True
    membership_count = db_session.query(ClinicMembership).filter_by(
        user_id=user.id, clinic_id=clinic.id
    ).count()
    assert membership_count == 1


def test_existing_user_accepts_invitation_without_recreating_identity(client: TestClient, db_session: Session):
    clinic_a, clinic_b = _clinic("Clínica A", "clinic-a"), _clinic("Clínica B", "clinic-b")
    db_session.add_all([clinic_a, clinic_b])
    db_session.flush()
    user = User(
        email="existing.doctor@test.com",
        full_name="Médico existente",
        hashed_password=get_password_hash("password123"),
        role="specialist",
        clinic_id=clinic_a.id,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    raw_token = secrets.token_urlsafe(48)
    invitation = ClinicInvitation(
        clinic_id=clinic_b.id,
        email=user.email,
        role="specialist",
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        status="pending",
        expires_at=datetime.utcnow() + timedelta(days=7),
    )
    db_session.add(invitation)
    db_session.commit()
    original_user_id = user.id

    response = client.post("/api/v1/clinic/invitations/accept", json={"token": raw_token})
    assert response.status_code == 200, response.text
    assert response.json()["accepted"] is True
    assert db_session.query(User).filter_by(email=user.email).count() == 1
    assert db_session.query(User).filter_by(email=user.email).one().id == original_user_id
    membership = db_session.query(ClinicMembership).filter_by(user_id=user.id, clinic_id=clinic_b.id).one()
    assert membership.role == "specialist"
    assert membership.status == "active"


def test_clinic_owner_invites_existing_cross_clinic_user(client: TestClient, db_session: Session, monkeypatch):
    clinic_a, clinic_b = _clinic("Inviter Clinic", "inviter-clinic"), _clinic("Current Clinic", "current-clinic")
    db_session.add_all([clinic_a, clinic_b])
    db_session.flush()
    owner = User(
        email="owner@inviter.example.com",
        full_name="Clinic Owner",
        hashed_password=get_password_hash("password123"),
        role="owner",
        clinic_id=clinic_a.id,
        is_active=True,
        is_first_login=False,
    )
    existing = User(
        email="shared@clinics.example.com",
        full_name="Shared Doctor",
        hashed_password=get_password_hash("password123"),
        role="specialist",
        clinic_id=clinic_b.id,
        is_active=True,
    )
    db_session.add_all([owner, existing])
    db_session.commit()
    db_session.refresh(owner)
    db_session.refresh(existing)

    owner_membership = db_session.query(ClinicMembership).filter_by(
        user_id=owner.id, clinic_id=clinic_a.id, status="active"
    ).one()
    owner_context = AuthenticatedUser(owner, owner_membership, clinic_a)
    workstation_id = "invite-test-browser-profile"
    workstation = reserve_workstation_session(db_session, owner_context, workstation_id)
    db_session.commit()
    owner_token = create_access_token(data=_token_data(owner_context, workstation))

    class FakeEmailService:
        invite_url = ""
        to_email = ""

        def send_clinic_invitation(self, to_email, clinic_name, inviter_name, role, invite_url):
            self.invite_url = invite_url
            self.to_email = to_email

    email_service = FakeEmailService()
    monkeypatch.setattr("app.api.memberships.get_email_service", lambda: email_service)
    response = client.post(
        "/api/v1/clinic/memberships/invitations",
        headers={
            "Authorization": f"Bearer {owner_token}",
            "X-Workstation-ID": workstation_id,
        },
        json={"email": existing.email, "role": "specialist"},
    )
    assert response.status_code == 201, response.text
    assert email_service.to_email == existing.email
    assert "/invitations/accept?token=" in email_service.invite_url

    from urllib.parse import parse_qs, urlparse

    invite_token = parse_qs(urlparse(email_service.invite_url).query)["token"][0]
    accepted = client.post("/api/v1/clinic/invitations/accept", json={"token": invite_token})
    assert accepted.status_code == 200, accepted.text
    assert db_session.query(User).filter_by(email=existing.email).count() == 1
    assert db_session.query(ClinicMembership).filter_by(
        user_id=existing.id, clinic_id=clinic_a.id, role="specialist", status="active"
    ).count() == 1