"""Lost invoices + dunning, invoice hash chain, agenda blocks, iCal, FHIR, labs, imaging, prescription safety."""
import json
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.models.addon import Addon, ClinicAddon
from app.models.clinic_ops import PatientInvoice
from app.models.plan import Invoice
from app.models.saas import ClinicBilling
from app.services import gateway
from app.services.saas_billing import charge_invoice, reactivate_if_clear, run_billing
from tests.test_clinic_ops import H, enable, make_consultation, mk_user, world  # noqa: F401
from tests.test_phase5 import next_monday_10


@pytest.fixture()
def fake_gw():
    gateway.set_gateway(gateway.FakeGateway())
    yield
    gateway.set_gateway(None)


def test_lost_invoice_starts_read_only_grace_sends_dunning_and_payment_restores_access(world, db_session, fake_gw, monkeypatch):
    from app.services import saas_billing

    db = db_session
    month = datetime.utcnow().strftime("%Y-%m")
    dunning_stages = []
    monkeypatch.setattr(saas_billing, "_dunning", lambda _db, _invoice, stage: dunning_stages.append(stage))
    db.add(ClinicBilling(clinic_id=world["a"].id, stripe_customer_id="cus_ok", payment_method_id="pm_4242", card_last4="4242"))
    db.add(ClinicBilling(clinic_id=world["b"].id, stripe_customer_id="c", payment_method_id="pm_0002", card_last4="0002", email="b@clinic.es"))
    db.commit()
    run_billing(db, month)                                                       # attempt 1 -> retry notice
    run_billing(db, month, now=datetime.utcnow() + timedelta(days=1, minutes=1))  # attempt 2
    out = run_billing(db, month, now=datetime.utcnow() + timedelta(days=2, minutes=2))  # attempt 3 -> lost
    assert out["lost"] == 1 and dunning_stages == ["retry", "retry", "read_only"]
    inv = db.query(Invoice).filter(Invoice.clinic_id == world["b"].id).first()
    assert inv.status == "lost"
    db.refresh(world["b"])
    assert world["b"].status == "active" and world["b"].read_only_until is not None
    # a lost invoice is not retried forever
    assert run_billing(db, month, now=datetime.utcnow() + timedelta(days=5))["failed"] == 0
    # paying (new card) clears the debt and lifts the lock
    bill = db.query(ClinicBilling).filter(ClinicBilling.clinic_id == world["b"].id).first()
    bill.payment_method_id, bill.card_last4 = "pm_4242", "4242"
    db.commit()
    assert charge_invoice(db, inv, manual=True).success
    assert reactivate_if_clear(db, world["b"].id) is True
    db.refresh(world["b"])
    assert world["b"].status == "active"


def test_owner_sees_billing_state_and_onboarding_checklist(client, world, db_session, fake_gw):
    h = H(world["owner_a"])
    me = client.get("/api/v1/auth/me", headers=h).json()
    assert me["billing"]["has_card"] is False and me["billing"]["gateway_live"] is False
    assert client.get("/api/v1/auth/me", headers=H(world["recep_a"])).json()["billing"] is None   # only whoever can pay sees it
    steps = {s["key"]: s["done"] for s in client.get("/api/v1/clinic/onboarding", headers=h).json()["steps"]}
    assert steps["card"] is False and steps["team"] is True and steps["services"] is False
    client.post("/api/v1/clinic/billing/card/confirm?session_id=cs_fake", headers=h)
    me = client.get("/api/v1/auth/me", headers=h).json()
    assert me["billing"]["has_card"] is True and me["billing"]["card_last4"] == "4242"
    assert {s["key"]: s["done"] for s in client.get("/api/v1/clinic/onboarding", headers=h).json()["steps"]}["card"] is True
    assert client.get("/api/v1/clinic/onboarding", headers=H(world["recep_a"])).status_code == 403


