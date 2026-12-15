from urllib.parse import parse_qs, urlsplit

from fastapi import Depends
import pytest
from sqlalchemy.orm import Session

from app.api.portal import current_patients
from app.core.config import get_settings
from app.core.security import get_password_hash
from app.db.session import get_db
from app.main import app
from app.models.oauth import OAuthIdentity
from app.models.user import Patient, User


def configure_google_oauth(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "test-google-client")
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "test-google-secret")
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_REDIRECT_URI", "https://app.example.test/api/v1/auth/google/callback")
    monkeypatch.setattr(settings, "PUBLIC_APP_URL", "https://app.example.test")
    monkeypatch.setattr(settings, "ENV", "test")


def callback_params(response):
    callback = urlsplit(response.headers["location"])
    return parse_qs(callback.query)


def test_staff_google_link_is_explicit_and_then_can_sign_in(
    client, db_session, test_doctor, doctor_access_token, monkeypatch
):
    from app.api import auth as auth_api

    configure_google_oauth(monkeypatch)

    async def verified_google_profile(code, verifier):
        assert code == "test-code"
        assert verifier
        return {"subject": "google-subject-staff", "email": "staff@gmail.test", "name": "Clinic Staff"}

    monkeypatch.setattr(auth_api, "exchange_code_for_google_profile", verified_google_profile)
    headers = {"Authorization": f"Bearer {doctor_access_token}"}

    start = client.post("/api/v1/auth/google/link/start", headers=headers)
    assert start.status_code == 200, start.text
    assert start.json()["authorization_url"].startswith("https://accounts.google.com/")
    assert start.json()["state"]
    callback = client.get(
        "/api/v1/auth/google/callback",
        params={"state": start.json()["state"], "code": "test-code"},
        follow_redirects=False,
    )
    assert callback.status_code == 303
    callback_query = callback_params(callback)
    assert callback_query["flow"] == ["staff_link"]
    ticket = callback_query["ticket"][0]
    assert db_session.query(OAuthIdentity).count() == 0

    linked = client.post(
        "/api/v1/auth/google/link/complete",
        headers=headers,
        json={"ticket": ticket},
    )
    assert linked.status_code == 200, linked.text
    assert linked.json() == {"linked": True, "return_to": "/account/security"}
    identity = db_session.query(OAuthIdentity).one()
    assert identity.user_id == test_doctor.id
    assert identity.provider_email == "staff@gmail.test"

    start_login = client.post(
        "/api/v1/auth/google/login/start",
        json={"workstation_id": "oauth-browser-session-123"},
    )
    assert start_login.status_code == 200, start_login.text
    login_callback = client.get(
        "/api/v1/auth/google/callback",
        params={"state": start_login.json()["state"], "code": "test-code"},
        follow_redirects=False,
    )
    login_query = callback_params(login_callback)
    assert login_query["flow"] == ["staff_login"]
    login = client.post("/api/v1/auth/google/exchange", json={"ticket": login_query["ticket"][0]})
    assert login.status_code == 200, login.text
    assert login.json()["access_token"]
    profile = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["preferred_language"] == "es"


