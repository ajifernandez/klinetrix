"""Bulk WhatsApp reminders by day + shift + specialty/doctor."""
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.models.addon import Addon
from app.models.consultation import Consultation
from app.models.extras import WhatsappMessageJob
from app.models.user import Patient
from app.services import reminder
from app.services.billing import addon_units_used
from app.services.whatsapp_queue import process_queue_once
from tests.test_clinic_ops import H, enable, mk_user, world  # noqa: F401


def drain_queue(db_session, send_fn=None):
    processed = 0
    while True:
        batch = process_queue_once(db_session, send_fn=send_fn)
        processed += batch
        if not batch:
            return processed


@pytest.fixture()
def clinic_day(world, db_session, monkeypatch):
    """Tomorrow: cardiologist (2 morning, 1 afternoon), pediatrician (1 morning, 1 cancelled), one patient without phone."""
    db = db_session
    db.add(Addon(code="whatsapp_reminders", name="WA", monthly_price=Decimal("29"), pricing_model="metered", included_units=1, unit_price=Decimal("0.1")))
    db.commit()
    enable(db, world["a"], "whatsapp_reminders")
    world["doc_a"].specialty = "Cardiología"
    ped = mk_user(db, "ped@a.es", "specialist", world["a"], is_medical_professional=True)
    ped.specialty, ped.full_name = "Pediatría", "Dra. Pediatra"
    pats = [Patient(full_name=f"Paciente {i}", email=f"p{i}@a.es", phone=("6000000%02d" % i) if i != 3 else None, clinic_id=world["a"].id) for i in range(1, 6)]
    db.add_all(pats)
    db.commit()
    day = (datetime.utcnow() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    spec = [(world["doc_a"], pats[0], 9, "confirmed"), (world["doc_a"], pats[1], 11, "confirmed"), (world["doc_a"], pats[2], 16, "confirmed"),
            (ped, pats[3], 10, "confirmed"), (ped, pats[4], 12, "cancelled")]
    cons = []
    for doc, pat, h, st in spec:
        c = Consultation(patient_id=pat.id, doctor_id=doc.id, clinic_id=world["a"].id, specialty=doc.specialty, scheduled_at=day.replace(hour=h),
                         status=st, duration_minutes=30)
        db.add(c)
        cons.append(c)
    db.commit()
    sent = []

    def fake_send(clinic_id, phone, text):
        sent.append((phone, text))
        return {"ok": True, "sender": {"phone": "34612345678", "name": "Clínica Demo"}}

    monkeypatch.setattr(reminder, "send_whatsapp_result", fake_send)
    return {"day": day.date().isoformat(), "cons": cons, "ped": ped, "sent": sent}


def prev(client, h, day, **kw):
    return client.get("/api/v1/addons/whatsapp/bulk/preview", params={"day": day, **kw}, headers=h).json()


def test_preview_filters_by_shift_specialty_and_doctor(client, world, clinic_day):
    h, day = H(world["recep_a"]), clinic_day["day"]
    names = lambda r: [x["patient"] for x in r["recipients"]]  # noqa: E731
    everyone = prev(client, h, day)
    assert names(everyone) == ["Paciente 1", "Paciente 4", "Paciente 2", "Paciente 3"]       # the cancelled one is never reminded
    assert names(prev(client, h, day, shift="morning")) == ["Paciente 1", "Paciente 4", "Paciente 2"]
    assert names(prev(client, h, day, shift="afternoon")) == ["Paciente 3"]
    assert names(prev(client, h, day, specialty="Pediatría")) == ["Paciente 4"]
    assert names(prev(client, h, day, doctor_id=world["doc_a"].id, shift="morning")) == ["Paciente 1", "Paciente 2"]
    assert {r["patient"]: r["has_phone"] for r in everyone["recipients"]}["Paciente 3"] is False   # shown, but flagged
    assert "mañana" in everyone["example"] and "Paciente 1" in everyone["example"] and set(everyone["specialties"]) == {"Cardiología", "Pediatría"}
    assert client.get("/api/v1/addons/whatsapp/bulk/preview", params={"day": day}, headers=H(world["owner_b"])).status_code == 402   # add-on is per clinic
    enable(world["db"], world["b"], "whatsapp_reminders")
    assert prev(client, H(world["owner_b"]), day)["recipients"] == []                         # tenant isolation


def test_bulk_send_to_a_shift_meters_usage_and_never_double_sends(client, world, db_session, clinic_day):
    h, day = H(world["recep_a"]), clinic_day["day"]
    body = {"day": day, "specialty": "Cardiología", "shift": "morning"}
    response = client.post("/api/v1/addons/whatsapp/bulk/send", json=body, headers=h)
    assert response.status_code == 202
    r = response.json()
    assert r["total"] == 2 and r["queued"] == 2 and r["sent"] == 0 and r["skipped"] == []
    assert clinic_day["sent"] == []  # the API only persists work; it does not send synchronously
    drain_queue(db_session)
    r = client.get(f"/api/v1/addons/whatsapp/bulk/jobs/{r['id']}", headers=h).json()
    assert r["status"] == "completed" and r["sent"] == 2 and r["failed_count"] == 0
    assert [p for p, _ in clinic_day["sent"]] == ["600000001", "600000002"]
    assert all("Paciente" in t and "mañana" in t for _, t in clinic_day["sent"])
    month = datetime.utcnow().strftime("%Y-%m")
    assert addon_units_used(world["a"].id, "whatsapp_reminders", month, db_session) == 2          # metered like any other message
    again = client.post("/api/v1/addons/whatsapp/bulk/send", json=body, headers=h).json()
    assert again["sent"] == 0 and {s["reason"] for s in again["skipped"]} == {"Ya recibió un mensaje hoy"}
    forced = client.post("/api/v1/addons/whatsapp/bulk/send", json={**body, "resend": True}, headers=h).json()
    assert forced["queued"] == 2
    drain_queue(db_session)
    # patient without phone is skipped, not an error; custom one-off text is used
    clinic_day["sent"].clear()
    r3 = client.post("/api/v1/addons/whatsapp/bulk/send", headers=h, json={"day": day, "shift": "afternoon", "template": "Aviso: {nombre}, cambio de hora. Llama a la clínica."}).json()
    assert r3["sent"] == 0 and r3["queued"] == 0 and r3["skipped"] == [{"id": clinic_day["cons"][2].id, "patient": "Paciente 3", "reason": "Sin teléfono"}]
    r4 = client.post("/api/v1/addons/whatsapp/bulk/send", headers=h, json={"day": day, "specialty": "Pediatría", "template": "Aviso: {nombre}, cambio de hora."}).json()
    assert r4["queued"] == 1 and r4["total"] == 1
    drain_queue(db_session)
    assert clinic_day["sent"][-1] == ("600000004", "Aviso: Paciente 4, cambio de hora.")
    ids = [c.id for c in clinic_day["cons"][:2]]
    r5 = client.post("/api/v1/addons/whatsapp/bulk/send", headers=h, json={"day": day, "consultation_ids": ids[:1], "template": "Hola {nombre}, tu cita se retrasa 15 min.", "resend": True}).json()
    assert r5["queued"] == 1
    drain_queue(db_session)
    assert clinic_day["sent"][-1][1] == "Hola Paciente 1, tu cita se retrasa 15 min."


def test_bulk_send_audit_failures_and_permissions(client, world, db_session, clinic_day, monkeypatch):
    h, day = H(world["recep_a"]), clinic_day["day"]
    monkeypatch.setattr(reminder, "send_whatsapp_result", lambda *a, **k: {"ok": False, "error": "WhatsApp desconectado", "status_code": 422})
    response = client.post("/api/v1/addons/whatsapp/bulk/send", json={"day": day, "specialty": "Cardiología"}, headers=h)
    assert response.status_code == 202
    queued = response.json()
    assert queued["sent"] == 0 and queued["queued"] == 2
    drain_queue(db_session)
    r = client.get(f"/api/v1/addons/whatsapp/bulk/jobs/{queued['id']}", headers=h).json()
    assert r["status"] == "completed" and r["failed_count"] == 2 and "desconectado" in r["failed"][0]["reason"]
    hist = client.get("/api/v1/addons/whatsapp/bulk/history", headers=h).json()
    assert hist[0]["filters"] == "Cardiología · todo el día" and hist[0]["total"] == 3 and hist[0]["failed"] == 2 and hist[0]["by"]
    assert client.post("/api/v1/addons/whatsapp/bulk/send", json={"day": day, "specialty": "Neurología"}, headers=h).status_code == 400   # nobody matches
    # doctors cannot broadcast; other clinics' appointments are unreachable; the add-on is required
    assert client.post("/api/v1/addons/whatsapp/bulk/send", json={"day": day}, headers=H(world["doc_a"])).status_code == 403
    assert client.post("/api/v1/addons/whatsapp/bulk/send", json={"day": day, "consultation_ids": [c.id for c in clinic_day["cons"]]}, headers=H(world["owner_b"])).status_code == 402
    assert client.get("/api/v1/addons/whatsapp/bulk/preview", params={"day": day, "shift": "bad"}, headers=h).status_code == 422


def test_bulk_queue_retries_and_keeps_message_payload_encrypted(client, world, db_session, clinic_day):
    from datetime import datetime, timedelta

    h, day = H(world["recep_a"]), clinic_day["day"]
    response = client.post("/api/v1/addons/whatsapp/bulk/send", json={
        "day": day,
        "consultation_ids": [clinic_day["cons"][0].id],
    }, headers=h)
    assert response.status_code == 202
    broadcast_id = response.json()["id"]
    job = db_session.query(WhatsappMessageJob).filter_by(broadcast_id=broadcast_id).one()
    assert "600000001" not in job.recipient_encrypted
    assert "Paciente 1" not in job.message_encrypted

    assert process_queue_once(db_session, send_fn=lambda *args: {
        "ok": False, "error": "Servicio temporalmente no disponible", "status_code": 503,
    }) == 1
    db_session.refresh(job)
    assert job.status == "queued" and job.attempts == 1

    job.available_at = datetime.utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert drain_queue(db_session, send_fn=lambda *args: {
        "ok": True, "sender": {"phone": "34612345678", "name": "Clínica Demo"},
    }) == 1
    db_session.refresh(job)
    assert job.status == "sent" and job.attempts == 2
    status_result = client.get(f"/api/v1/addons/whatsapp/bulk/jobs/{broadcast_id}", headers=h).json()
    assert status_result["status"] == "completed" and status_result["sent"] == 1
    activity = client.get("/api/v1/addons/whatsapp/jobs", headers=h).json()
    assert activity["counts"]["sent"] == 1 and activity["jobs"][0]["patient"] == "Paciente 1"
    assert "recipient" not in activity["jobs"][0] and "message" not in activity["jobs"][0]
    assert activity["sender_account"] == "Clínica Demo · •••• 5678"
    enable(db_session, world["b"], "whatsapp_reminders")
    assert client.get(f"/api/v1/addons/whatsapp/bulk/jobs/{broadcast_id}", headers=H(world["owner_b"])).status_code == 404
    assert client.get("/api/v1/addons/whatsapp/jobs", headers=H(world["owner_b"])).json()["jobs"] == []


def test_individual_appointment_send_is_queued(client, world, db_session, clinic_day):
    consultation = clinic_day["cons"][0]
    response = client.post(f"/api/v1/addons/whatsapp/send/{consultation.id}", headers=H(world["recep_a"]))
    assert response.status_code == 202
    result = response.json()
    assert result["queued"] is True
    assert clinic_day["sent"] == []

    drain_queue(db_session)
    status_result = client.get(
        f"/api/v1/addons/whatsapp/bulk/jobs/{result['broadcast_id']}",
        headers=H(world["recep_a"]),
    ).json()
    assert status_result["status"] == "completed" and status_result["sent"] == 1
    assert status_result["requested_by"] == world["recep_a"].full_name
    assert status_result["sender_account"] == "Clínica Demo · •••• 5678"


def test_one_hour_reminder_is_queued_and_marked_only_after_delivery(world, db_session, clinic_day):
    consultation = clinic_day["cons"][0]
    consultation.scheduled_at = datetime.utcnow() + timedelta(minutes=30)
    consultation.remind_whatsapp = True
    db_session.commit()

    assert reminder.send_reminder_1h(db_session) == 1
    assert consultation.reminder_1h_sent_at is None
    assert process_queue_once(db_session, send_fn=lambda *args: {
        "ok": False, "error": "WhatsApp temporalmente desconectado", "status_code": 503,
    }) == 1
    db_session.refresh(consultation)
    assert consultation.reminder_1h_sent_at is None

    job = db_session.query(WhatsappMessageJob).one()
    job.available_at = datetime.utcnow() - timedelta(seconds=1)
    db_session.commit()
    assert drain_queue(db_session, send_fn=lambda *args: {"ok": True}) == 1
    db_session.refresh(consultation)
    assert consultation.reminder_1h_sent_at is not None


def test_overlap_and_custom_duration(client, world, db_session):
    from datetime import datetime, timedelta
    from tests.test_clinic_ops import H
    h = H(world["recep_a"])
    p = client.post("/api/v1/clinic/patients" , headers=h, json={}) if False else None
    from app.models.user import Patient
    pats = [Patient(full_name=f"Sol {i}", email=f"sol{i}@a.es", clinic_id=world["a"].id) for i in range(3)]
    db_session.add_all(pats); db_session.commit()
    start = (datetime.utcnow() + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0).isoformat()
    body = {"doctor_id": world["doc_a"].id, "start": start, "duration": 45}
    r = client.post("/api/v1/agenda/appointments", headers=h, json={**body, "patient_id": pats[0].id}).json()
    assert r["duration"] == 45
    again = client.post("/api/v1/agenda/appointments", headers=h, json={**body, "patient_id": pats[1].id})
    assert again.status_code == 409 and "ya tiene una cita" in again.json()["detail"]
    ok = client.post("/api/v1/agenda/appointments", headers=h, json={**body, "patient_id": pats[1].id, "overlap": True, "duration": 15})
    assert ok.status_code == 201 and ok.json()["duration"] == 15
    third = client.post("/api/v1/agenda/appointments", headers=h, json={**body, "patient_id": pats[2].id})
    assert third.status_code == 409
    mv = client.patch(f"/api/v1/agenda/appointments/{ok.json()['id']}", headers=h, json={"duration": 20, "overlap": True})
    assert mv.status_code == 200 and mv.json()["duration"] == 20
