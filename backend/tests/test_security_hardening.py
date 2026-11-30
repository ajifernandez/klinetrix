from datetime import datetime, timedelta
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.auth import _token_data
from app.core.security import create_access_token, get_password_hash
from app.core.user_context import AuthenticatedUser
from app.models.clinic import Clinic
from app.models.membership import ClinicMembership
from app.models.user import User
from app.services.workstation_sessions import reserve_workstation_session


def _headers_for(user: User, clinic: Clinic, db: Session) -> dict[str, str]:
    membership = db.query(ClinicMembership).filter_by(
        user_id=user.id,
        clinic_id=clinic.id,
        status="active",
    ).one()
    context = AuthenticatedUser(user, membership, clinic)
    workstation_id = f"security-test-workstation-{user.id:08d}"
    workstation = reserve_workstation_session(db, context, workstation_id)
    db.commit()
    token = create_access_token(data=_token_data(context, workstation))
    return {
        "Authorization": f"Bearer {token}",
        "X-Workstation-ID": workstation_id,
    }


def test_it_admin_cannot_grant_clinical_membership_access(
    client: TestClient, db_session: Session, test_clinic: Clinic
):
    it_admin = User(
        email="security.it-admin@example.com",
        full_name="IT Admin",
        hashed_password=get_password_hash("test-password"),
        role="it_admin",
        clinic_id=test_clinic.id,
        is_active=True,
        is_superuser=False,
        is_medical_professional=False,
        is_first_login=False,
    )
    target = User(
        email="security.reception@example.com",
        full_name="Reception",
        hashed_password=get_password_hash("test-password"),
        role="reception",
        clinic_id=test_clinic.id,
        is_active=True,
        is_superuser=False,
        is_medical_professional=False,
        is_first_login=False,
    )
    db_session.add_all([it_admin, target])
    db_session.commit()

    headers = _headers_for(it_admin, test_clinic, db_session)
    responses = [
        client.patch(
            f"/api/v1/admin/medical-professionals/{target.id}",
            headers=headers,
            json=payload,
        )
        for payload in (
            {"is_medical_professional": True},
            {"role": "specialist"},
            {"role": "administration"},
        )
    ]

    assert [response.status_code for response in responses] == [403, 403, 403]
    target_membership = db_session.query(ClinicMembership).filter_by(
        user_id=target.id,
        clinic_id=test_clinic.id,
    ).one()
    assert target_membership.is_medical_professional is False


def test_temporary_login_rejects_inactive_user(client: TestClient, test_doctor: User, db_session: Session):
    test_doctor.is_active = False
    test_doctor.temporary_password = get_password_hash("Temporary!123")
    test_doctor.temporary_password_expires = datetime.utcnow() + timedelta(minutes=10)
    db_session.commit()

    safe_client = TestClient(client.app, raise_server_exceptions=False)
    response = safe_client.post(
        "/api/v1/auth/login-temporary",
        headers={"X-Workstation-ID": "security-temp-login-inactive"},
        json={"email": test_doctor.email, "temporary_password": "Temporary!123"},
    )

    assert response.status_code == 401, response.text
    assert response.json()["detail"] == "Incorrect email or temporary password"


