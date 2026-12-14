"""Agenda, add-on gating, documents, self-invoices, logo and Plytix-style platform invoicing."""
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app.models.addon import Addon, ClinicAddon
from app.models.consultation import Consultation, Payment
from app.models.plan import Invoice
from app.models.saas import ClinicBilling
from app.services import gateway
from app.services.billing import calculate_monthly_bill
from app.services.saas_billing import charge_invoice, credit_note, register_invoice, run_billing
from tests.test_clinic_ops import H, enable, make_consultation, mk_user, world  # noqa: F401


def next_monday_10():
    d = datetime.utcnow() + timedelta(days=7)
    d = d - timedelta(days=d.weekday())
    return d.replace(hour=10, minute=0, second=0, microsecond=0)


# ─── agenda ────────────────────────────────────────────────────────────────

def test_agenda_create_conflict_and_week_query(client, world):
    start = next_monday_10()
    body = {"doctor_id": world["doc_a"].id, "patient_id": world["pat_a"].id, "start": start.isoformat(), "duration": 30}
    r = client.post("/api/v1/agenda/appointments", json=body, headers=H(world["recep_a"]))
    assert r.status_code == 201, r.text
    # overlapping slot for the same doctor -> 409; adjacent slot is fine
    body2 = {**body, "start": (start + timedelta(minutes=15)).isoformat()}
    assert client.post("/api/v1/agenda/appointments", json=body2, headers=H(world["recep_a"])).status_code == 409
    body3 = {**body, "start": (start + timedelta(minutes=30)).isoformat()}
    assert client.post("/api/v1/agenda/appointments", json=body3, headers=H(world["recep_a"])).status_code == 201

    d = start.date()
    wk = client.get(f"/api/v1/agenda?from={d}&to={d + timedelta(days=6)}", headers=H(world["recep_a"])).json()
    assert len(wk["items"]) == 2 and wk["config"]["start_hour"] == 8
    assert [x["id"] for x in wk["doctors"]] == [world["doc_a"].id]
    # trailing slash (nginx) also works
    assert client.get(f"/api/v1/agenda/?from={d}&to={d}", headers=H(world["recep_a"])).status_code == 200
    # the doctor only sees their own column; another clinic sees nothing
    assert len(client.get(f"/api/v1/agenda?from={d}&to={d}", headers=H(world["doc_a"])).json()["items"]) == 2
    assert client.get(f"/api/v1/agenda?from={d}&to={d}", headers=H(world["owner_b"])).json()["items"] == []

    # moving into a busy slot is refused, cancelling frees it
    first = r.json()["id"]
    second = client.get(f"/api/v1/agenda?from={d}&to={d}", headers=H(world["owner_a"])).json()["items"][1]["id"]
    assert client.patch(f"/api/v1/agenda/appointments/{second}", json={"start": start.isoformat()}, headers=H(world["owner_a"])).status_code == 409
    assert client.patch(f"/api/v1/agenda/appointments/{first}", json={"status": "cancelled"}, headers=H(world["owner_a"])).status_code == 200
    assert client.patch(f"/api/v1/agenda/appointments/{second}", json={"start": start.isoformat()}, headers=H(world["owner_a"])).status_code == 200


def test_agenda_create_rejects_payment_method_without_service_price(client, world):
    consultations_before = world["db"].query(Consultation).count()
    response = client.post(
        "/api/v1/agenda/appointments",
        headers=H(world["doc_a"]),
        json={
            "patient_id": world["pat_a"].id,
            "start": next_monday_10().isoformat(),
            "payment_method": "cash",
        },
    )

    assert response.status_code == 422, response.text
    assert "Emite una factura" in response.json()["detail"]
    assert world["db"].query(Consultation).count() == consultations_before


def test_register_payment_requires_invoice_when_consultation_has_no_price(client, world):
    consultation = Consultation(
        patient_id=world["pat_a"].id,
        doctor_id=world["doc_a"].id,
        clinic_id=world["a"].id,
        specialty="General",
        scheduled_at=datetime.utcnow() + timedelta(days=1),
        status="confirmed",
        price=None,
    )
    world["db"].add(consultation)
    world["db"].commit()
    world["db"].refresh(consultation)

    response = client.post(
        f"/api/v1/payments/consultations/{consultation.id}/register-payment",
        headers=H(world["doc_a"]),
        json={"method": "cash"},
    )

    assert response.status_code == 422, response.text
    assert "invoice_id" in response.text
    assert world["db"].query(Payment).filter(Payment.consultation_id == consultation.id).first() is None


