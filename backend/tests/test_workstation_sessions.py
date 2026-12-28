from datetime import datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.security import create_access_token, get_password_hash
from app.models.clinic import Clinic, ClinicWorkstationSession
from app.models.plan import Plan
from app.models.user import User


def create_clinic_user(
    db_session, role="specialist", workstations=1, email="workstation@test.com"
):
    clinic = Clinic(name="Seat limit clinic", status="active", billable_workstations=workstations)
    db_session.add(clinic)
    db_session.flush()
    user = User(
        email=email,
        full_name="Workstation User",
        hashed_password=get_password_hash("password123"),
        is_active=True,
        is_first_login=False,
        role=role,
        clinic_id=clinic.id,
    )
    db_session.add(user)
    db_session.commit()
    return clinic, user


def login(client, user, workstation_id):
    return client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "password123"},
        headers={"X-Workstation-ID": workstation_id},
    )


def test_login_rejects_another_browser_profile_when_limit_is_reached(client, db_session):
    _, user = create_clinic_user(db_session)

    first = login(client, user, "browser-profile-00000001")
    repeated = login(client, user, "browser-profile-00000001")
    second = login(client, user, "browser-profile-00000002")

    assert first.status_code == 200
    assert repeated.status_code == 200
    first_claims = jwt.decode(
        first.json()["access_token"],
        get_settings().SECRET_KEY,
        algorithms=[get_settings().ALGORITHM],
    )
    repeated_claims = jwt.decode(
        repeated.json()["access_token"],
        get_settings().SECRET_KEY,
        algorithms=[get_settings().ALGORITHM],
    )
    assert first_claims["workstation_session"] == repeated_claims["workstation_session"]
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "WORKSTATION_LIMIT"


def test_logout_releases_workstation_and_invalidates_access_token(client, db_session):
    _, user = create_clinic_user(db_session)
    response = login(client, user, "browser-profile-00000003")
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert response.status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    logout_response = client.post("/api/v1/auth/logout", headers=headers)

    assert logout_response.status_code == 200
    assert logout_response.json()["released"] is True
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert login(client, user, "browser-profile-00000004").status_code == 200


def test_expired_lease_is_reclaimed_and_old_token_is_rejected(client, db_session):
    _, user = create_clinic_user(db_session)
    first = login(client, user, "browser-profile-00000005")
    old_token = first.json()["access_token"]
    session = db_session.query(ClinicWorkstationSession).one()
    session.expires_at = datetime.utcnow() - timedelta(seconds=1)
    db_session.commit()

    second = login(client, user, "browser-profile-00000006")

    assert second.status_code == 200
    assert client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"}
    ).status_code == 401


def test_heartbeat_renews_the_workstation_lease(client, db_session):
    _, user = create_clinic_user(db_session)
    response = login(client, user, "browser-profile-00000009")
    token = response.json()["access_token"]
    session = db_session.query(ClinicWorkstationSession).one()
    old_expiry = session.expires_at

    heartbeat = client.post(
        "/api/v1/auth/workstations/heartbeat",
        headers={"Authorization": f"Bearer {token}"},
    )
    db_session.refresh(session)

    assert heartbeat.status_code == 200
    assert heartbeat.json()["active"] is True
    assert session.expires_at > old_expiry


def test_refresh_token_preserves_the_workstation_lease(client, db_session):
    _, user = create_clinic_user(db_session)
    response = login(client, user, "browser-profile-00000010")

    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"email": user.email, "password": response.json()["refresh_token"]},
    )

    assert refreshed.status_code == 200
    assert client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"},
    ).status_code == 200


def test_reducing_workstation_limit_blocks_newer_sessions(client, db_session):
    clinic, first_user = create_clinic_user(
        db_session, workstations=2, email="first-workstation@test.com"
    )
    second_user = User(
        email="second-workstation@test.com",
        full_name="Second User",
        hashed_password=get_password_hash("password123"),
        is_active=True,
        is_first_login=False,
        role="specialist",
        clinic_id=clinic.id,
    )
    db_session.add(second_user)
    db_session.commit()
    first = login(client, first_user, "browser-profile-00000011")
    second = login(client, second_user, "browser-profile-00000012")
    clinic.billable_workstations = 1
    db_session.commit()

    assert client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {first.json()['access_token']}"},
    ).status_code == 200
    assert client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {second.json()['access_token']}"},
    ).status_code == 401


