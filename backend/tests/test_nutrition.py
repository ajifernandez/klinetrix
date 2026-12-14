import importlib.util
from datetime import datetime, timezone
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text

from app.core.encrypted_type import is_encrypted
from app.core.clinic_config import default_modules_for
from app.models.audit import AuditLog
from app.models.clinic import Clinic
from app.models.consent import PatientConsent
from app.models.nutrition import NutritionAssessment
from app.models.tanita import TanitaMeasurement
from app.models.user import Patient


def _enable_nutrition(db_session, clinic: Clinic) -> None:
    clinic.enabled_modules = list(dict.fromkeys([
        *default_modules_for("general_medicine"),
        "nutrition_followup",
        "tanita_measurements",
    ]))
    db_session.commit()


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


def test_nutrition_assessment_is_encrypted_and_links_tanita(
    client, auth_headers, db_session, test_clinic, test_patient, test_doctor
):
    _enable_nutrition(db_session, test_clinic)
    _add_consent(db_session, test_clinic, test_patient)
    measurement = TanitaMeasurement(
        clinic_id=test_clinic.id,
        patient_id=test_patient.id,
        measured_at=datetime(2025, 3, 14, 8, 30),
        source="manual",
        metrics={"weight": 72.4},
        segmental_metrics={},
        created_by_id=test_doctor.id,
    )
    db_session.add(measurement)
    db_session.commit()

    url = f"/api/v1/doctor/patients/{test_patient.id}/nutrition/assessments"
    created = client.post(
        url,
        headers=auth_headers,
        json={
            "assessment_type": "initial",
            "recorded_at": "2025-03-14T09:30:00Z",
            "dietary_pattern": "Registro descriptivo de ejemplo",
            "goals": ["Registrar hábitos", "Revisar evolución"],
            "professional_notes": "Sin diagnóstico automático",
            "tanita_measurement_id": measurement.id,
        },
    )

    assert created.status_code == 201, created.text
    body = created.json()
    assert body["tanita_measurement_id"] == measurement.id
    assert body["goals"] == ["Registrar hábitos", "Revisar evolución"]
    stored_pattern, stored_goals, stored_notes = db_session.execute(
        text(
            "SELECT dietary_pattern, goals, professional_notes "
            "FROM nutrition_assessments WHERE id = :id"
        ),
        {"id": body["id"]},
    ).one()
    assert is_encrypted(stored_pattern)
    assert is_encrypted(stored_goals)
    assert is_encrypted(stored_notes)

    listed = client.get(url, headers=auth_headers)
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json()] == [body["id"]]
    assert {
        row.action
        for row in db_session.query(AuditLog)
        .filter(AuditLog.patient_id == test_patient.id)
        .all()
    } >= {"CREATE_NUTRITION_ASSESSMENT", "VIEW_NUTRITION_ASSESSMENTS"}


def test_nutrition_assessment_requires_consent_and_patient_owned_measurement(
    client, auth_headers, db_session, test_clinic, test_patient, test_doctor
):
    _enable_nutrition(db_session, test_clinic)
    url = f"/api/v1/doctor/patients/{test_patient.id}/nutrition/assessments"
    payload = {
        "assessment_type": "follow_up",
        "recorded_at": "2025-03-14T09:30:00Z",
        "professional_notes": "Seguimiento",
    }
    denied = client.post(url, headers=auth_headers, json=payload)
    assert denied.status_code == 403
    assert db_session.query(NutritionAssessment).count() == 0

    _add_consent(db_session, test_clinic, test_patient)
    other_patient = Patient(
        full_name="Paciente diferente",
        email="different-nutrition-patient@example.test",
        clinic_id=test_clinic.id,
    )
    db_session.add(other_patient)
    db_session.flush()
    other_measurement = TanitaMeasurement(
        clinic_id=test_clinic.id,
        patient_id=other_patient.id,
        measured_at=datetime(2025, 3, 14, 8, 30),
        source="manual",
        metrics={"weight": 68.0},
        segmental_metrics={},
        created_by_id=test_doctor.id,
    )
    db_session.add(other_measurement)
    db_session.commit()

    invalid_link = client.post(
        url,
        headers=auth_headers,
        json={**payload, "tanita_measurement_id": other_measurement.id},
    )
    assert invalid_link.status_code == 404
    assert db_session.query(NutritionAssessment).count() == 0


def test_nutrition_routes_require_the_tenant_module(
    client, auth_headers, db_session, test_clinic, test_patient
):
    test_clinic.enabled_modules = default_modules_for("general_medicine")
    db_session.commit()
    response = client.get(
        f"/api/v1/doctor/patients/{test_patient.id}/nutrition/assessments",
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_nutrition_assessment_migration_creates_and_drops_table():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "add_nutrition_assessments.py"
    )
    spec = importlib.util.spec_from_file_location("nutrition_assessment_migration", migration_path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()
    assert "nutrition_assessments" in inspect(engine).get_table_names()
    assert {
        column["name"] for column in inspect(engine).get_columns("nutrition_assessments")
    } >= {"dietary_pattern", "goals", "professional_notes", "tanita_measurement_id"}

    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
    assert "nutrition_assessments" not in inspect(engine).get_table_names()
    engine.dispose()