def test_free_slots_exclude_busy(client, world):
    start = next_monday_10()
    client.post("/api/v1/agenda/appointments", headers=H(world["owner_a"]),
                json={"doctor_id": world["doc_a"].id, "patient_id": world["pat_a"].id, "start": start.isoformat(), "duration": 30})
    slots = client.get(f"/api/v1/agenda/free-slots?doctor_id={world['doc_a'].id}&day={start.date()}", headers=H(world["owner_a"])).json()["slots"]
    assert "10:00" not in slots and "10:30" in slots and "08:00" in slots


def test_video_and_whatsapp_flags_need_addons(client, world):
    start = next_monday_10()
    base = {"doctor_id": world["doc_a"].id, "patient_id": world["pat_a"].id, "start": start.isoformat()}
    h = H(world["owner_a"])
    assert client.post("/api/v1/agenda/appointments", json={**base, "type": "video"}, headers=h).status_code == 404
    assert client.post("/api/v1/agenda/appointments", json={**base, "remind_whatsapp": True}, headers=h).status_code == 402
    enable(world["db"], world["a"], "whatsapp_reminders")
    r = client.post("/api/v1/agenda/appointments", json={**base, "remind_whatsapp": True}, headers=h)
    assert r.status_code == 201 and r.json()["remind_whatsapp"] is True


def test_waiting_room_and_online_booking_are_independent_addons(client, world):
    c = make_consultation(world)
    wr = f"/api/v1/waiting-room/patient/{c.id}"
    assert client.get(wr, headers=H(world["doc_a"])).status_code == 402
    assert client.get("/api/v1/consultations/public/doctors?clinic=a").status_code == 404
    enable(world["db"], world["a"], "waiting_room")          # historical activation cannot revive the retired add-on
    assert client.get(wr, headers=H(world["doc_a"])).status_code == 402  # retired add-on cannot be re-enabled
    assert client.get("/api/v1/consultations/public/doctors?clinic=a").status_code == 404
    enable(world["db"], world["a"], "online_booking")
    assert client.get("/api/v1/consultations/public/doctors?clinic=a").status_code == 200
    assert client.get(wr, headers=H(world["doc_b"])).status_code == 402   # other clinic still locked


def test_whatsapp_is_metered_but_internal_video_is_not(client, world, db_session, monkeypatch):
    from uuid import uuid4

    from app.messaging.events import create_event
    from app.messaging.models import OutboxEvent
    from app.messaging.result_consumer import apply_domain_result
    from app.services import reminder
    from app.services.billing import addon_units_used

    db = db_session
    db.add_all([Addon(code="whatsapp_reminders", name="WA", monthly_price=Decimal("29"), pricing_model="metered", included_units=1, unit_price=Decimal("0.5")),
                Addon(code="video_consultation", name="Video", monthly_price=Decimal("35"), pricing_model="metered", included_units=10, unit_price=Decimal("0.1"))])
    db.flush()
    db.add_all([ClinicAddon(clinic_id=world["a"].id, addon_code="whatsapp_reminders", enabled=True),
                ClinicAddon(clinic_id=world["a"].id, addon_code="video_consultation", enabled=True)])
    db.commit()
    month = datetime.utcnow().strftime("%Y-%m")
    c = make_consultation(world)
    c.remind_whatsapp = True
    c.scheduled_at = datetime.utcnow() + timedelta(hours=5)
    c.created_at = datetime.utcnow() - timedelta(days=3)
    db.commit()
    assert reminder.send_reminder_24h(db) == 2
    source = next(
        event
        for event in db.query(OutboxEvent).filter_by(
            event_type="AppointmentReminderDue"
        )
        if event.envelope["payload"]["channel"] == "whatsapp"
    )
    result = create_event(
        event_type="NotificationDeliverySucceeded",
        tenant_id=str(world["a"].id),
        request_id=source.request_id,
        producer="notifications",
        payload={
            "notification_id": str(uuid4()),
            "source_event_id": source.event_id,
            "source_event_type": source.event_type,
            "appointment_id": str(c.id),
            "reminder_kind": "24h",
            "channel": "whatsapp",
            "provider": "fake-whatsapp",
            "metered": True,
        },
    ).model_dump(mode="json", exclude_none=True)
    apply_domain_result(db, result)
    db.commit()
    assert addon_units_used(world["a"].id, "whatsapp_reminders", month, db) == 1
    # Internal video calls do not consume billable minutes.
    v = Consultation(patient_id=world["pat_a"].id, doctor_id=world["doc_a"].id, clinic_id=world["a"].id, specialty="G",
                     scheduled_at=datetime.utcnow(), status="in_progress", consultation_type="video",
                     started_at=datetime.utcnow() - timedelta(minutes=24, seconds=30))
    db.add(v)
    db.commit()
    from app.services.usage_tracker import meter_video_call

    assert meter_video_call(db, v) == 0
    assert addon_units_used(world["a"].id, "video_consultation", month, db) == 0
    bill = calculate_monthly_bill(world["a"].id, month, db)
    assert bill["addons_charges"] == 29


