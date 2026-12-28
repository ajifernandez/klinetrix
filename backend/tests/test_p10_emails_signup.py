from tests.test_phase8 import free_plan, signup, signup_mod  # noqa: F401  (fixtures/helpers reused)


def test_password_reset_email_links_to_the_real_app(monkeypatch):
    from app.core.config import get_settings
    from app.services.email import EmailService

    sent = {}
    svc = EmailService()
    monkeypatch.setattr(svc, "_send", lambda to, subject, html, pdf=None: sent.update(html=html))
    svc.send_password_reset_email("a@b.es", "Ana", "tok123")
    assert f"{get_settings().PUBLIC_APP_URL}/reset-password?token=tok123" in sent["html"]
    assert "tuclinica.com" not in sent["html"]


def test_transactional_footer_has_no_dead_unsubscribe_link():
    from app.services.email_templates import _footer

    assert "unsubscribe" not in _footer("Clínica X").lower()


def test_signup_sends_verification_email_and_survives_mail_failure(client, free_plan, monkeypatch):
    verification_emails = []
    welcome_emails = []

    class Svc:
        def send_email_verification_email(self, to, name, token, language="es"):
            verification_emails.append((to, token))

        def send_welcome_email(self, to, name, clinic_name="", language="es"):
            welcome_emails.append((to, clinic_name))

    monkeypatch.setattr("app.services.email.get_email_service", lambda: Svc())
    monkeypatch.setattr("app.api.auth.get_email_service", lambda: Svc())
    signup_mod._hits.clear()
    r = signup(client, {"clinic_name": "Clínica Bienvenida", "owner_name": "Eva", "email": "eva@bienvenida.es", "password": "supersecreta1"}, verify=False)
    assert r.status_code == 201 and verification_emails[0][0] == "eva@bienvenida.es"
    assert welcome_emails == []
    verified = client.post("/api/v1/auth/verify-email", json={"token": verification_emails[0][1]})
    assert verified.status_code == 200
    assert welcome_emails == [("eva@bienvenida.es", "Clínica Bienvenida")]

    class Boom:
        def send_email_verification_email(self, *a, **k):
            raise RuntimeError("smtp down")

    monkeypatch.setattr("app.services.email.get_email_service", lambda: Boom())
    signup_mod._hits.clear()
    r = signup(client, {"clinic_name": "Otra", "owner_name": "Eva", "email": "eva2@bienvenida.es", "password": "supersecreta1"}, verify=False)
    assert r.status_code == 201  # signup is not undone by a mail failure


def test_signup_requires_email_verification_before_access(client, free_plan, monkeypatch):
    sent = []

    class Svc:
        def send_email_verification_email(self, to, name, token, language="es"):
            sent.append((to, token))

    monkeypatch.setattr("app.services.email.get_email_service", lambda: Svc())
    monkeypatch.setattr("app.api.auth.get_email_service", lambda: Svc())
    signup_mod._hits.clear()
    response = signup(client, {
        "clinic_name": "Verificación",
        "owner_name": "Eva",
        "email": "eva@verificacion.es",
        "password": "supersecreta1",
        "demo_data": False,
    }, verify=False)

    assert response.status_code == 201, response.text
    assert response.json()["verification_required"] is True
    assert "access_token" not in response.json()
    assert len(sent) == 1 and sent[0][0] == "eva@verificacion.es"

    login_headers = {"X-Workstation-ID": "verification-browser-profile"}
    login = client.post("/api/v1/auth/login", headers=login_headers, json={"email": "eva@verificacion.es", "password": "supersecreta1"})
    assert login.status_code == 403

    verified = client.post("/api/v1/auth/verify-email", json={"token": sent[0][1]})
    assert verified.status_code == 200
    assert client.post("/api/v1/auth/login", headers=login_headers, json={"email": "eva@verificacion.es", "password": "supersecreta1"}).status_code == 200

    reused = client.post("/api/v1/auth/verify-email", json={"token": sent[0][1]})
    assert reused.status_code == 400


