import importlib.util
from datetime import datetime, timezone
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text

from app.core.clinic_config import default_modules_for
from app.core.encrypted_type import is_encrypted
from app.models.audit import AuditLog
from app.models.clinic import Clinic
from app.models.consent import PatientConsent
from app.models.documents import ClinicalDocument
from app.models.user import Patient
from app.models.audiology import AudiologyAssessment


def _configure_audiology(clinic: Clinic) -> None:
    clinic.clinic_type = "audiology"
    clinic.clinic_specialties = ["audiology"]
    clinic.enabled_modules = default_modules_for("audiology")


def _add_consent(db_session, clinic: Clinic, patient: Patient) -> None:
    db_session.add(PatientConsent(
        patient_id=patient.id,
        clinic_id=clinic.id,
        consent_type="data_processing",
        version="1.0",
        is_active=True,
        consented_at=datetime.now(timezone.utc),
    ))
    db_session.commit()


def _series_payload(**overrides):
    return {
        "performed_at": "2026-03-14T10:00:00Z",
        "test_type": "air_conduction",
        "thresholds": [
            {"frequency_hz": 250, "left_db_hl": 15, "right_db_hl": 10},
            {"frequency_hz": 1000, "left_db_hl": 20, "right_db_hl": 15},
            {"frequency_hz": 4000, "left_db_hl": 25, "right_db_hl": 20},
        ],
        "source": "manual",
        "provenance": "Audiómetro de demostración",
        "notes": "Serie sintética de pruebas.",
        **overrides,
    }


def test_audiology_assessment_keeps_units_provenance_and_document_reference(
    client, auth_headers, db_session, test_clinic, test_patient, test_doctor
):
    _configure_audiology(test_clinic)
    db_session.commit()
    _add_consent(db_session, test_clinic, test_patient)
    document = ClinicalDocument(
        clinic_id=test_clinic.id,
        patient_id=test_patient.id,
        doctor_id=test_doctor.id,
        number=f"DOC-AUDIO-{test_clinic.id}-01",
        doc_type="report",
        title="Informe de audiometría",
        body="Documento sintético de demostración",
        status="issued",
    )
    db_session.add(document)
    db_session.commit()
    url = f"/api/v1/doctor/patients/{test_patient.id}/audiology/assessments"

    created = client.post(
        url,
        headers=auth_headers,
        json=_series_payload(
            source="document_review",
            provenance="Informe de audiometría DOC-AUDIO",
            clinical_document_id=document.id,
        ),
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["threshold_unit"] == "dB HL"
    assert body["clinical_document_id"] == document.id
    assert body["thresholds"][0] == {
        "frequency_hz": 250,
        "left_db_hl": 15.0,
        "right_db_hl": 10.0,
    }
    thresholds, provenance, notes = db_session.execute(
        text(
            "SELECT thresholds, provenance, notes FROM audiology_assessments "
            "WHERE id = :id"
        ),
        {"id": body["id"]},
    ).one()
    assert all(is_encrypted(value) for value in (thresholds, provenance, notes))

    listed = client.get(url, headers=auth_headers)
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()] == [body["id"]]
    actions = {
        row.action
        for row in db_session.query(AuditLog)
        .filter(AuditLog.patient_id == test_patient.id)
        .all()
    }
    assert {"CREATE_AUDIOLOGY_ASSESSMENT", "VIEW_AUDIOLOGY_ASSESSMENTS"}.issubset(actions)


def test_audiology_rejects_invalid_thresholds_foreign_documents_and_missing_consent(
    client, auth_headers, db_session, test_clinic, test_patient, test_doctor
):
    _configure_audiology(test_clinic)
    db_session.commit()
    url = f"/api/v1/doctor/patients/{test_patient.id}/audiology/assessments"
    no_consent = client.post(url, headers=auth_headers, json=_series_payload())
    assert no_consent.status_code == 403

    _add_consent(db_session, test_clinic, test_patient)
    invalid_range = _series_payload(thresholds=[
        {"frequency_hz": 500, "left_db_hl": 130, "right_db_hl": 10}
    ])
    assert client.post(url, headers=auth_headers, json=invalid_range).status_code == 422

    duplicate_frequency = _series_payload(thresholds=[
        {"frequency_hz": 500, "left_db_hl": 10},
        {"frequency_hz": 500, "right_db_hl": 15},
    ])
    assert client.post(url, headers=auth_headers, json=duplicate_frequency).status_code == 422
    assert client.post(
        url,
        headers=auth_headers,
        json=_series_payload(source="document_review", clinical_document_id=None),
    ).status_code == 422

    other_patient = Patient(
        full_name="Paciente diferente",
        email="different-audiology-patient@example.test",
        clinic_id=test_clinic.id,
    )
    db_session.add(other_patient)
    db_session.flush()
    document = ClinicalDocument(
        clinic_id=test_clinic.id,
        patient_id=other_patient.id,
        doctor_id=test_doctor.id,
        number=f"DOC-AUDIO-{test_clinic.id}-02",
        doc_type="report",
        title="Informe de otro paciente",
        body="Documento de otra historia clínica",
        status="issued",
    )
    db_session.add(document)
    db_session.commit()
    foreign_document = client.post(
        url,
        headers=auth_headers,
        json=_series_payload(
            source="document_review",
            clinical_document_id=document.id,
        ),
    )
    assert foreign_document.status_code == 404
    assert db_session.query(AudiologyAssessment).filter(
        AudiologyAssessment.patient_id == test_patient.id
    ).count() == 0


def test_audiology_routes_require_the_tenant_module(
    client, auth_headers, db_session, test_clinic, test_patient
):
    test_clinic.enabled_modules = default_modules_for("general_medicine")
    db_session.commit()
    response = client.get(
        f"/api/v1/doctor/patients/{test_patient.id}/audiology/assessments",
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_audiology_migration_creates_and_drops_table():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "add_audiology_assessments.py"
    )
    spec = importlib.util.spec_from_file_location("audiology_assessment_migration", migration_path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()
    assert "audiology_assessments" in inspect(engine).get_table_names()
    assert {
        column["name"] for column in inspect(engine).get_columns("audiology_assessments")
    } >= {"threshold_unit", "thresholds", "source", "provenance", "clinical_document_id"}

    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
    assert "audiology_assessments" not in inspect(engine).get_table_names()
    engine.dispose()