def test_consultations_are_unlimited_everywhere(client, world, db_session):
    from app.models.plan import ClinicUsage

    world["plan"].consultations_limit = 1
    db_session.add(ClinicUsage(clinic_id=world["a"].id, month=datetime.utcnow().strftime("%Y-%m"), consultations_count=999))
    db_session.commit()
    start = next_monday_10()
    r = client.post("/api/v1/agenda/appointments", headers=H(world["owner_a"]),
                    json={"doctor_id": world["doc_a"].id, "patient_id": world["pat_a"].id, "start": start.isoformat()})
    assert r.status_code == 201


# ─── documents ─────────────────────────────────────────────────────────────

def test_clinical_document_from_template_and_pdf(client, world):
    h = H(world["doc_a"])
    tpls = client.get("/api/v1/documents/templates", headers=h).json()
    sick = next(t for t in tpls if t["doc_type"] == "sick_leave")
    r = client.post("/api/v1/documents", headers=h, json={
        "patient_id": world["pat_a"].id, "doc_type": "sick_leave", "template_id": sick["id"],
        "valid_from": "2026-11-20", "valid_to": "2026-11-27"})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert "Ana A" in doc["body"] and "20/11/2026" in doc["body"] and "27/11/2026" in doc["body"]
    assert doc["number"].startswith("DOC-")
    pdf = client.get(f"/api/v1/documents/{doc['id']}/pdf", headers=h)
    assert pdf.headers["content-type"] == "application/pdf" and pdf.content[:4] == b"%PDF"
    assert client.get(f"/api/v1/documents/{doc['id']}/pdf", headers=H(world["doc_b"])).status_code == 404
    assert client.get(f"/api/v1/documents/patient/{world['pat_a'].id}", headers=H(world["recep_a"])).status_code == 403


# ─── logo ──────────────────────────────────────────────────────────────────

def test_clinic_logo_upload_and_public_fetch(client, world):
    png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")
    h = H(world["owner_a"])
    r = client.post("/api/v1/clinic/logo", headers=h, files={"file": ("l.png", png, "image/png")})
    assert r.status_code == 200 and "/clinic/logo/" in r.json()["logo_url"]
    assert client.get(f"/api/v1/clinic/logo/{world['a'].id}").content == png
    assert client.post("/api/v1/clinic/logo", headers=h, files={"file": ("l.gif", b"GIF89a", "image/gif")}).status_code == 400
    assert client.post("/api/v1/clinic/logo", headers=H(world["recep_a"]), files={"file": ("l.png", png, "image/png")}).status_code == 403
    assert client.get("/api/v1/auth/me", headers=h).json()["clinic"]["logo_url"].startswith("/api/v1/clinic/logo/")


# ─── self-invoices ─────────────────────────────────────────────────────────

