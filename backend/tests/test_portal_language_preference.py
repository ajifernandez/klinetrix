from fastapi import Depends
from sqlalchemy.orm import Session

from app.api.portal import current_patients
from app.db.session import get_db
from app.main import app
from app.models.user import Patient


def test_patient_portal_language_preference_is_persisted(
    client, db_session: Session, test_clinic, monkeypatch
):
    patient = Patient(
        full_name="Portal Patient",
        email="portal-language@example.test",
        phone="+34000000000",
        clinic_id=test_clinic.id,
    )
    db_session.add(patient)
    db_session.commit()
    patient_id = patient.id

    def current_patient_records(db: Session = Depends(get_db)):
        return db.query(Patient).filter(Patient.id == patient_id).all()

    monkeypatch.setitem(app.dependency_overrides, current_patients, current_patient_records)

    update = client.patch(
        "/api/v1/portal/preferences",
        json={"preferred_language": "en"},
    )
    assert update.status_code == 200, update.text
    assert update.json() == {"preferred_language": "en"}

    profile = client.get("/api/v1/portal/me")
    assert profile.status_code == 200, profile.text
    assert profile.json()["preferred_language"] == "en"

    db_session.refresh(patient)
    assert patient.preferred_language == "en"


def test_patient_portal_rejects_unsupported_language(client, monkeypatch):
    def current_patient_records():
        return []

    monkeypatch.setitem(app.dependency_overrides, current_patients, current_patient_records)
    response = client.patch(
        "/api/v1/portal/preferences",
        json={"preferred_language": "fr"},
    )

    assert response.status_code == 422