def test_unlinked_google_account_does_not_create_a_user(client, db_session, monkeypatch):
    from app.api import auth as auth_api

    configure_google_oauth(monkeypatch)

    async def verified_google_profile(code, verifier):
        return {"subject": "google-subject-unlinked", "email": "new@gmail.test", "name": "New User"}

    monkeypatch.setattr(auth_api, "exchange_code_for_google_profile", verified_google_profile)
    existing_user = User(
        email="new@gmail.test",
        full_name="Existing User",
        hashed_password=get_password_hash("temporary-password"),
        role="specialist",
        is_active=True,
    )
    db_session.add(existing_user)
    db_session.commit()
    existing_user_id = existing_user.id
    before = db_session.query(OAuthIdentity).count()
    start = client.post("/api/v1/auth/google/login/start", json={})
    response = client.get(
        "/api/v1/auth/google/callback",
        params={"state": start.json()["state"], "code": "test-code"},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert "oauth_error=not_linked" in response.headers["location"]
    assert db_session.query(OAuthIdentity).count() == before
    assert db_session.query(User).filter(User.id == existing_user_id).one().id == existing_user_id
    replay = client.get(
        "/api/v1/auth/google/callback",
        params={"state": start.json()["state"], "code": "test-code"},
        follow_redirects=False,
    )
    assert "oauth_error=invalid_state" in replay.headers["location"]
    assert db_session.query(Patient).filter(Patient.email == "new@gmail.test").first() is None


def test_patient_google_link_is_explicit_and_scoped_to_portal_account(
    client, db_session: Session, test_clinic, monkeypatch
):
    from app.api import auth as auth_api, portal as portal_api

    configure_google_oauth(monkeypatch)
    patient = Patient(
        full_name="Portal Patient",
        email="portal-google@example.test",
        phone="+34000000000",
        clinic_id=test_clinic.id,
    )
    db_session.add(patient)
    db_session.commit()
    patient_id = patient.id

    def current_patient_records(db: Session = Depends(get_db)):
        return db.query(Patient).filter(Patient.id == patient_id).all()

    monkeypatch.setitem(app.dependency_overrides, current_patients, current_patient_records)
    monkeypatch.setattr(portal_api, "_eligible_patients", lambda db, email_hash: [patient])

    async def verified_google_profile(code, verifier):
        return {"subject": "google-subject-patient", "email": "portal@gmail.test", "name": "Portal User"}

    monkeypatch.setattr(auth_api, "exchange_code_for_google_profile", verified_google_profile)
    start = client.post("/api/v1/portal/google/link/start")
    assert start.status_code == 200, start.text
    callback = client.get(
        "/api/v1/auth/google/callback",
        params={"state": start.json()["state"], "code": "test-code"},
        follow_redirects=False,
    )
    assert callback.status_code == 303
    callback_query = callback_params(callback)
    assert callback_query["flow"] == ["patient_link"]
    assert db_session.query(OAuthIdentity).filter_by(patient_email_hash=patient.email_hash).first() is None

    linked = client.post(
        "/api/v1/portal/google/link/complete",
        json={"ticket": callback_query["ticket"][0]},
    )
    assert linked.status_code == 200, linked.text
    identity = db_session.query(OAuthIdentity).filter_by(patient_email_hash=patient.email_hash).one()
    assert identity.provider_email == "portal@gmail.test"

    start_login = client.post("/api/v1/portal/google/login/start")
    assert start_login.status_code == 200, start_login.text
    login_callback = client.get(
        "/api/v1/auth/google/callback",
        params={"state": start_login.json()["state"], "code": "test-code"},
        follow_redirects=False,
    )
    login_query = callback_params(login_callback)
    assert login_query["flow"] == ["patient_login"]
    login = client.post(
        "/api/v1/portal/google/exchange",
        json={"ticket": login_query["ticket"][0]},
    )
    assert login.status_code == 200, login.text
    profile = client.get(
        "/api/v1/portal/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert profile.status_code == 200, profile.text
    assert profile.json()["full_name"] == "Portal Patient"


def test_oauth_state_contains_pkce_verifier_and_is_single_use(monkeypatch):
    import hashlib
    from base64 import urlsafe_b64encode

    from app.services.google_oauth import create_google_authorization_url
    from app.services.redis_store import store

    configure_google_oauth(monkeypatch)
    authorization_url, state = create_google_authorization_url(
        flow="staff", purpose="login", return_to="/login"
    )
    query = parse_qs(urlsplit(authorization_url).query)
    state_data = store.consume_token(f"google_oauth_state:{state}")
    assert query["state"] == [state]
    assert query["code_challenge_method"] == ["S256"]
    assert state_data["code_verifier"]
    challenge = urlsafe_b64encode(hashlib.sha256(state_data["code_verifier"].encode()).digest()).decode().rstrip("=")
    assert query["code_challenge"] == [challenge]
    assert store.consume_token(f"google_oauth_state:{state}") is None


def test_production_oauth_fails_closed_without_redis(monkeypatch):
    from app.services.google_oauth import GoogleOAuthError, create_google_authorization_url
    from app.services.redis_store import store

    configure_google_oauth(monkeypatch)
    settings = get_settings()
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(store, "_redis", None)

    with pytest.raises(GoogleOAuthError) as error:
        create_google_authorization_url(flow="staff", purpose="login", return_to="/login")

    assert error.value.code == "oauth_state_store_unavailable"


def test_google_identity_can_be_linked_once_per_staff_and_patient_account(
    db_session, test_doctor, test_patient
):
    staff_identity = OAuthIdentity(
        provider="google",
        subject="shared-google-subject",
        provider_email="shared@gmail.test",
        user_id=test_doctor.id,
    )
    patient_identity = OAuthIdentity(
        provider="google",
        subject="shared-google-subject",
        provider_email="shared@gmail.test",
        patient_email_hash=test_patient.email_hash,
    )
    db_session.add_all([staff_identity, patient_identity])
    db_session.commit()

    assert db_session.query(OAuthIdentity).filter_by(subject="shared-google-subject").count() == 2