def test_auth_me_exposes_read_only_mode_to_owner_and_staff(client, world, db_session):
    world["a"].read_only_until = datetime.utcnow() + timedelta(hours=12)
    db_session.commit()

    owner = client.get("/api/v1/auth/me", headers=H(world["owner_a"])).json()
    staff = client.get("/api/v1/auth/me", headers=H(world["recep_a"])).json()

    assert owner["clinic"]["access_mode"] == "read_only"
    assert owner["billing"]["access_mode"] == "read_only"
    assert owner["clinic"]["read_only_until"]
    assert staff["clinic"]["access_mode"] == "read_only"
    assert staff["billing"] is None


def test_locked_clinic_can_still_pay_to_unlock_itself(client, world, db_session, fake_gw, monkeypatch):
    # TenantMiddleware opens its own session from app.db.session; other test modules swap that global, so pin it here
    from tests.conftest import TestingSessionLocal
    monkeypatch.setattr("app.db.session.SessionLocal", TestingSessionLocal)
    db = db_session
    world["a"].status, world["a"].suspension_reason = "suspended", "Factura TM-1 impagada"
    db.commit()
    h = H(world["owner_a"])
    assert client.get("/api/v1/admin/patients", headers=h).status_code == 403                 # work is blocked...
    assert client.get("/api/v1/auth/me", headers=h).json()["billing"]["status"] == "suspended"  # ...but the owner sees why
    assert client.post("/api/v1/clinic/billing/card/setup?return_url=http://x/admin/subscription", headers=h).status_code == 200  # still allowed
    assert client.post("/api/v1/clinic/billing/card/confirm?session_id=cs_fake", headers=h).status_code == 200
    month = datetime.utcnow().strftime("%Y-%m")
    db.add(Invoice(clinic_id=world["a"].id, month=month, plan_base_price=100, excess_charges=0, addons_charges=0,
                   total_amount=Decimal("100"), status="draft", due_date=datetime.utcnow()))
    db.commit()
    inv = db.query(Invoice).filter(Invoice.clinic_id == world["a"].id).first()
    from app.services.saas_billing import register_invoice
    register_invoice(db, inv)
    assert client.get("/api/v1/clinic/billing/invoices", headers=h).status_code == 200
    assert client.post(f"/api/v1/clinic/billing/invoices/{inv.id}/pay", headers=h).json()["success"] is True
    assert client.get("/api/v1/admin/patients", headers=h).status_code == 200                 # paying unlocked it


def test_trial_converts_with_card_and_locks_without(world, db_session, fake_gw):
    db = db_session
    now = datetime.utcnow()
    for c in (world["a"], world["b"]):
        c.status, c.trial_ends_at = "trial", now - timedelta(days=1)
    db.add(ClinicBilling(clinic_id=world["a"].id, stripe_customer_id="c", payment_method_id="pm_4242", card_last4="4242"))
    db.commit()
    run_billing(db, now.strftime("%Y-%m"), now=now)
    db.refresh(world["a"]); db.refresh(world["b"])
    assert world["a"].status == "active" and world["b"].status == "trial"      # no card yet: grace period
    run_billing(db, now.strftime("%Y-%m"), now=now + timedelta(days=8))
    db.refresh(world["b"])
    assert world["b"].status == "suspended" and "Prueba gratuita" in world["b"].suspension_reason


def test_invoice_hash_chain_detects_tampering(client, world, db_session):
    db = db_session
    h = H(world["owner_a"])
    for _ in range(3):
        r = client.post("/api/v1/clinic/invoices", headers=h, json={"patient_id": world["pat_a"].id, "lines": [{"description": "x", "unit_price": 10}]})
        assert r.status_code == 201
    assert client.get("/api/v1/clinic/invoices/verify-chain", headers=h).json() == {"checked": 3, "valid": True, "broken": []}
    inv = db.query(PatientInvoice).order_by(PatientInvoice.id).all()[1]
    inv.total = Decimal("1.00")                       # someone edits an invoice behind the app's back
    db.commit()
    res = client.get("/api/v1/clinic/invoices/verify-chain", headers=h).json()
    assert res["valid"] is False and inv.number in res["broken"]


