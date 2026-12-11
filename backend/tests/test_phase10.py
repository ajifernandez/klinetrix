"""Append-only clinical notes: authorship, corrections, hash chain, audit."""
from datetime import datetime

from app.models.audit import AuditLog
from app.models.history import ClinicalRecord
from app.models.consent import PatientConsent
from app.models.prescription import Prescription, PrescriptionItem
from tests.test_clinic_ops import H, mk_user, world  # noqa: F401


def post(client, h, pid, **kw):
    return client.post(f"/api/v1/doctor/patients/{pid}/history", headers=h, json=kw)


def consent_patient(world):
    world["db"].add(PatientConsent(
        patient_id=world["pat_a"].id,
        clinic_id=world["a"].id,
        consent_type="data_processing",
        version="1.0",
        is_active=True,
        consented_at=datetime.utcnow(),
    ))
    world["db"].commit()


def test_notes_cannot_be_edited_or_deleted_by_anyone(client, world):
    pid = world["pat_a"].id
    consent_patient(world)
    rec = post(client, H(world["doc_a"]), pid, chief_complaint="Dolor", assessment="Lumbalgia").json()
    for who in ("doc_a", "owner_a"):                       # not even the author or the owner
        h = H(world[who])
        r = client.put(f"/api/v1/doctor/patients/{pid}/history/{rec['id']}", headers=h, json={"assessment": "cambiado"})
        assert r.status_code == 405 and "corrección" in r.json()["detail"]
        assert client.delete(f"/api/v1/doctor/patients/{pid}/history/{rec['id']}", headers=h).status_code == 405
    again = client.get(f"/api/v1/doctor/patients/{pid}/history", headers=H(world["doc_a"])).json()
    assert [n["assessment"] for n in again] == ["Lumbalgia"]


def test_each_note_records_its_author_and_corrections_link_to_the_original(client, world, db_session):
    pid = world["pat_a"].id
    consent_patient(world)
    doc2 = mk_user(db_session, "doc2@a.es", "specialist", world["a"], is_medical_professional=True)
    doc2.full_name = "Dra. Segunda"
    db_session.commit()
    first = post(client, H(world["doc_a"]), pid, chief_complaint="Tos", plan="Reposo").json()
    fix = post(client, H(doc2), pid, chief_complaint="Tos (corrección)", plan="Reposo y control en 48 h", amends_id=first["id"]).json()
    assert first["author_id"] == world["doc_a"].id and fix["author_id"] == doc2.id and fix["amends_id"] == first["id"]
    notes = {n["id"]: n for n in client.get(f"/api/v1/doctor/patients/{pid}/history", headers=H(world["doc_a"])).json()}
    assert notes[first["id"]]["plan"] == "Reposo"                          # the original is untouched
    assert notes[first["id"]]["amended_by"] == [fix["id"]] and notes[fix["id"]]["author_name"] == "Dra. Segunda"
    assert notes[first["id"]]["short_hash"] and notes[fix["id"]]["short_hash"] != notes[first["id"]]["short_hash"]
    # corrections can only point at notes of the SAME patient
    assert post(client, H(world["doc_a"]), pid, chief_complaint="y", amends_id=99999).status_code == 400
    # audit trail
    actions = [a.action for a in db_session.query(AuditLog).filter(AuditLog.patient_id == pid).order_by(AuditLog.id)]
    assert actions == ["CREATE_RECORD", "AMEND_RECORD"]


def test_hash_chain_detects_tampering_and_survives_legal_anonymisation(client, world, db_session):
    pid = world["pat_a"].id
    consent_patient(world)
    h = H(world["doc_a"])
    for i in range(3):
        post(client, h, pid, chief_complaint=f"Visita {i}", assessment="ok")
    assert client.get(f"/api/v1/doctor/patients/{pid}/history/verify", headers=h).json() == {"checked": 3, "valid": True, "broken": [], "legacy_unsigned": 0}
    middle = db_session.query(ClinicalRecord).filter(ClinicalRecord.patient_id == pid).order_by(ClinicalRecord.id).all()[1]
    middle.assessment = "alterado directamente en la base de datos"
    db_session.commit()
    res = client.get(f"/api/v1/doctor/patients/{pid}/history/verify", headers=h).json()
    assert res["valid"] is False and middle.id in res["broken"]
    prescription = Prescription(
        patient_id=pid,
        doctor_id=world["doc_a"].id,
        clinic_id=world["a"].id,
        diagnosis="Diagnóstico heredado",
        notes="Nota heredada",
    )
    prescription.items.append(PrescriptionItem(
        medication_name="Medicamento heredado",
        dosage="1 unidad",
        frequency="Cada día",
    ))
    db_session.add(prescription)
    db_session.commit()
    # the RGPD right to be forgotten is a logged, legal rewrite: it re-seals the chain
    assert client.delete(f"/api/v1/rgpd/forget/{pid}", headers=H(world["owner_a"])).status_code == 200
    assert client.get(f"/api/v1/doctor/patients/{pid}/history/verify", headers=h).json()["valid"] is True
    anonymized = db_session.query(Prescription).filter(Prescription.id == prescription.id).one()
    assert anonymized.diagnosis == "ANONYMIZED" and anonymized.notes == "ANONYMIZED"
    item = anonymized.items[0]
    assert (item.medication_name, item.dosage, item.frequency) == ("ANONYMIZED", "ANONYMIZED", "ANONYMIZED")


def test_legacy_notes_without_author_still_work(client, world, db_session):
    pid = world["pat_a"].id
    consent_patient(world)
    db_session.add(ClinicalRecord(patient_id=pid, clinic_id=world["a"].id, chief_complaint="Antigua", created_at=datetime(2020, 1, 1)))
    db_session.commit()
    h = H(world["doc_a"])
    post(client, h, pid, chief_complaint="Nueva")
    notes = client.get(f"/api/v1/doctor/patients/{pid}/history", headers=h).json()
    assert {n["chief_complaint"]: n["author_name"] for n in notes} == {"Antigua": None, "Nueva": world["doc_a"].full_name}
    assert client.get(f"/api/v1/doctor/patients/{pid}/history/verify", headers=h).json() == {"checked": 1, "valid": True, "broken": [], "legacy_unsigned": 1}
    assert client.get(f"/api/v1/doctor/patients/{world['pat_b'].id}/history", headers=h).status_code == 404   # other clinic