def test_self_invoice_generation_and_pdf(client, world, db_session):
    db = db_session
    c = make_consultation(world, "100")
    db.add(Payment(consultation_id=c.id, clinic_id=world["a"].id, amount=Decimal("100"), status="completed",
                   completed_at=datetime.utcnow(), method="cash"))
    world["doc_a"].irpf_pct = Decimal("15")
    db.commit()
    month = datetime.utcnow().strftime("%Y-%m")
    h = H(world["owner_a"])
    assert client.post(f"/api/v1/clinic/self-invoices/generate?month={month}", headers=h).json() == {"created": 1}
    assert client.post(f"/api/v1/clinic/self-invoices/generate?month={month}", headers=h).json() == {"created": 0}  # idempotent
    rows = client.get("/api/v1/clinic/self-invoices", headers=h).json()
    assert rows[0]["base"] == 50.0 and rows[0]["irpf_total"] == 7.5 and rows[0]["total"] == 42.5
    assert rows[0]["number"].startswith("AF-")
    assert client.get(f"/api/v1/clinic/self-invoices/{rows[0]['id']}/pdf", headers=h).content[:4] == b"%PDF"
    # the doctor can read only their own; reception cannot generate
    assert len(client.get("/api/v1/clinic/self-invoices", headers=H(world["doc_a"])).json()) == 1
    assert client.post(f"/api/v1/clinic/self-invoices/generate?month={month}", headers=H(world["recep_a"])).status_code == 403
    paid = client.post(
        f"/api/v1/clinic/self-invoices/{rows[0]['id']}/pay",
        headers=h,
        json={"method": "transfer", "reference": "test-transfer"},
    )
    assert paid.status_code == 200 and paid.json()["status"] == "paid"


# ─── platform invoicing, Plytix style ──────────────────────────────────────

@pytest.fixture()
def fake_gw():
    gw = gateway.FakeGateway()
    gateway.set_gateway(gw)
    yield gw
    gateway.set_gateway(None)


def test_invoice_registration_numbers_vat_and_snapshots(world, db_session, fake_gw):
    db = db_session
    month = datetime.utcnow().strftime("%Y-%m")
    out = run_billing(db, month)
    assert out["generated"] == 2
    invs = db.query(Invoice).order_by(Invoice.id).all()
    assert [i.number for i in invs] == [1, 2]
    i = invs[0]
    assert i.name.startswith("TM-") and i.name.endswith("000001")
    net = float(calculate_monthly_bill(world["a"].id, month, db)["total_amount"])
    assert float(i.net_total) == net and float(i.vat_total) == round(net * 0.21, 2)
    assert float(i.total_amount) == round(net * 1.21, 2) and i.status == "sent"
    assert '"company_name"' in i.seller_info and "A" in i.buyer_info
    assert run_billing(db, month)["generated"] == 0   # idempotent: never duplicates


def test_card_charge_success_marks_paid_and_failure_retries(world, db_session, fake_gw):
    db = db_session
    month = datetime.utcnow().strftime("%Y-%m")
    for clinic, pm in ((world["a"], "pm_ok_4242"), (world["b"], "pm_bad_0002")):
        db.add(ClinicBilling(clinic_id=clinic.id, stripe_customer_id=f"cus_{clinic.id}", payment_method_id=pm, card_last4=pm[-4:]))
    db.commit()
    out = run_billing(db, month)
    assert out == {"generated": 2, "paid": 1, "failed": 1, "overdue": 0}
    a = db.query(Invoice).filter(Invoice.clinic_id == world["a"].id).first()
    b = db.query(Invoice).filter(Invoice.clinic_id == world["b"].id).first()
    assert a.status == "paid" and a.gateway_id.startswith("pi_fake") and a.paid_at
    assert b.status == "sent" and b.payment_attempts == 1 and "declined" in b.gateway_status
    # the same day no new attempt (retry window = 1 day); next day it retries
    assert run_billing(db, month)["failed"] == 0
    assert run_billing(db, month, now=datetime.utcnow() + timedelta(days=1, minutes=1))["failed"] == 1
    # The third failure remains retryable; the fourth failure locks the clinic.
    third_attempt_at = datetime.utcnow() + timedelta(days=2, minutes=2)
    out = run_billing(db, month, now=third_attempt_at)
    db.refresh(b)
    db.refresh(world["b"])
    assert out.get("lost", 0) == 0 and b.status == "sent" and b.payment_attempts == 3
    assert world["b"].status == "active"
    assert world["b"].read_only_until is None

    fourth_attempt_at = datetime.utcnow() + timedelta(days=3, minutes=3)
    out = run_billing(db, month, now=fourth_attempt_at)
    db.refresh(b)
    db.refresh(world["b"])
    assert out["lost"] == 1 and b.status == "lost" and b.payment_attempts == 4
    assert world["b"].status == "suspended"
    assert world["b"].read_only_until is None
    assert "Bloqueo automático tras 4 intentos" in world["b"].suspension_reason