def test_agenda_blocks_prevent_booking_and_hide_slots(client, world):
    start = next_monday_10()
    h = H(world["recep_a"])
    r = client.post("/api/v1/agenda/blocks", headers=h, json={"doctor_id": world["doc_a"].id, "start": start.isoformat(),
                    "end": (start + timedelta(hours=1)).isoformat(), "reason": "Comida"})
    assert r.status_code == 201
    body = {"doctor_id": world["doc_a"].id, "patient_id": world["pat_a"].id, "start": (start + timedelta(minutes=15)).isoformat()}
    res = client.post("/api/v1/agenda/appointments", json=body, headers=h)
    assert res.status_code == 409 and "Comida" in res.json()["detail"]
    slots = client.get(f"/api/v1/agenda/free-slots?doctor_id={world['doc_a'].id}&day={start.date()}", headers=h).json()["slots"]
    assert "10:00" not in slots and "10:30" not in slots and "11:00" in slots
    wk = client.get(f"/api/v1/agenda?from={start.date()}&to={start.date()}", headers=h).json()
    assert wk["blocks"][0]["reason"] == "Comida"
    # a doctor can block their own time but not someone else's
    d = H(world["doc_a"])
    assert client.post("/api/v1/agenda/blocks", headers=d, json={"doctor_id": world["doc_b"].id, "start": start.isoformat(), "end": (start + timedelta(hours=1)).isoformat()}).status_code == 201
    assert client.delete(f"/api/v1/agenda/blocks/{r.json()['id']}", headers=H(world["owner_b"])).status_code == 404


def test_ical_feed_is_private_and_addon_gated(client, world, db_session):
    h = H(world["doc_a"])
    assert client.get("/api/v1/calendar-sync/ical-link", headers=h).status_code == 402
    enable(db_session, world["a"], "calendar_sync")
    c = make_consultation(world)
    path = client.get("/api/v1/calendar-sync/ical-link", headers=h).json()["path"]
    ics = client.get(path)
    assert ics.status_code == 200 and ics.headers["content-type"].startswith("text/calendar")
    assert "BEGIN:VEVENT" in ics.text and f"consulta-{c.id}@telemed" in ics.text and "Ana A" in ics.text
    assert client.get("/api/v1/calendar-sync/ical/not-a-real-token-at-all-xxxx.ics").status_code == 404
    new = client.post("/api/v1/calendar-sync/ical-link/reset", headers=h).json()["path"]
    assert new != path and client.get(path).status_code == 404 and client.get(new).status_code == 200


def test_fhir_bundle_needs_addon(client, world, db_session):
    h = H(world["doc_a"])
    pid = world["pat_a"].id
    assert client.get(f"/api/v1/fhir-export/export/{pid}/fhir", headers=h).status_code == 402
    enable(db_session, world["a"], "fhir_export")
    make_consultation(world)
    client.post("/api/v1/prescriptions/", headers=h, json={"patient_id": pid, "diagnosis": "x", "items": [{"medication_name": "Paracetamol", "dosage": "1g", "frequency": "8h"}]})
    b = client.get(f"/api/v1/fhir-export/export/{pid}/fhir", headers=h).json()
    kinds = [e["resource"]["resourceType"] for e in b["entry"]]
    assert b["resourceType"] == "Bundle" and kinds[0] == "Patient" and "Encounter" in kinds and "MedicationRequest" in kinds
    enable(db_session, world["b"], "fhir_export")
    assert client.get(f"/api/v1/fhir-export/export/{pid}/fhir", headers=H(world["doc_b"])).status_code == 404