def test_resend_verification_is_non_enumerating_and_rotates_the_token(client, free_plan, monkeypatch):
    from app.models.user import User
    from tests.conftest import TestingSessionLocal

    sent = []

    class Svc:
        def send_email_verification_email(self, to, name, token, language="es"):
            sent.append(token)

    monkeypatch.setattr("app.services.email.get_email_service", lambda: Svc())
    _reset_store()
    signup_mod._hits.clear()
    signup(client, {
        "clinic_name": "Reenvío",
        "owner_name": "Eva",
        "email": "eva@reenvio.es",
        "password": "supersecreta1",
        "demo_data": False,
    }, verify=False)
    assert len(sent) == 1

    existing = client.post("/api/v1/auth/verify-email/resend", json={"email": "eva@reenvio.es"})
    missing = client.post("/api/v1/auth/verify-email/resend", json={"email": "nadie@reenvio.es"})
    assert existing.status_code == missing.status_code == 200
    assert existing.json() == missing.json()
    assert len(sent) == 2 and sent[0] != sent[1]

    with TestingSessionLocal() as db:
        user = db.query(User).filter(User.email == "eva@reenvio.es").one()
        assert user.email_verified is False
        assert user.email_verification_token != sent[1]
    assert client.post("/api/v1/auth/verify-email", json={"token": sent[0]}).status_code == 400
    assert client.post("/api/v1/auth/verify-email", json={"token": sent[1]}).status_code == 200


def test_expired_email_verification_token_is_rejected(client, free_plan, monkeypatch, db_session):
    from datetime import datetime, timedelta
    from app.models.user import User

    sent = []

    class Svc:
        def send_email_verification_email(self, to, name, token, language="es"):
            sent.append(token)

    monkeypatch.setattr("app.services.email.get_email_service", lambda: Svc())
    _reset_store()
    signup_mod._hits.clear()
    signup(client, {
        "clinic_name": "Caducidad",
        "owner_name": "Eva",
        "email": "eva@caducidad.es",
        "password": "supersecreta1",
        "demo_data": False,
    }, verify=False)
    user = db_session.query(User).filter(User.email == "eva@caducidad.es").one()
    user.email_verification_expires = datetime.utcnow() - timedelta(seconds=1)
    db_session.commit()

    response = client.post("/api/v1/auth/verify-email", json={"token": sent[0]})
    assert response.status_code == 400
    assert db_session.query(User).filter(User.id == user.id, User.email_verified.is_(False)).count() == 1


def test_reset_confirm_enforces_min_length(client):
    r = client.post("/api/v1/auth/reset-password-confirm", json={"token": "x", "new_password": "short"})
    assert r.status_code == 422


def _reset_store():
    from app.services.redis_store import store

    store._in_memory.clear()
    store._in_memory_expiry.clear()


def test_reset_request_same_response_existing_or_not_and_only_mails_real_user(client, free_plan, monkeypatch):
    sent = []

    class Svc:
        def send_welcome_email(self, *a, **k):
            pass

        def send_password_reset_email(self, to, name, token, language="es"):
            sent.append(to)

    monkeypatch.setattr("app.services.email.get_email_service", lambda: Svc())
    monkeypatch.setattr("app.api.auth.get_email_service", lambda: Svc())
    _reset_store()
    signup_mod._hits.clear()
    assert signup(client, {"clinic_name": "Reset", "owner_name": "Ana", "email": "ana@reset.es", "password": "supersecreta1"}).status_code == 201

    real = client.post("/api/v1/auth/reset-password", json={"email": "ana@reset.es"})
    ghost = client.post("/api/v1/auth/reset-password", json={"email": "nadie@reset.es"})
    assert real.status_code == ghost.status_code == 200
    assert real.json() == ghost.json()
    assert sent == ["ana@reset.es"]


def test_reset_request_mail_failure_does_not_change_response(client, free_plan, monkeypatch):
    class Boom:
        def send_welcome_email(self, *a, **k):
            pass

        def send_password_reset_email(self, *a):
            raise RuntimeError("smtp down")

    monkeypatch.setattr("app.api.auth.get_email_service", lambda: Boom())
    _reset_store()
    signup_mod._hits.clear()
    signup(client, {"clinic_name": "Boom", "owner_name": "Bo", "email": "bo@boom.es", "password": "supersecreta1"})
    ok = client.post("/api/v1/auth/reset-password", json={"email": "bo@boom.es"})
    ghost = client.post("/api/v1/auth/reset-password", json={"email": "x@boom.es"})
    assert ok.status_code == 200 and ok.json() == ghost.json()