def test_credit_note_refunds_and_registers(world, db_session, fake_gw):
    db = db_session
    month = datetime.utcnow().strftime("%Y-%m")
    db.add(ClinicBilling(clinic_id=world["a"].id, stripe_customer_id="cus", payment_method_id="pm_4242", card_last4="4242"))
    db.commit()
    run_billing(db, month)
    inv = db.query(Invoice).filter(Invoice.clinic_id == world["a"].id).first()
    assert inv.status == "paid"
    note = credit_note(db, inv, amount=50, reason="Cortesía")
    assert note.kind == "credit_note" and float(note.total_amount) == -50 and note.number == 3 and note.refund_of_id == inv.id
    assert float(inv.refunded) == 50
    with pytest.raises(ValueError):
        credit_note(db, inv, amount=1000)


def test_clinic_card_flow_and_manual_payment_endpoints(client, world, db_session, fake_gw):
    h = H(world["owner_a"])
    db = db_session
    url = client.post("/api/v1/clinic/billing/card/setup?return_url=http://x/admin/subscription", headers=h).json()["url"]
    assert "card_session=" in url
    card = client.post("/api/v1/clinic/billing/card/confirm?session_id=cs_fake", headers=h).json()["card"]
    assert card["last4"] == "4242"
    assert client.post("/api/v1/clinic/billing/card/setup?return_url=http://x", headers=H(world["recep_a"])).status_code == 403
    month = datetime.utcnow().strftime("%Y-%m")
    sa = db.query(User_for_super(db)).first() if False else None  # noqa: F841
    inv = run_billing(db, month) and db.query(Invoice).filter(Invoice.clinic_id == world["a"].id).first()
    # run_billing already charged the new card: invoice is paid and visible/downloadable by its clinic only
    mine = client.get("/api/v1/clinic/billing/invoices", headers=h).json()
    assert len(mine) == 1 and mine[0]["status"] == "paid" and mine[0]["name"].startswith("TM-")
    pdf = client.get(f"/api/v1/clinic/billing/invoices/{inv.id}/pdf", headers=h)
    assert pdf.content[:4] == b"%PDF"
    assert client.get(f"/api/v1/clinic/billing/invoices/{inv.id}/pdf", headers=H(world["owner_b"])).status_code == 404
    # reception cannot see platform billing
    assert client.get("/api/v1/clinic/billing/invoices", headers=H(world["recep_a"])).status_code == 403


def User_for_super(db):  # helper kept trivial: superadmin endpoints are tested below with the shared fixture
    from app.models.user import User
    return User


def test_superadmin_invoice_endpoints(client, world, superadmin_auth_headers, db_session, fake_gw):
    db = db_session
    month = datetime.utcnow().strftime("%Y-%m")
    db.add(ClinicBilling(clinic_id=world["a"].id, stripe_customer_id="cus", payment_method_id="pm_4242", card_last4="4242"))
    db.commit()
    s = superadmin_auth_headers
    r = client.post(f"/api/v1/platform/billing/run?month={month}", headers=s).json()
    assert r["generated"] == 2 and r["paid"] == 1
    inv = db.query(Invoice).filter(Invoice.clinic_id == world["b"].id).first()
    assert client.get(f"/api/v1/platform/invoices/{inv.id}/pdf", headers=s).content[:4] == b"%PDF"
    assert client.post(f"/api/v1/platform/invoices/{inv.id}/charge", headers=s).json()["success"] is False  # no card
    iss = client.put("/api/v1/platform/issuer", headers=s, json={"company_name": "Telemed SL", "vat_name": "B12345678", "vat_rate": 10}).json()
    assert iss["vat_rate"] == 10.0
    assert client.get("/api/v1/platform/issuer", headers=H(world["owner_a"])).status_code == 403
    paid = db.query(Invoice).filter(Invoice.clinic_id == world["a"].id).first()
    n = client.post(f"/api/v1/platform/invoices/{paid.id}/credit-note", headers=s, json={"amount": 10}).json()
    assert n["total"] == -10.0
    atts = client.get(f"/api/v1/platform/invoices/{paid.id}/attempts", headers=s).json()
    assert atts[0]["success"] is True
