"""Multi-tenant isolation, role permissions, add-ons, SaaS billing and clinic invoicing."""
import json
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.core.security import create_access_token
from app.models.addon import Addon, ClinicAddon
from app.models.clinic import Clinic
from app.models.consultation import Consultation, Payment
from app.models.insurance import Insurance
from app.models.clinic_ops import InsuranceProvider
from app.models.plan import Plan
from app.models.user import Patient, User
from app.services import reminder
from app.services.billing import calculate_monthly_bill


def mk_user(db, email, role, clinic, **kw):
    u = User(
        email=email, full_name=email.split("@")[0], hashed_password="x", role=role,
        clinic_id=clinic.id if clinic else None, is_active=True, is_first_login=False, **kw,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def H(u):
    return {"Authorization": f"Bearer {create_access_token({'sub': str(u.id)})}"}


@pytest.fixture()
def world(db_session):
    db = db_session
    plan = Plan(name="T", monthly_price=Decimal("100"), included_users=2, excess_user_price=Decimal("5"),
                consultations_limit=100, doctors_limit=10)
    db.add(plan)
    db.flush()
    a = Clinic(name="A", slug="a", plan_id=plan.id, status="active", invoice_prefix="A")
    b = Clinic(name="B", slug="b", plan_id=plan.id, status="active")
    db.add_all([a, b])
    db.commit()
    w = {"db": db, "plan": plan, "a": a, "b": b}
    w["owner_a"] = mk_user(db, "owner@a.es", "owner", a)
    w["recep_a"] = mk_user(db, "recep@a.es", "reception", a)
    w["doc_a"] = mk_user(db, "doc@a.es", "specialist", a, is_medical_professional=True, commission_pct=Decimal("50"))
    w["doc_b"] = mk_user(db, "doc@b.es", "specialist", b, is_medical_professional=True)
    w["owner_b"] = mk_user(db, "owner@b.es", "owner", b)
    w["pat_a"] = Patient(full_name="Ana A", email="ana@a.es", phone="600000001", clinic_id=a.id)
    w["pat_b"] = Patient(full_name="Beto B", email="beto@b.es", phone="600000002", clinic_id=b.id)
    db.add_all([w["pat_a"], w["pat_b"]])
    db.commit()
    return w


def enable(db, clinic, code, **kw):
    """Switch an add-on on for a clinic (creating the catalog row if needed)."""
    if not db.query(Addon).filter(Addon.code == code).first():
        db.add(Addon(code=code, name=code, monthly_price=Decimal("10")))
        db.flush()
    db.add(ClinicAddon(clinic_id=clinic.id, addon_code=code, enabled=True, **kw))
    db.commit()


def make_consultation(w, price="60"):
    db = w["db"]
    c = Consultation(patient_id=w["pat_a"].id, doctor_id=w["doc_a"].id, clinic_id=w["a"].id,
                     specialty="General", scheduled_at=datetime.utcnow() + timedelta(days=1),
                     status="confirmed", price=Decimal(price))
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


# ─── tenancy ────────────────────────────────────────────────────────────────

def test_clinics_cannot_see_each_others_patients(client, world):
    r = client.get("/api/v1/admin/patients", headers=H(world["owner_a"]))
    assert r.status_code == 200
    assert [p["email"] for p in r.json()] == ["ana@a.es"]
    # direct id access to another clinic's patient looks like "not found"
    assert client.get(f"/api/v1/admin/patients/{world['pat_b'].id}", headers=H(world["owner_a"])).status_code == 404
    assert client.get(f"/api/v1/doctor/patients/{world['pat_a'].id}/summary", headers=H(world["doc_b"])).status_code == 404
    assert client.get(f"/api/v1/doctor/patients/{world['pat_a'].id}/summary", headers=H(world["doc_a"])).status_code == 200


def test_root_routes_work_with_nginx_trailing_slash(client, world):
    # nginx rewrites /api/v1/prescriptions -> /api/v1/prescriptions/ ; both must resolve
    assert client.get("/api/v1/prescriptions/", headers=H(world["doc_a"])).status_code == 200
    assert client.get("/api/v1/prescriptions", headers=H(world["doc_a"])).status_code == 200
    body = {"patient_id": world["pat_a"].id, "diagnosis": "x",
            "items": [{"medication_name": "Paracetamol", "dosage": "1g", "frequency": "8h"}]}
    assert client.post("/api/v1/prescriptions/", json=body, headers=H(world["doc_a"])).status_code == 200
    rx = client.get("/api/v1/prescriptions/", headers=H(world["doc_a"])).json()
    assert len(rx) == 1 and rx[0]["items"][0]["medication_name"] == "Paracetamol"
    assert client.get(f"/api/v1/prescriptions/{rx[0]['id']}/pdf", headers=H(world["doc_a"])).headers["content-type"] == "application/pdf"
    # another clinic's doctor cannot read it
    assert client.get(f"/api/v1/prescriptions/{rx[0]['id']}/pdf", headers=H(world["doc_b"])).status_code == 404


def test_doctor_only_sees_own_appointments_in_clinic_list(client, world):
    make_consultation(world)
    assert len(client.get("/api/v1/admin/consultations", headers=H(world["doc_a"])).json()) == 1
    other = mk_user(world["db"], "doc2@a.es", "specialist", world["a"], is_medical_professional=True)
    assert client.get("/api/v1/admin/consultations", headers=H(other)).json() == []
    assert len(client.get("/api/v1/admin/consultations", headers=H(world["recep_a"])).json()) == 1


def test_patient_search_works_on_encrypted_fields(client, world):
    r = client.get("/api/v1/admin/patients?q=ana", headers=H(world["owner_a"]))
    assert [p["full_name"] for p in r.json()] == ["Ana A"]
    assert client.get("/api/v1/admin/patients?q=zzz", headers=H(world["owner_a"])).json() == []


def test_public_booking_dedupes_patient_and_sets_clinic(client, world):
    enable(world["db"], world["a"], "online_booking")
    enable(world["db"], world["b"], "online_booking")
    body = {
        "patient": {"full_name": "Nuevo", "email": "nuevo@x.es", "phone": "611111111"},
        "doctor_id": world["doc_a"].id, "specialty": "General",
        "scheduled_at": (datetime.utcnow() + timedelta(days=2)).isoformat(), "duration_minutes": 30,
    }
    assert client.post("/api/v1/consultations/public/book", json=body).status_code == 200
    body["scheduled_at"] = (datetime.utcnow() + timedelta(days=3)).isoformat()
    assert client.post("/api/v1/consultations/public/book", json=body).status_code == 200
    rows = world["db"].query(Patient).filter(Patient.email_hash.isnot(None)).all()
    mine = [p for p in rows if p.email == "nuevo@x.es"]
    assert len(mine) == 1 and mine[0].clinic_id == world["a"].id
    docs = client.get("/api/v1/consultations/public/doctors?clinic=b").json()
    assert [d["id"] for d in docs] == [world["doc_b"].id]


# ─── permissions ────────────────────────────────────────────────────────────

def test_role_permissions(client, world):
    g = lambda path, u: client.get("/api/v1" + path, headers=H(u)).status_code  # noqa: E731
    assert g("/clinic/invoices", world["recep_a"]) == 200
    assert g("/clinic/settlements", world["recep_a"]) == 403
    assert g("/clinic/settlements", world["owner_a"]) == 200
    assert g("/clinic/invoices", world["doc_a"]) == 403
    assert g("/doctor/patients", world["doc_a"]) == 200
    assert g("/doctor/patients", world["recep_a"]) == 403
    assert g("/admin/patients", world["doc_a"]) == 200  # doctors can see the clinic roster
    assert g("/clinic/staff", world["recep_a"]) == 403
    assert g("/billing/clinics", world["owner_a"]) == 403  # platform billing is superadmin only


def test_me_returns_menu_inputs(client, world, db_session):
    db_session.add(Addon(code="whatsapp_reminders", name="WA", monthly_price=Decimal("29")))
    db_session.add(ClinicAddon(clinic_id=world["a"].id, addon_code="whatsapp_reminders", enabled=True))
    db_session.commit()
    me = client.get("/api/v1/auth/me", headers=H(world["owner_a"])).json()
    assert me["home"] == "/admin" and "settlements.view" in me["permissions"]
    assert me["addons"] == ["whatsapp_reminders"] and me["clinic"]["name"] == "A"
    doc = client.get("/api/v1/auth/me", headers=H(world["doc_a"])).json()
    assert doc["home"] == "/doctor" and "billing.view" not in doc["permissions"] and doc["addons"] == ["whatsapp_reminders"]


# ─── add-ons ────────────────────────────────────────────────────────────────

def test_addon_only_for_clinics_we_enable(client, world, superadmin_auth_headers, db_session):
    db_session.add(Addon(code="whatsapp_reminders", name="WA", monthly_price=Decimal("29")))
    db_session.commit()
    url = "/api/v1/addons/whatsapp"
    assert client.get(url, headers=H(world["owner_a"])).status_code == 402
    # only the superadmin can switch it on, per clinic
    assert client.put(f"/api/v1/platform/clinics/{world['a'].id}/addons/whatsapp_reminders",
                      json={"enabled": True}, headers=H(world["owner_a"])).status_code == 403
    r = client.put(f"/api/v1/platform/clinics/{world['a'].id}/addons/whatsapp_reminders",
                   json={"enabled": True}, headers=superadmin_auth_headers)
    assert r.status_code == 200
    assert client.get(url, headers=H(world["owner_a"])).status_code == 200
    assert client.get(url, headers=H(world["owner_b"])).status_code == 402  # other clinic still locked


def test_new_addon_can_be_created_and_priced(client, world, superadmin_auth_headers):
    r = client.post("/api/v1/platform/addons", headers=superadmin_auth_headers, json={
        "code": "lab_integration", "name": "Laboratorio", "monthly_price": 19, "pricing_model": "flat"})
    assert r.status_code == 201
    assert client.post("/api/v1/platform/addons", headers=superadmin_auth_headers,
                       json={"code": "lab_integration", "name": "dup"}).status_code == 400


# ─── SaaS billing (what the clinic owes the platform) ───────────────────────

def test_bill_includes_seats_and_addons(world, db_session):
    db = db_session
    # clinic A has 3 active users (owner, recep, doc) vs 2 included -> 1 extra seat (5)
    db.add_all([
        Addon(code="wa", name="WhatsApp", monthly_price=Decimal("29"), pricing_model="flat"),
        Addon(code="per", name="PerSeat", monthly_price=Decimal("2"), pricing_model="per_user"),
    ])
    db.flush()
    db.add_all([
        ClinicAddon(clinic_id=world["a"].id, addon_code="wa", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="per", enabled=True, custom_price=Decimal("1")),
    ])
    db.commit()
    month = datetime.utcnow().strftime("%Y-%m")
    bill = calculate_monthly_bill(world["a"].id, month, db)
    assert bill["seats"] == 3 and bill["excess_users"] == 1
    assert bill["addons_charges"] == 29 + 3 * 1       # flat + per-seat at negotiated price
    assert bill["total_amount"] == 100 + 5 + 32
    assert {l["concept"] for l in bill["lines"]} >= {"Plan T", "Asientos/usuarios extra", "Add-on: WhatsApp"}
    # clinic B (3 users? owner+doc = 2 seats) has no add-ons and no excess
    other = calculate_monthly_bill(world["b"].id, month, db)
    assert other["total_amount"] == 100 and other["addons_charges"] == 0


def test_platform_overview_totals(client, world, superadmin_auth_headers, db_session):
    db_session.add(Addon(code="wa", name="WhatsApp", monthly_price=Decimal("29")))
    db_session.flush()
    db_session.add(ClinicAddon(clinic_id=world["a"].id, addon_code="wa", enabled=True))
    db_session.commit()
    ov = client.get("/api/v1/platform/overview", headers=superadmin_auth_headers).json()
    by = {r["name"]: r for r in ov["rows"]}
    assert by["A"]["total"] == 134.0 and by["B"]["total"] == 100.0
    assert ov["mrr"] == 234.0 and ov["addons_mrr"] == 29.0
    assert ov["addon_revenue"] == [{"addon": "WhatsApp", "amount": 29.0}]


def test_superadmin_creates_clinic_with_owner(client, world, superadmin_auth_headers):
    r = client.post("/api/v1/platform/clinics", headers=superadmin_auth_headers, json={
        "name": "Clínica Nueva", "plan_id": world["plan"].id, "owner_email": "own@nueva.es",
        "owner_name": "Dueña", "trial_days": 14})
    assert r.status_code == 201 and r.json()["temporary_password"]
    owner = world["db"].query(User).filter(User.email == "own@nueva.es").first()
    assert owner.role == "owner" and owner.clinic_id == r.json()["clinic_id"]


# ─── clinic invoicing, insurers, settlements ────────────────────────────────

def test_invoice_split_between_insurer_and_patient_and_settlement(client, world, db_session):
    db = db_session
    prov = InsuranceProvider(clinic_id=world["a"].id, name="Adeslas")
    db.add(prov)
    db.flush()
    db.add(Insurance(patient_id=world["pat_a"].id, clinic_id=world["a"].id, provider_id=prov.id,
                     provider_name="Adeslas", coverage_percentage=Decimal("80"), is_active=True))
    db.commit()
    c = make_consultation(world, "60")

    r = client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=H(world["recep_a"]))
    assert r.status_code == 201, r.text
    invs = {i["payer_type"]: i for i in r.json()}
    assert invs["insurer"]["total"] == 48.0 and invs["patient"]["total"] == 12.0
    assert invs["patient"]["number"].startswith("A-") and invs["patient"]["number"].endswith("0002")
    # cannot double-invoice
    assert client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=H(world["recep_a"])).status_code == 409

    # collect the patient's copay in cash -> feeds the doctor's earnings
    pay = client.post(f"/api/v1/clinic/invoices/{invs['patient']['id']}/pay", json={"method": "cash"},
                      headers=H(world["recep_a"]))
    assert pay.json()["status"] == "paid"
    p = db.query(Payment).filter(Payment.consultation_id == c.id).first()
    assert p.status == "completed" and float(p.amount) == 12.0 and p.method == "cash"

    month = datetime.utcnow().strftime("%Y-%m")
    st = client.get(f"/api/v1/clinic/settlements?month={month}", headers=H(world["owner_a"])).json()
    row = next(r for r in st["rows"] if r["doctor_id"] == world["doc_a"].id)
    assert row["collected"] == 12.0 and row["doctor_share"] == 6.0 and row["clinic_share"] == 6.0

    # insurer statement shows what is still pending collection
    s = client.get(f"/api/v1/clinic/insurers/{prov.id}/statement", headers=H(world["owner_a"])).json()
    assert s["invoiced"] == 48.0 and s["pending"] == 48.0

    summary = client.get("/api/v1/clinic/billing/summary", headers=H(world["owner_a"])).json()
    assert summary["pending_insurers"] == 48.0 and summary["collected"] == 12.0


