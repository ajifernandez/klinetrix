from datetime import datetime

from sqlalchemy import text

from app.core.encrypted_type import EncryptedJSON, EncryptedText, is_encrypted
from app.db.migrate import ENCRYPTED_CLINICAL_COLUMNS, encrypt_existing_clinical_data
from app.models.consultation import Consultation
from app.models.history import ClinicalRecord
from app.models.prescription import Prescription, PrescriptionItem
from app.models.tanita import TanitaMeasurement  # noqa: F401
from tests.conftest import TestingSessionLocal, engine


def _raw(db, table, col, rid):
    return db.execute(text(f"SELECT {col} FROM {table} WHERE id = :i"), {"i": rid}).scalar()


def test_type_roundtrip_and_tolerance():
    t, j = EncryptedText(), EncryptedJSON()
    enc = t.process_bind_param("alergia a la penicilina", None)
    assert is_encrypted(enc) and "penicilina" not in enc
    assert t.process_result_value(enc, None) == "alergia a la penicilina"
    assert t.process_result_value("texto legado sin cifrar", None) == "texto legado sin cifrar"
    assert t.process_bind_param("", None) == "" and t.process_bind_param(None, None) is None
    d = {"dolor": "7", "zona": "lumbar"}
    assert j.process_result_value(j.process_bind_param(d, None), None) == d
    assert j.process_result_value('{"a": 1}', None) == {"a": 1}  # legacy json text
    assert j.process_bind_param(None, None) is None


def test_clinical_fields_are_ciphertext_in_the_database(db_session, test_consultation, test_patient, test_doctor):
    test_consultation.reason_for_visit = "dolor torácico"
    test_consultation.notes = "sospecha de angina"
    rec = ClinicalRecord(patient_id=test_patient.id, chief_complaint="cefalea", allergies="penicilina",
                         custom_fields={"escala": "8"}, created_at=datetime.utcnow())
    rx = Prescription(patient_id=test_patient.id, doctor_id=test_doctor.id, diagnosis="HTA", notes="control")
    rx.items.append(PrescriptionItem(medication_name="Enalapril", dosage="10 mg", frequency="cada 24h", instructions="en ayunas"))
    db_session.add_all([rec, rx])
    db_session.commit()
    for table, col, rid, secret in [
        ("consultations", "reason_for_visit", test_consultation.id, "torácico"),
        ("consultations", "notes", test_consultation.id, "angina"),
        ("clinical_records", "chief_complaint", rec.id, "cefalea"),
        ("clinical_records", "allergies", rec.id, "penicilina"),
        ("clinical_records", "custom_fields", rec.id, "escala"),
        ("prescriptions", "diagnosis", rx.id, "HTA"),
        ("prescription_items", "medication_name", rx.items[0].id, "Enalapril"),
        ("prescription_items", "instructions", rx.items[0].id, "ayunas"),
    ]:
        raw = _raw(db_session, table, col, rid)
        assert is_encrypted(raw) and secret not in raw, f"{table}.{col} stored in clear"
    db_session.expire_all()  # ORM still returns plaintext
    got = db_session.get(ClinicalRecord, rec.id)
    assert got.chief_complaint == "cefalea" and got.custom_fields == {"escala": "8"}
    assert db_session.get(Consultation, test_consultation.id).notes == "sospecha de angina"


def test_backfill_encrypts_legacy_rows_once_and_reads_stay_correct(db_session, test_patient):
    rec = ClinicalRecord(patient_id=test_patient.id, chief_complaint="x", created_at=datetime.utcnow())
    db_session.add(rec)
    db_session.commit()
    # simulate a pre-encryption row
    db_session.execute(text("UPDATE clinical_records SET chief_complaint='migraña legada', custom_fields='{\"a\": 1}' WHERE id=:i"), {"i": rec.id})
    db_session.commit()
    db_session.expire_all()
    assert db_session.get(ClinicalRecord, rec.id).chief_complaint == "migraña legada"  # readable before backfill

    assert encrypt_existing_clinical_data(engine) >= 2
    assert is_encrypted(_raw(db_session, "clinical_records", "chief_complaint", rec.id))
    assert encrypt_existing_clinical_data(engine) == 0  # idempotent: nothing re-encrypted
    db_session.expire_all()
    got = db_session.get(ClinicalRecord, rec.id)
    assert got.chief_complaint == "migraña legada" and got.custom_fields == {"a": 1}


def test_every_listed_column_exists():
    from sqlalchemy import inspect

    insp = inspect(engine)
    for table, col in ENCRYPTED_CLINICAL_COLUMNS:
        assert col in {c["name"] for c in insp.get_columns(table)}, f"{table}.{col}"
