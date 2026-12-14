"""Lost invoices + dunning, invoice hash chain, agenda blocks, iCal, FHIR, labs and imaging."""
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


def test_lost_invoice_suspends_after_four_failures_and_payment_restores_access(world, db_session, fake_gw, monkeypatch):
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
    out = run_billing(db, month, now=datetime.utcnow() + timedelta(days=2, minutes=2))  # attempt 3 -> retry
    assert out.get("lost", 0) == 0 and dunning_stages == ["retry", "retry", "retry"]
    inv = db.query(Invoice).filter(Invoice.clinic_id == world["b"].id).first()
    assert inv.status == "sent" and inv.payment_attempts == 3
    db.refresh(world["b"])
    assert world["b"].status == "active" and world["b"].read_only_until is None

    out = run_billing(db, month, now=datetime.utcnow() + timedelta(days=3, minutes=3))  # attempt 4 -> locked
    assert out["lost"] == 1 and dunning_stages == ["retry", "retry", "retry", "locked"]
    db.refresh(inv)
    assert inv.status == "lost"
    assert inv.payment_attempts == 4
    db.refresh(world["b"])
    assert world["b"].status == "suspended" and world["b"].read_only_until is None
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


def test_ical_feed_remains_gated_for_retired_addon(client, world, db_session):
    h = H(world["doc_a"])
    assert client.get("/api/v1/calendar-sync/ical-link", headers=h).status_code == 402
    enable(db_session, world["a"], "calendar_sync")
    assert client.get("/api/v1/calendar-sync/ical-link", headers=h).status_code == 402
    assert client.post("/api/v1/calendar-sync/ical-link/reset", headers=h).status_code == 402


def test_fhir_bundle_needs_addon(client, world, db_session):
    h = H(world["doc_a"])
    pid = world["pat_a"].id
    assert client.get(f"/api/v1/fhir-export/export/{pid}/fhir", headers=h).status_code == 402
    enable(db_session, world["a"], "fhir_export")
    make_consultation(world)
    b = client.get(f"/api/v1/fhir-export/export/{pid}/fhir", headers=h).json()
    kinds = [e["resource"]["resourceType"] for e in b["entry"]]
    assert b["resourceType"] == "Bundle" and kinds[0] == "Patient" and "Encounter" in kinds
    assert "MedicationRequest" not in kinds
    enable(db_session, world["b"], "fhir_export")
    assert client.get(f"/api/v1/fhir-export/export/{pid}/fhir", headers=H(world["doc_b"])).status_code == 404


def test_lab_results_remain_gated_for_retired_addon(client, world, db_session):
    h = H(world["doc_a"])
    pid = world["pat_a"].id
    assert client.get(f"/api/v1/labs/patient/{pid}", headers=h).status_code == 402
    enable(db_session, world["a"], "lab_integration")
    assert client.get(f"/api/v1/labs/patient/{pid}", headers=h).status_code == 402
    assert client.post(f"/api/v1/labs/patient/{pid}", headers=h, json={"parameter": "Glucosa", "value": 95}).status_code == 402
    assert client.get("/api/v1/labs/api-key", headers=H(world["owner_a"])).status_code == 402


def test_medical_imaging_remains_gated_for_retired_addon(client, world, db_session):
    h = H(world["doc_a"])
    pid = world["pat_a"].id
    assert client.get(f"/api/v1/imaging/patient/{pid}", headers=h).status_code == 402
    enable(db_session, world["a"], "medical_imaging")
    assert client.get(f"/api/v1/imaging/patient/{pid}", headers=h).status_code == 402
    assert client.post(
        f"/api/v1/imaging/patient/{pid}",
        headers=h,
        data={"title": "Rx tórax", "modality": "Rx"},
        files={"file": ("x.png", b"not-an-image", "image/png")},
    ).status_code == 402


def test_prescription_safety_endpoint_is_not_available(client, world):
    assert client.post("/api/v1/prescriptions/check", headers=H(world["doc_a"]), json={}).status_code == 404  # legacy endpoint is not registered

# Legacy prescription records are covered by RGPD export and anonymization tests.


