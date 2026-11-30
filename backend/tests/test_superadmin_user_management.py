from datetime import datetime, timedelta

import pytest

from app.models.audit import AuditLog
from app.models.clinic import Clinic, ClinicWorkstationSession
from app.models.membership import ClinicMembership
from app.models.support import SupportTicket
from app.models.user import User


@pytest.fixture
def clinic_and_staff(db_session):
    clinics = [Clinic(name="North Clinic", status="active"), Clinic(name="South Clinic", status="active")]
    db_session.add_all(clinics)
    db_session.flush()
    user = User(
        email="doctor.multisite@example.test",
        full_name="Dr Multi Site",
        hashed_password="hashed-secret",
        role="specialist",
        is_active=True,
        is_first_login=False,
    )
    db_session.add(user)
    db_session.flush()
    memberships = [
        ClinicMembership(user_id=user.id, clinic_id=clinics[0].id, role="specialist", status="active",
                         is_medical_professional=True),
        ClinicMembership(user_id=user.id, clinic_id=clinics[1].id, role="reception", status="active"),
    ]
    db_session.add_all(memberships)
    db_session.commit()
    return {"clinics": clinics, "user": user, "memberships": memberships}


def test_superadmin_directory_returns_safe_user_profiles_and_all_clinic_memberships(
    client, clinic_and_staff, superadmin_auth_headers
):
    user_id = clinic_and_staff["user"].id
    response = client.get(
        "/api/v1/platform/users?q=doctor.multisite",
        headers=superadmin_auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == user_id
    assert {item["clinic_name"] for item in body["items"][0]["memberships"]} == {
        "North Clinic", "South Clinic"
    }
    serialized = str(body["items"][0])
    assert "hashed_password" not in serialized
    assert "password_reset_token" not in serialized


def test_superadmin_user_detail_lists_clinics_and_membership_roles(
    client, clinic_and_staff, superadmin_auth_headers
):
    response = client.get(
        f"/api/v1/platform/users/{clinic_and_staff['user'].id}",
        headers=superadmin_auth_headers,
    )

    assert response.status_code == 200
    memberships = response.json()["memberships"]
    assert {(item["clinic_name"], item["role"]) for item in memberships} == {
        ("North Clinic", "specialist"), ("South Clinic", "reception")
    }


def test_superadmin_can_revoke_one_membership_without_disabling_global_user_or_other_clinics(
    client, clinic_and_staff, superadmin_auth_headers, db_session
):
    user = clinic_and_staff["user"]
    clinic_a, clinic_b = clinic_and_staff["clinics"]
    membership_a, membership_b = clinic_and_staff["memberships"]
    db_session.add_all([
        ClinicWorkstationSession(
            clinic_id=clinic_a.id, user_id=user.id, device_key="north-device", session_key="north-session",
            expires_at=datetime.utcnow() + timedelta(minutes=5),
        ),
        ClinicWorkstationSession(
            clinic_id=clinic_b.id, user_id=user.id, device_key="south-device", session_key="south-session",
            expires_at=datetime.utcnow() + timedelta(minutes=5),
        ),
    ])
    db_session.commit()

    response = client.patch(
        f"/api/v1/platform/clinics/{clinic_a.id}/members/{membership_a.id}",
        json={"status": "inactive"},
        headers=superadmin_auth_headers,
    )

    assert response.status_code == 200
    db_session.refresh(user)
    db_session.refresh(membership_a)
    db_session.refresh(membership_b)
    assert user.is_active is True
    assert membership_a.status == "inactive"
    assert membership_b.status == "active"
    assert [row.session_key for row in db_session.query(ClinicWorkstationSession).all()] == ["south-session"]
    audit = db_session.query(AuditLog).filter_by(action="SUPERADMIN_CLINIC_MEMBERSHIP_UPDATED").one()
    assert audit.user_id is not None
    assert audit.clinic_id == clinic_a.id


def test_superadmin_role_change_terminates_only_sessions_for_that_clinic(
    client, clinic_and_staff, superadmin_auth_headers, db_session
):
    user = clinic_and_staff["user"]
    clinic_a, clinic_b = clinic_and_staff["clinics"]
    membership_a, membership_b = clinic_and_staff["memberships"]
    db_session.add_all([
        ClinicWorkstationSession(
            clinic_id=clinic_a.id, user_id=user.id, device_key="role-north-device", session_key="role-north-session",
            expires_at=datetime.utcnow() + timedelta(minutes=5),
        ),
        ClinicWorkstationSession(
            clinic_id=clinic_b.id, user_id=user.id, device_key="role-south-device", session_key="role-south-session",
            expires_at=datetime.utcnow() + timedelta(minutes=5),
        ),
    ])
    db_session.commit()

    response = client.patch(
        f"/api/v1/platform/clinics/{clinic_a.id}/members/{membership_a.id}",
        json={"role": "reception"},
        headers=superadmin_auth_headers,
    )

    assert response.status_code == 200
    db_session.refresh(membership_a)
    db_session.refresh(membership_b)
    assert membership_a.role == "reception"
    assert membership_a.is_medical_professional is False
    assert membership_b.role == "reception"
    assert [row.session_key for row in db_session.query(ClinicWorkstationSession).all()] == ["role-south-session"]


def test_superadmin_cannot_edit_owner_membership(client, clinic_and_staff, superadmin_auth_headers, db_session):
    clinic = clinic_and_staff["clinics"][0]
    owner = User(
        email="owner.north@example.test", full_name="Owner", hashed_password="hashed-secret",
        role="owner", is_active=True,
    )
    db_session.add(owner)
    db_session.flush()
    membership = ClinicMembership(user_id=owner.id, clinic_id=clinic.id, role="owner", status="active")
    db_session.add(membership)
    db_session.commit()

    response = client.patch(
        f"/api/v1/platform/clinics/{clinic.id}/members/{membership.id}",
        json={"status": "inactive"},
        headers=superadmin_auth_headers,
    )

    assert response.status_code == 409
    db_session.refresh(membership)
    assert membership.status == "active"


def test_superadmin_password_reset_sends_link_and_revokes_existing_workstation_sessions(
    client, clinic_and_staff, superadmin_auth_headers, db_session, monkeypatch
):
    user = clinic_and_staff["user"]
    clinic = clinic_and_staff["clinics"][0]
    ticket = SupportTicket(
        clinic_id=clinic.id,
        user_id=user.id,
        subject="Password reset request",
        body="The user cannot access the clinic account.",
        category="technical",
        status="open",
        priority="high",
    )
    db_session.add(ticket)
    db_session.add(ClinicWorkstationSession(
        clinic_id=clinic.id, user_id=user.id, device_key="reset-device", session_key="reset-session",
        expires_at=datetime.utcnow() + timedelta(minutes=5),
    ))
    db_session.commit()
    delivered = []
    monkeypatch.setattr("app.api.auth._send_reset_email", lambda *args: delivered.append(args))

    response = client.post(
        f"/api/v1/platform/users/{user.id}/password-reset",
        json={"support_ticket_id": ticket.id},
        headers=superadmin_auth_headers,
    )

    assert response.status_code == 202
    assert "token" not in response.text.lower()
    db_session.refresh(user)
    assert user.password_reset_token
    assert user.password_reset_token != delivered[0][3]
    assert db_session.query(ClinicWorkstationSession).filter_by(user_id=user.id).count() == 0
    audit = db_session.query(AuditLog).filter_by(action="SUPERADMIN_PASSWORD_RESET_REQUESTED").one()
    assert f"#{ticket.id}" in audit.details


def test_superadmin_password_reset_requires_open_ticket_linked_to_user_clinic(
    client, clinic_and_staff, superadmin_auth_headers, db_session
):
    user = clinic_and_staff["user"]
    unrelated_clinic = Clinic(name="Unrelated Clinic", status="active")
    db_session.add(unrelated_clinic)
    db_session.flush()
    ticket = SupportTicket(
        clinic_id=unrelated_clinic.id,
        user_id=user.id,
        subject="Unrelated support request",
        body="This ticket belongs to a clinic where the user is not a member.",
        category="technical",
        status="open",
        priority="high",
    )
    db_session.add(ticket)
    db_session.commit()

    response = client.post(
        f"/api/v1/platform/users/{user.id}/password-reset",
        json={"support_ticket_id": ticket.id},
        headers=superadmin_auth_headers,
    )

    assert response.status_code == 409


def test_non_superadmin_cannot_use_global_user_management_endpoints(client, auth_headers, clinic_and_staff):
    assert client.get("/api/v1/platform/users", headers=auth_headers).status_code == 403
    assert client.patch(
        f"/api/v1/platform/clinics/{clinic_and_staff['clinics'][0].id}/members/1",
        json={"status": "inactive"},
        headers=auth_headers,
    ).status_code == 403