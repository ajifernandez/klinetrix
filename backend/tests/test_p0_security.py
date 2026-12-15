def test_pending_emails_superadmin_only(client, auth_headers, superadmin_auth_headers):
    assert client.get("/api/v1/admin/pending-emails", headers=auth_headers).status_code == 403
    assert client.post("/api/v1/admin/pending-emails/clear", headers=auth_headers).status_code == 403
    assert client.get("/api/v1/admin/pending-emails", headers=superadmin_auth_headers).status_code == 200


def test_checkout_session_requires_auth(client):
    body = {"consultation_id": 1, "success_url": "https://evil.test/", "cancel_url": "https://evil.test/"}
    assert client.post("/api/v1/payments/checkout-session", json=body).status_code == 401


def test_checkout_session_rejects_foreign_return_url(client, auth_headers, test_consultation):
    body = {"consultation_id": test_consultation.id, "success_url": "https://evil.test/", "cancel_url": "https://evil.test/"}
    r = client.post("/api/v1/payments/checkout-session", json=body, headers=auth_headers)
    assert r.status_code == 400


def test_dev_reset_guards_and_wipes_but_keeps_superadmin_and_plans(client, db_session, auth_headers, superadmin_auth_headers, test_consultation, monkeypatch):
    from app.models.consultation import Consultation
    from app.models.plan import Plan
    from app.models.user import User

    url = "/api/v1/platform/dev-reset"
    ok = {"confirm": "BORRAR TODO"}
    assert client.post(url, json=ok, headers=auth_headers).status_code == 403  # not superadmin
    assert client.post(url, json={"confirm": "borrar"}, headers=superadmin_auth_headers).status_code == 400
    assert db_session.query(Consultation).count() >= 1  # wrong phrase deleted nothing

    monkeypatch.setattr("app.api.platform._dev_reset_enabled", lambda: False)
    assert client.get(url, headers=superadmin_auth_headers).json()["enabled"] is False
    assert client.post(url, json=ok, headers=superadmin_auth_headers).status_code == 403
    assert db_session.query(Consultation).count() >= 1

    monkeypatch.undo()
    plans_before = db_session.query(Plan).count()
    r = client.post(url, json=ok, headers=superadmin_auth_headers)
    assert r.status_code == 200, r.text
    db_session.expire_all()
    assert db_session.query(Consultation).count() == 0
    assert [u.is_superuser for u in db_session.query(User).all()] == [True]
    assert db_session.query(Plan).count() == plans_before


def test_room_names_have_128_bits_of_entropy_and_are_unique():
    import re

    from app.services.video_rooms import new_room_name

    names = {new_room_name(7) for _ in range(200)}
    assert len(names) == 200
    assert all(re.fullmatch(r"Klinetrix_7_[0-9a-f]{32}", n) for n in names)


def test_both_room_generators_use_the_shared_helper(monkeypatch):
    from app.api import consultations

    monkeypatch.setattr("app.api.consultations.new_room_name", lambda cid: f"fixed_{cid}")
    name, url = consultations._generate_jitsi_room(3)
    assert name == "fixed_3" and url.endswith("/fixed_3")
    import app.api.video as video
    assert video.new_room_name.__module__ == "app.services.video_rooms"
