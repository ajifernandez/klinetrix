from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

from app.models.consultation import Consultation
from app.models.user import Patient
from app.services.patient_access import booking_token
from tests.test_clinic_ops import enable, world  # noqa: F401  (fixture)


class Mail:
    def __init__(self):
        self.verify, self.confirm, self.doctor, self.demo = [], [], [], []

    def send_booking_verification(self, to, name, c, url, clinic_name=""):
        self.verify.append((to, url))

    def send_consultation_confirmation(self, to, name, c, clinic_name=""):
        self.confirm.append((to, c.jitsi_room_url))

    def send_doctor_notification(self, *a, **k):
        self.doctor.append(1)

    def send_demo_request_notification(self, *a, **k):
        self.demo.append(a)


def _reset_store():
    from app.services.redis_store import store

    store._in_memory.clear()
    store._in_memory_expiry.clear()


def _book(client, world, days=2, email="pac@x.es"):
    return client.post("/api/v1/consultations/public/book", json={
        "patient": {"full_name": "Pac", "email": email, "phone": "611111111"},
        "doctor_id": world["doc_a"].id, "specialty": "General", "accept_privacy": True,
        "scheduled_at": (datetime.utcnow() + timedelta(days=days)).replace(hour=10, minute=0, second=0, microsecond=0).isoformat(),
        "duration_minutes": 30})


def test_booking_is_pending_until_email_confirmed(client, world, monkeypatch):
    mail = Mail()
    monkeypatch.setattr("app.api.consultations.get_email_service", lambda: mail)
    _reset_store()
    enable(world["db"], world["a"], "online_booking")
    enable(world["db"], world["a"], "video_consultation")

    r = _book(client, world)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["verification_required"] is True and j["waiting_room_url"] is None
    assert j["consultation"]["consultation_type"] == "in_person"
    assert j["consultation"]["status"] == "pending" and "jitsi_room_url" not in j["consultation"]
    cid = j["consultation"]["id"]
    assert len(mail.verify) == 1 and f"id={cid}&t={booking_token(cid)}" in mail.verify[0][1]
    assert "clinic=a" in mail.verify[0][1]
    assert mail.doctor == [] and mail.confirm == []  # nothing is confirmed or notified yet

    patient_count = world["db"].query(Patient).count()
    assert _book(client, world, email="otro@x.es").status_code == 409  # the pending booking holds the slot
    assert world["db"].query(Patient).count() == patient_count

    assert client.post("/api/v1/consultations/public/confirm", json={"id": cid, "t": "bad"}).status_code == 404
    assert client.post("/api/v1/consultations/public/confirm", json={"id": 99999, "t": "bad"}).status_code == 404
    ok = client.post("/api/v1/consultations/public/confirm", json={"id": cid, "t": booking_token(cid)})
    assert ok.status_code == 200 and ok.json() == {"status": "confirmed", "waiting_room_url": None}
    assert len(mail.confirm) == 1 and mail.confirm[0][1] is None and mail.doctor == [1]
    again = client.post("/api/v1/consultations/public/confirm", json={"id": cid, "t": booking_token(cid)})
    assert again.status_code == 200 and len(mail.confirm) == 1  # idempotent: no second email


@pytest.mark.parametrize("fails_by_exception", [True, False])
def test_failed_verification_email_does_not_hold_booking_slot(
    client, world, monkeypatch, fails_by_exception
):
    class BrokenMail:
        def send_booking_verification(self, *args, **kwargs):
            if fails_by_exception:
                raise RuntimeError("mail unavailable")
            return {"success": False}

    monkeypatch.setattr(
        "app.api.consultations.get_email_service", lambda: BrokenMail()
    )
    _reset_store()
    enable(world["db"], world["a"], "online_booking")

    first = _book(client, world)
    assert first.status_code == 200
    assert first.json()["patient_email_sent"] is False

    consultation_id = first.json()["consultation"]["id"]
    consultation = world["db"].get(Consultation, consultation_id)
    assert consultation.status == "cancelled"
    assert consultation.verification_expires_at is None
    retry = _book(client, world, email="retry@x.es")
    assert retry.status_code == 200


def test_unconfirmed_booking_lapses_and_frees_the_slot(client, world, monkeypatch):
    monkeypatch.setattr("app.api.consultations.get_email_service", lambda: Mail())
    _reset_store()
    enable(world["db"], world["a"], "online_booking")
    cid = _book(client, world, days=3).json()["consultation"]["id"]
    world["db"].execute(text("UPDATE consultations SET verification_expires_at = :t WHERE id = :i"),
                        {"t": datetime.utcnow() - timedelta(minutes=1), "i": cid})
    world["db"].commit()

    assert client.post("/api/v1/consultations/public/confirm", json={"id": cid, "t": booking_token(cid)}).status_code == 410
    world["db"].expire_all()
    assert world["db"].get(Consultation, cid).status == "cancelled"
    assert _book(client, world, days=3, email="nuevo@x.es").status_code == 200  # slot is free again


def test_demo_request_consent_honeypot_rate_limit_and_encrypted_storage(client, db_session, superadmin_auth_headers, monkeypatch):
    mail = Mail()
    monkeypatch.setattr("app.api.leads.get_email_service", lambda: mail)
    monkeypatch.setenv("DEMO_REQUEST_NOTIFY_EMAIL", "ventas@x.es")
    _reset_store()
    url = "/api/v1/public/demo-request"
    body = {"name": "Dra. Pérez", "clinic_name": "Clínica Sol", "email": "perez@sol.es", "phone": "600000000",
            "message": "Quiero ver agenda", "contact_consent": True}
    assert client.post(url, json={**body, "contact_consent": False}).status_code == 422
    assert client.post(url, json={**body, "website": "http://spam"}).json() == {"ok": True}  # honeypot: silently dropped
    assert mail.demo == []
    assert client.post(url, json=body).status_code == 201
    assert len(mail.demo) == 1 and mail.demo[0][0] == "ventas@x.es"

    raw = db_session.execute(text("SELECT email, name FROM demo_requests")).fetchall()
    assert len(raw) == 1 and "perez@sol.es" not in raw[0][0] and "Pérez" not in raw[0][1]  # PII encrypted at rest
    rows = client.get("/api/v1/platform/demo-requests", headers=superadmin_auth_headers).json()
    assert rows[0]["email"] == "perez@sol.es" and rows[0]["status"] == "new"
    assert client.patch(f"/api/v1/platform/demo-requests/{rows[0]['id']}", json={"status": "contacted"}, headers=superadmin_auth_headers).json()["status"] == "contacted"

    codes = [client.post(url, json=body).status_code for _ in range(6)]
    assert codes[-1] == 429


def test_demo_requests_inbox_is_superadmin_only(client, auth_headers):
    assert client.get("/api/v1/platform/demo-requests").status_code == 401
    assert client.get("/api/v1/platform/demo-requests", headers=auth_headers).status_code == 403