def test_lab_results_manual_and_laboratory_push(client, world, db_session):
    h = H(world["doc_a"])
    pid = world["pat_a"].id
    assert client.get(f"/api/v1/labs/patient/{pid}", headers=h).status_code == 402
    enable(db_session, world["a"], "lab_integration")
    t0 = datetime.utcnow() - timedelta(days=60)
    for v, when in ((95, t0), (130, datetime.utcnow())):
        r = client.post(f"/api/v1/labs/patient/{pid}", headers=h, json={"parameter": "Glucosa", "value": v, "unit": "mg/dL", "ref_min": 70, "ref_max": 110, "taken_at": when.isoformat()})
        assert r.status_code == 201
    series = client.get(f"/api/v1/labs/patient/{pid}", headers=h).json()["parameters"][0]
    assert series["parameter"] == "Glucosa" and [p["flag"] for p in series["points"]] == ["ok", "high"] and series["latest"]["value"] == 130
    # the lab pushes with the clinic's key, idempotently, and cannot reach another clinic's patients
    key = client.get("/api/v1/labs/api-key", headers=H(world["owner_a"])).json()["api_key"]
    payload = {"patient_email": "ana@a.es", "results": [{"parameter": "Colesterol", "value": 210, "unit": "mg/dL", "ref_max": 200, "external_id": "L1"}]}
    assert client.post("/api/v1/labs/import", json=payload, headers={"X-Lab-Key": key}).json() == {"created": 1, "skipped": 0}
    assert client.post("/api/v1/labs/import", json=payload, headers={"X-Lab-Key": key}).json() == {"created": 0, "skipped": 1}
    assert client.post("/api/v1/labs/import", json=payload, headers={"X-Lab-Key": "lab_wrong"}).status_code == 401
    other = {**payload, "patient_email": "beto@b.es"}
    assert client.post("/api/v1/labs/import", json=other, headers={"X-Lab-Key": key}).status_code == 404
    assert client.get("/api/v1/labs/api-key", headers=h).status_code == 403


def test_medical_imaging_upload_view_and_isolation(client, world, db_session):
    h = H(world["doc_a"])
    pid = world["pat_a"].id
    png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")
    assert client.get(f"/api/v1/imaging/patient/{pid}", headers=h).status_code == 402
    enable(db_session, world["a"], "medical_imaging")
    r = client.post(f"/api/v1/imaging/patient/{pid}", headers=h, data={"title": "Rx tórax", "modality": "Rx"}, files={"file": ("x.png", png, "image/png")})
    assert r.status_code == 201, r.text
    iid = r.json()["id"]
    assert client.get(f"/api/v1/imaging/{iid}/file", headers=h).content == png
    assert client.post(f"/api/v1/imaging/patient/{pid}", headers=h, data={"title": "x"}, files={"file": ("x.gif", b"GIF89a", "image/gif")}).status_code == 400
    assert client.get(f"/api/v1/imaging/{iid}/file", headers=H(world["doc_b"])).status_code == 402   # other clinic: no add-on
    enable(db_session, world["b"], "medical_imaging")
    assert client.get(f"/api/v1/imaging/{iid}/file", headers=H(world["doc_b"])).status_code == 404   # ...and still not theirs
    assert client.get(f"/api/v1/imaging/patient/{pid}", headers=H(world["recep_a"])).status_code == 403


def test_prescription_safety_check(client, world, db_session):
    from app.models.history import ClinicalRecord

    h = H(world["doc_a"])
    pid = world["pat_a"].id
    db_session.add(ClinicalRecord(patient_id=pid, clinic_id=world["a"].id, allergies="Alergia a penicilina"))
    db_session.commit()
    client.post("/api/v1/prescriptions/", headers=h, json={"patient_id": pid, "diagnosis": "x", "items": [{"medication_name": "Warfarina", "dosage": "5mg", "frequency": "24h"}]})
    r = client.post("/api/v1/prescriptions/check", headers=h, json={"patient_id": pid, "medications": ["Amoxicilina", "Ibuprofeno", "Warfarina"]}).json()
    msgs = " | ".join(w["message"] for w in r["warnings"])
    assert any(w["level"] == "danger" for w in r["warnings"]) and "penicilina" in msgs      # allergy class match
    assert "ya hay una receta activa" in msgs                                                # duplicate
    assert "hemorragia" in msgs                                                              # warfarin + NSAID
    clean = client.post("/api/v1/prescriptions/check", headers=h, json={"patient_id": pid, "medications": ["Paracetamol"]}).json()
    assert clean["warnings"] == []
    assert client.post("/api/v1/prescriptions/check", headers=H(world["doc_b"]), json={"patient_id": pid, "medications": ["x"]}).status_code == 404
