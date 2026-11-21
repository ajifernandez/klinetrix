"""Full multi-specialty demo seed."""
from datetime import datetime, timedelta

from app.models.consultation import Consultation
from app.models.history import ClinicalRecord
from app.models.user import User
from app.services import records as record_svc
from app.services.demo_seed import STAFF, seed_full_demo
from tests.test_clinic_ops import H, mk_user, world  # noqa: F401


def test_full_demo_seed_builds_a_complete_clinic(client, world, db_session):
    db = db_session
    from decimal import Decimal

    from app.main import ADDON_CATALOG
    from app.models.addon import Addon
    for code, name, desc, price, model, released, inc, up, label in ADDON_CATALOG:   # the real catalog is seeded at startup
        db.add(Addon(code=code, name=name, description=desc, monthly_price=Decimal(price), pricing_model=model, released=released,
                     included_units=inc, unit_price=Decimal(up), unit_label=label))
    db.commit()
    res = seed_full_demo(db, world["b"], owner=world["owner_b"])        # clinic B is not the "primary" one
    assert res["skipped"] is False and res["doctors"] == len(STAFF) and res["consultations"] > 150 and res["records"] > 100

    docs = db.query(User).filter(User.clinic_id == world["b"].id, User.license_number.like("DEMO-%")).all()   # the fixture's own doctor is not part of the demo
    by_spec = {}
    for d in docs:
        by_spec[d.specialty] = by_spec.get(d.specialty, 0) + 1
    assert by_spec["Medicina de familia"] == 2 and by_spec["Pediatría"] == 2 and by_spec["Logopedia"] == 3
    assert {"Ginecología", "Cardiología", "Urología"} <= set(by_spec)

    # nobody is double-booked (the agenda would reject it) and every doctor has work
    for d in docs:
        rows = sorted(db.query(Consultation).filter(Consultation.doctor_id == d.id, Consultation.status.notin_(["cancelled", "no_show"])).all(), key=lambda c: c.scheduled_at)
        assert rows, d.full_name
        for a, b in zip(rows, rows[1:]):
            assert a.scheduled_at + timedelta(minutes=a.duration_minutes) <= b.scheduled_at, d.full_name

    # notes are signed by the doctor who saw the patient, and every patient's chain verifies
    recs = db.query(ClinicalRecord).filter(ClinicalRecord.clinic_id == world["b"].id).all()
    assert recs and all(r.author_id and r.record_hash for r in recs)
    pids = {r.patient_id for r in recs}
    assert all(record_svc.verify_chain(db, pid)["valid"] for pid in pids)

    # the demo logins work and see their own world
    ped = db.query(User).filter(User.email == f"pediatria1.demo{world['b'].id}@telemed.es").first()
    assert ped and ped.role == "specialist"
    from app.core.security import verify_password
    assert verify_password("Demo123!", ped.hashed_password)
    d0 = datetime.utcnow().date()
    wk = client.get("/api/v1/agenda/", params={"from": d0 - timedelta(days=7), "to": d0 + timedelta(days=10)}, headers=H(world["owner_b"])).json()
    assert len(wk["items"]) > 100 and set(wk["specialties"]) >= {"Pediatría", "Logopedia", "Cardiología", "Urología"}
    assert wk["addons"]["whatsapp"] and wk["addons"]["calendar"] and len(wk["blocks"]) >= 1          # every add-on on, blocks shown
    month = datetime.utcnow().strftime("%Y-%m")
    st = client.get(f"/api/v1/clinic/settlements?month={month}", headers=H(world["owner_b"])).json()
    assert st["totals"]["collected"] > 0 and len(st["rows"]) >= len(STAFF)
    inv = client.get("/api/v1/clinic/invoices", headers=H(world["owner_b"])).json()
    assert {"paid", "issued"} <= {i["status"] for i in inv} and {"patient", "insurer"} <= {i["payer_type"] for i in inv}
    assert client.get("/api/v1/clinic/invoices/verify-chain", headers=H(world["owner_b"])).json()["valid"] is True
    sub = client.get("/api/v1/clinic/subscription", headers=H(world["owner_b"])).json()
    assert all(a["enabled"] for a in sub["addons"] if a["released"])


def test_existing_family_doctors_are_reused_and_duplicates_can_be_merged(world, db_session):
    from app.models.history import ClinicalRecord
    from app.services.demo_seed import merge_user

    db = db_session
    world["a"].id  # clinic A is the oldest = "primary demo clinic"
    beatriz = mk_user(db, "beatrizjc87@gmail.com", "specialist", world["a"], is_medical_professional=True)   # the live demo account
    beatriz.full_name = "Beatriz Jiménez Canet"
    db.commit()
    seed_full_demo(db, world["a"], owner=world["owner_a"])
    familia = db.query(User).filter(User.clinic_id == world["a"].id, User.specialty == "Medicina de familia").all()
    assert beatriz.id in {u.id for u in familia} and len([u for u in familia if u.is_medical_professional and u.license_number and u.license_number.startswith("DEMO")]) == 1
    # merging a duplicate keeps every note verifiable
    dup = db.query(User).filter(User.clinic_id == world["a"].id, User.full_name == "Dr. Carlos López").first()
    n_before = db.query(ClinicalRecord).filter(ClinicalRecord.author_id == dup.id).count()
    pids = {r.patient_id for r in db.query(ClinicalRecord).filter(ClinicalRecord.author_id == dup.id)}
    assert n_before > 0
    moved = merge_user(db, dup, beatriz)
    assert moved["clinical_records"] == n_before and db.query(User).filter(User.id == dup.id).first() is None
    assert db.query(ClinicalRecord).filter(ClinicalRecord.author_id == beatriz.id).count() >= n_before
    assert all(record_svc.verify_chain(db, pid)["valid"] for pid in pids)


def test_demo_seed_is_idempotent_and_superadmin_can_load_it_anywhere(client, world, db_session, superadmin_auth_headers):
    first = client.post(f"/api/v1/platform/clinics/{world['a'].id}/seed-demo", headers=superadmin_auth_headers).json()
    assert first["skipped"] is False
    n = db_session.query(Consultation).count()
    again = client.post(f"/api/v1/platform/clinics/{world['a'].id}/seed-demo", headers=superadmin_auth_headers).json()
    assert again == {"skipped": True} and db_session.query(Consultation).count() == n
    assert client.post(f"/api/v1/platform/clinics/{world['a'].id}/seed-demo", headers=H(world["owner_a"])).status_code == 403
    hist = [h["action"] for h in client.get(f"/api/v1/platform/clinics/{world['a'].id}/history", headers=superadmin_auth_headers).json()]
    assert "demo_loaded" in hist
