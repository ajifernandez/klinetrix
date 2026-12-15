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


def test_signup_sends_welcome_email_and_survives_mail_failure(client, free_plan, monkeypatch):
    calls = []

    class Svc:
        def send_welcome_email(self, to, name, clinic_name="", language="es"):
            calls.append((to, clinic_name))

    monkeypatch.setattr("app.services.email.get_email_service", lambda: Svc())
    signup_mod._hits.clear()
    r = signup(client, {"clinic_name": "Clínica Bienvenida", "owner_name": "Eva", "email": "eva@bienvenida.es", "password": "supersecreta1"})
    assert r.status_code == 201 and calls == [("eva@bienvenida.es", "Clínica Bienvenida")]

    class Boom:
        def send_welcome_email(self, *a, **k):
            raise RuntimeError("smtp down")

    monkeypatch.setattr("app.services.email.get_email_service", lambda: Boom())
    signup_mod._hits.clear()
    r = signup(client, {"clinic_name": "Otra", "owner_name": "Eva", "email": "eva2@bienvenida.es", "password": "supersecreta1"})
    assert r.status_code == 201  # signup is not undone by a mail failure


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
