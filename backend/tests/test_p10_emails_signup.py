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
        def send_welcome_email(self, to, name, clinic_name=""):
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