def test_owner_can_list_and_revoke_clinic_workstations(client, db_session):
    clinic, owner = create_clinic_user(
        db_session, role="owner", workstations=2, email="owner-workstation@test.com"
    )
    staff = User(
        email="staff-workstation@test.com",
        full_name="Clinic Staff",
        hashed_password=get_password_hash("password123"),
        is_active=True,
        is_first_login=False,
        role="specialist",
        clinic_id=clinic.id,
    )
    db_session.add(staff)
    db_session.commit()
    owner_login = login(client, owner, "browser-profile-00000007")
    staff_login = login(client, staff, "browser-profile-00000008")
    owner_headers = {"Authorization": f"Bearer {owner_login.json()['access_token']}"}
    staff_headers = {"Authorization": f"Bearer {staff_login.json()['access_token']}"}

    listed = client.get("/api/v1/auth/workstations", headers=owner_headers)
    assert listed.status_code == 200
    assert listed.json()["active_count"] == 2
    staff_session = next(item for item in listed.json()["sessions"] if item["user_email"] == staff.email)
    revoked = client.delete(f"/api/v1/auth/workstations/{staff_session['id']}", headers=owner_headers)

    assert revoked.status_code == 200
    assert client.get("/api/v1/auth/me", headers=staff_headers).status_code == 401


def test_signup_requires_verification_before_creating_a_session(client, db_session):
    plan = db_session.query(Plan).filter(Plan.name == "Professional").first()
    if not plan:
        plan = Plan(
            name="Professional",
            monthly_price=79,
            doctors_limit=3,
            included_workstations=2,
            included_users=2,
            is_active=True,
            is_free=False,
        )
        db_session.add(plan)
    plan.included_workstations = 2
    db_session.commit()

    response = client.post(
        "/api/v1/public/signup",
        headers={"X-Workstation-ID": "browser-profile-00000013"},
        json={
            "clinic_name": "New Test Clinic",
            "owner_name": "New Owner",
            "email": "new-owner@test.com",
            "password": "password123",
            "demo_data": False,
        },
    )

    assert response.status_code == 201
    clinic = db_session.query(Clinic).filter(Clinic.name == "New Test Clinic").one()
    assert clinic.billable_workstations == 2
    assert response.json()["verification_required"] is True
    assert "access_token" not in response.json()
    user = db_session.query(User).filter(User.email == "new-owner@test.com").one()
    assert user.email_verified is False
    assert db_session.query(ClinicWorkstationSession).filter(
        ClinicWorkstationSession.user_id == user.id
    ).count() == 0
    assert client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "password123"},
    ).status_code == 403


def test_superadmin_clinic_creation_uses_plan_workstation_allowance(client, db_session):
    plan = Plan(
        name="Workstation Plan",
        monthly_price=19,
        doctors_limit=2,
        included_workstations=4,
        included_users=2,
        is_active=True,
        is_free=False,
    )
    admin = User(
        email="workstation-superadmin@test.com",
        full_name="Superadmin",
        hashed_password=get_password_hash("password123"),
        is_active=True,
        is_superuser=True,
        is_first_login=False,
        role="it_admin",
    )
    db_session.add_all([plan, admin])
    db_session.commit()
    token = create_access_token({"sub": str(admin.id)})

    response = client.post(
        "/api/v1/platform/clinics",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "Created by superadmin",
            "plan_id": plan.id,
            "owner_email": "created-owner@test.com",
            "owner_name": "Clinic Owner",
        },
    )

    assert response.status_code == 201
    clinic = db_session.query(Clinic).filter(Clinic.id == response.json()["clinic_id"]).one()
    assert clinic.billable_workstations == 4