def test_temporary_login_returns_required_dashboard_url(client: TestClient, db_session: Session):
    user = User(
        email="security.valid-temporary@example.com",
        full_name="Valid Temporary Password",
        hashed_password=get_password_hash("test-password"),
        temporary_password=get_password_hash("Temporary!123"),
        temporary_password_expires=datetime.utcnow() + timedelta(minutes=10),
        role="specialist",
        is_active=True,
        is_first_login=True,
    )
    db_session.add(user)
    db_session.commit()

    safe_client = TestClient(client.app, raise_server_exceptions=False)
    response = safe_client.post(
        "/api/v1/auth/login-temporary",
        headers={"X-Workstation-ID": "security-temp-login-success"},
        json={"email": user.email, "temporary_password": "Temporary!123"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["dashboard_url"] == "/doctor"


def test_temporary_login_failures_do_not_disclose_account_state(
    client: TestClient, db_session: Session, monkeypatch
):
    from app.api import auth

    monkeypatch.setattr(auth, "_login_rate_limit", lambda _ip: None)
    monkeypatch.setattr(auth, "_record_login_failure", lambda _ip: None)
    original_verify_password = auth.verify_password
    verification_hashes: list[str] = []

    def track_password_verification(password: str, password_hash: str) -> bool:
        verification_hashes.append(password_hash)
        return original_verify_password(password, password_hash)

    monkeypatch.setattr(auth, "verify_password", track_password_verification)

    now = datetime.utcnow()
    users = [
        User(
            email="security.no-temporary@example.com",
            full_name="No Temporary Password",
            hashed_password=get_password_hash("test-password"),
            role="specialist",
            is_active=True,
            is_first_login=False,
        ),
        User(
            email="security.expired-temporary@example.com",
            full_name="Expired Temporary Password",
            hashed_password=get_password_hash("test-password"),
            temporary_password=get_password_hash("Temporary!123"),
            temporary_password_expires=now - timedelta(minutes=1),
            role="specialist",
            is_active=True,
            is_first_login=False,
        ),
        User(
            email="security.valid-temporary@example.com",
            full_name="Valid Temporary Password",
            hashed_password=get_password_hash("test-password"),
            temporary_password=get_password_hash("Temporary!123"),
            temporary_password_expires=now + timedelta(minutes=10),
            role="specialist",
            is_active=True,
            is_first_login=False,
        ),
    ]
    db_session.add_all(users)
    db_session.commit()

    responses = [
        client.post(
            "/api/v1/auth/login-temporary",
            headers={"X-Workstation-ID": "security-temp-login-missing"},
            json={"email": "missing@example.com", "temporary_password": "Temporary!123"},
        ),
        client.post(
            "/api/v1/auth/login-temporary",
            headers={"X-Workstation-ID": "security-temp-login-no-pass"},
            json={"email": users[0].email, "temporary_password": "Temporary!123"},
        ),
        client.post(
            "/api/v1/auth/login-temporary",
            headers={"X-Workstation-ID": "security-temp-login-expired"},
            json={"email": users[1].email, "temporary_password": "Temporary!123"},
        ),
        client.post(
            "/api/v1/auth/login-temporary",
            headers={"X-Workstation-ID": "security-temp-login-invalid"},
            json={"email": users[2].email, "temporary_password": "Wrong!123"},
        ),
    ]

    assert [response.status_code for response in responses] == [401] * len(responses)
    assert {response.json()["detail"] for response in responses} == {
        "Incorrect email or temporary password"
    }
    assert len(verification_hashes) == len(responses)


def test_suspended_clinic_cannot_be_bypassed_with_another_clinic_header(
    client: TestClient,
    test_clinic: Clinic,
    test_doctor: User,
    auth_headers: dict[str, str],
    db_session: Session,
):
    other_clinic = Clinic(name="Other Active Clinic", slug="other-active-clinic", status="active")
    test_clinic.status = "suspended"
    db_session.add(other_clinic)
    db_session.commit()

    response = client.get(
        "/api/v1/admin/patients",
        headers={**auth_headers, "X-Clinic-ID": str(other_clinic.id)},
    )

    assert response.status_code == 403
    assert response.json()["access_mode"] == "suspended"


def test_postmark_webhook_compares_secret_with_constant_time_helper(
    client: TestClient, monkeypatch
):
    from app.api import webhooks

    original_compare_digest = webhooks.hmac.compare_digest
    comparisons: list[tuple[str, str]] = []

    def compare_digest(left: str, right: str) -> bool:
        comparisons.append((left, right))
        return original_compare_digest(left, right)

    monkeypatch.setattr(webhooks.hmac, "compare_digest", compare_digest)
    monkeypatch.setattr(webhooks, "WEBHOOK_SECRET", "test-postmark-secret")

    response = client.post(
        "/api/v1/webhooks/postmark",
        headers={"X-Postmark-Secret": "test-postmark-secret"},
        json={},
    )

    assert response.status_code == 200
    assert comparisons == [("test-postmark-secret", "test-postmark-secret")]


def test_checkout_return_url_must_match_exact_frontend_origin(monkeypatch):
    from app.api import payments

    monkeypatch.setattr(
        payments,
        "get_settings",
        lambda: SimpleNamespace(PUBLIC_APP_URL="https://telemed.familia-jimenez.es"),
    )

    assert payments._is_frontend_return_url(
        "https://telemed.familia-jimenez.es/payment/success?session_id={CHECKOUT_SESSION_ID}"
    )
    assert not payments._is_frontend_return_url("https://telemed.familia-jimenez.es.evil.test/")
    assert not payments._is_frontend_return_url(
        "https://telemed.familia-jimenez.es@evil.test/payment/success"
    )
    assert not payments._is_frontend_return_url("//telemed.familia-jimenez.es/payment/success")
    assert not payments._is_frontend_return_url(
        "https://telemed.familia-jimenez.es:0/payment/success"
    )