def test_invoice_requires_price_and_is_tenant_scoped(client, world):
    c = make_consultation(world, "0")
    assert client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=H(world["owner_a"])).status_code == 400
    assert client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=H(world["owner_b"])).status_code == 404


def test_cannot_invoice_other_clinics_patient(client, world):
    r = client.post("/api/v1/clinic/invoices", headers=H(world["owner_a"]), json={
        "patient_id": world["pat_b"].id, "lines": [{"description": "x", "unit_price": 10}]})
    assert r.status_code == 404


# ─── reminders ──────────────────────────────────────────────────────────────

def test_whatsapp_reminders_only_for_addon_clinics(world, db_session, monkeypatch):
    db = db_session
    db.add(Addon(code="whatsapp_reminders", name="WA", monthly_price=Decimal("29")))
    db.flush()
    db.add(ClinicAddon(clinic_id=world["a"].id, addon_code="whatsapp_reminders", enabled=True,
                       config=json.dumps({"url": "http://wa.local"})))
    for clinic, doc, pat in ((world["a"], world["doc_a"], world["pat_a"]), (world["b"], world["doc_b"], world["pat_b"])):
        db.add(Consultation(patient_id=pat.id, doctor_id=doc.id, clinic_id=clinic.id, specialty="General",
                            scheduled_at=datetime.utcnow() + timedelta(hours=10), status="confirmed",
                            remind_whatsapp=True, created_at=datetime.utcnow() - timedelta(days=3)))
    # an unmarked appointment of the add-on clinic must NOT be messaged
    db.add(Consultation(patient_id=world["pat_a"].id, doctor_id=world["doc_a"].id, clinic_id=world["a"].id, specialty="General",
                        scheduled_at=datetime.utcnow() + timedelta(hours=11), status="confirmed",
                        remind_whatsapp=False, created_at=datetime.utcnow() - timedelta(days=3)))
    db.commit()
    sent = []
    monkeypatch.setattr(reminder, "send_whatsapp", lambda url, phone, text: sent.append((url, phone, text)) or True)
    assert reminder.send_reminder_24h(db) == 3
    assert [s[1] for s in sent] == ["600000001"]            # only clinic A has the add-on
    assert "Ana A" in sent[0][2]
    assert reminder.send_reminder_24h(db) == 0              # never double-sent
