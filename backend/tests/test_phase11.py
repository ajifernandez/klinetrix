"""Commercial demo seed: sample patients, clinical records and safe idempotency."""

from app.models.clinic_ops import PatientInvoice
from app.models.consultation import Consultation, ConsultationStatus
from app.models.history import ClinicalRecord
from app.models.prescription import Prescription
from app.models.user import Patient
from app.services import records as record_svc
from app.services.commercial_seed import seed_commercial_demo
from tests.test_clinic_ops import H, world  # noqa: F401


def test_commercial_seed_creates_coherent_clinical_demo_and_is_idempotent(world, db_session):
    db = db_session
    clinic = world["b"]
    result = seed_commercial_demo(db, clinic)

    assert result["skipped"] is False
    assert result["patients"] == 5
    assert result["consultations"] == 17
    assert result["consents"] == 5
    patients = db.query(Patient).filter(Patient.clinic_id == clinic.id).all()
    demo_patients = [patient for patient in patients if f".clinic{clinic.id}@" in patient.email]
    assert len(demo_patients) == 5
    assert db.query(Consultation).filter(Consultation.clinic_id == clinic.id).count() == 17
    assert db.query(Consultation).filter(
        Consultation.clinic_id == clinic.id,
        Consultation.consultation_type == "video",
    ).count() == 0
    assert db.query(Prescription).filter(Prescription.clinic_id == clinic.id).count() == 0
    assert db.query(PatientInvoice).filter(PatientInvoice.clinic_id == clinic.id).count() == 5

    records = db.query(ClinicalRecord).filter(ClinicalRecord.clinic_id == clinic.id).all()
    assert len(records) >= 13 and all(record.author_id and record.record_hash for record in records)
    assert all(record_svc.verify_chain(db, patient_id)["valid"] for patient_id in {r.patient_id for r in records})
    assert db.query(Consultation).filter(
        Consultation.clinic_id == clinic.id,
        Consultation.status == ConsultationStatus.IN_PROGRESS,
    ).count() == 0

    consultation_count = db.query(Consultation).filter(Consultation.clinic_id == clinic.id).count()
    assert seed_commercial_demo(db, clinic) == {"skipped": True}
    assert db.query(Consultation).filter(Consultation.clinic_id == clinic.id).count() == consultation_count


def test_superadmin_seed_endpoint_uses_commercial_seed(client, world, db_session, superadmin_auth_headers):
    clinic = world["a"]
    url = f"/api/v1/platform/clinics/{clinic.id}/seed-demo"
    response = client.post(url, headers=superadmin_auth_headers)
    assert response.status_code == 200
    assert response.json()["patients"] == 5

    consultation_count = db_session.query(Consultation).filter(Consultation.clinic_id == clinic.id).count()
    assert client.post(url, headers=superadmin_auth_headers).json() == {"skipped": True}
    assert db_session.query(Consultation).filter(Consultation.clinic_id == clinic.id).count() == consultation_count
    assert client.post(url, headers=H(world["owner_a"])).status_code == 403

    history = client.get(
        f"/api/v1/platform/clinics/{clinic.id}/history",
        headers=superadmin_auth_headers,
    ).json()
    assert "demo_loaded" in [entry["action"] for entry in history]