def test_reset_request_rate_limited_per_email_silently_and_per_ip_with_429(client, free_plan, monkeypatch):
    sent = []

    class Svc:
        def send_welcome_email(self, *a, **k):
            pass

        def send_password_reset_email(self, to, name, token, language="es"):
            sent.append(to)

    monkeypatch.setattr("app.api.auth.get_email_service", lambda: Svc())
    monkeypatch.setattr("app.services.email.get_email_service", lambda: Svc())
    _reset_store()
    signup_mod._hits.clear()
    signup(client, {"clinic_name": "Lim", "owner_name": "Li", "email": "li@lim.es", "password": "supersecreta1"})
    _reset_store()
    rs = [client.post("/api/v1/auth/reset-password", json={"email": "li@lim.es"}) for _ in range(5)]
    assert all(r.status_code == 200 for r in rs) and len({r.text for r in rs}) == 1
    assert sent == ["li@lim.es"] * 3  # 4th and 5th silently dropped

    _reset_store()
    codes = [client.post("/api/v1/auth/reset-password", json={"email": f"u{i}@x.es"}).status_code for i in range(12)]
    assert codes[:10] == [200] * 10 and codes[10:] == [429, 429]


def test_reset_email_is_sent_after_response_not_inline(client, free_plan, monkeypatch, db_session=None):
    """Existing and unknown accounts take the same synchronous path; mail goes to a background task."""
    from fastapi import BackgroundTasks
    from types import SimpleNamespace

    from app.api import auth as auth_mod
    from app.schemas.user import PasswordReset

    inline = []
    monkeypatch.setattr(auth_mod, "_send_reset_email", lambda *a: inline.append(a))
    _reset_store()
    signup_mod._hits.clear()
    signup(client, {"clinic_name": "Bg", "owner_name": "Bg", "email": "bg@bg.es", "password": "supersecreta1"})
    _reset_store()
    from app.db.session import get_db

    db = next(client.app.dependency_overrides[get_db]())
    http = SimpleNamespace(client=SimpleNamespace(host="9.9.9.9"))
    real_bg, ghost_bg = BackgroundTasks(), BackgroundTasks()
    r1 = auth_mod.reset_password(PasswordReset(email="bg@bg.es"), http, real_bg, db)
    r2 = auth_mod.reset_password(PasswordReset(email="no@bg.es"), http, ghost_bg, db)
    assert r1 == r2
    assert inline == []  # nothing sent inline
    assert len(real_bg.tasks) == 1 and len(ghost_bg.tasks) == 0


def test_reset_token_is_stored_hashed_and_still_works(client, free_plan, monkeypatch):
    from app.models.user import User
    from tests.conftest import TestingSessionLocal

    sent = []

    class Svc:
        def send_welcome_email(self, *a, **k):
            pass

        def send_password_reset_email(self, to, name, token, language="es"):
            sent.append(token)

    monkeypatch.setattr("app.api.auth.get_email_service", lambda: Svc())
    monkeypatch.setattr("app.services.email.get_email_service", lambda: Svc())
    _reset_store()
    signup_mod._hits.clear()
    signup(client, {"clinic_name": "Hash", "owner_name": "Ha", "email": "ha@hash.es", "password": "supersecreta1"})
    _reset_store()
    assert client.post("/api/v1/auth/reset-password", json={"email": "ha@hash.es"}).status_code == 200
    raw = sent[0]
    db = TestingSessionLocal()
    try:
        stored = db.query(User).filter(User.email == "ha@hash.es").first().password_reset_token
    finally:
        db.close()
    assert stored and stored != raw  # DB holds only the hash
    assert client.post("/api/v1/auth/reset-password-confirm", json={"token": stored, "new_password": "nuevaclave123"}).status_code == 400  # hash is not a credential
    assert client.post("/api/v1/auth/reset-password-confirm", json={"token": raw, "new_password": "nuevaclave123"}).status_code == 200
