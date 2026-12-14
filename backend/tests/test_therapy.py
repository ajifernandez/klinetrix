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
from app.models.therapy import TherapyEpisode, TherapyGoal, TherapySession
from app.models.user import Patient


def _configure_therapy(clinic: Clinic) -> None:
    clinic.clinic_type = "speech_therapy"
    clinic.clinic_specialties = ["speech_therapy"]
    clinic.enabled_modules = default_modules_for("speech_therapy")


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


def test_therapy_episode_goals_and_sessions_are_scoped_audited_and_encrypted(
    client, auth_headers, db_session, test_clinic, test_patient
):
    _configure_therapy(test_clinic)
    db_session.commit()
    _add_consent(db_session, test_clinic, test_patient)
    base_url = f"/api/v1/doctor/patients/{test_patient.id}/therapy/episodes"

    created = client.post(
        base_url,
        headers=auth_headers,
        json={
            "discipline": "speech_therapy",
            "title": "Episodio de comunicación",
            "started_at": "2026-03-01T10:00:00Z",
            "referral_reason": "Seguimiento solicitado por el paciente",
        },
    )
    assert created.status_code == 201, created.text
    episode_id = created.json()["id"]

    goal = client.post(
        f"{base_url}/{episode_id}/goals",
        headers=auth_headers,
        json={"description": "Registrar avances en tareas acordadas"},
    )
    assert goal.status_code == 201, goal.text
    goal_id = goal.json()["id"]

    updated_goal = client.patch(
        f"{base_url}/{episode_id}/goals/{goal_id}",
        headers=auth_headers,
        json={"status": "achieved"},
    )
    assert updated_goal.status_code == 200
    assert updated_goal.json()["status"] == "achieved"

    session = client.post(
        f"{base_url}/{episode_id}/sessions",
        headers=auth_headers,
        json={
            "performed_at": "2026-03-14T10:00:00Z",
            "duration_minutes": 45,
            "session_notes": "Evolución observada durante la sesión",
            "home_program": "Actividad acordada con el profesional",
            "goals_addressed": [goal_id],
        },
    )
    assert session.status_code == 201, session.text
    session_id = session.json()["id"]

    listed = client.get(base_url, headers=auth_headers)
    assert listed.status_code == 200
    episode = next(row for row in listed.json() if row["id"] == episode_id)
    assert episode["goals"][0]["status"] == "achieved"
    assert episode["sessions"][0]["goals_addressed"] == [goal_id]

    encrypted_reason, encrypted_goal, encrypted_notes, encrypted_home_program = db_session.execute(
        text(
            "SELECT e.referral_reason, g.description, s.session_notes, s.home_program "
            "FROM therapy_episodes e "
            "JOIN therapy_goals g ON g.episode_id = e.id "
            "JOIN therapy_sessions s ON s.episode_id = e.id "
            "WHERE e.id = :episode_id AND s.id = :session_id"
        ),
        {"episode_id": episode_id, "session_id": session_id},
    ).one()
    assert all(is_encrypted(value) for value in (
        encrypted_reason, encrypted_goal, encrypted_notes, encrypted_home_program
    ))
    actions = {
        row.action
        for row in db_session.query(AuditLog)
        .filter(AuditLog.patient_id == test_patient.id)
        .all()
    }
    assert {
        "CREATE_THERAPY_EPISODE",
        "CREATE_THERAPY_GOAL",
        "UPDATE_THERAPY_GOAL",
        "CREATE_THERAPY_SESSION",
        "VIEW_THERAPY_EPISODES",
    }.issubset(actions)


def test_therapy_writes_require_consent_and_the_selected_discipline(
    client, auth_headers, db_session, test_clinic, test_patient
):
    _configure_therapy(test_clinic)
    db_session.commit()
    base_url = f"/api/v1/doctor/patients/{test_patient.id}/therapy/episodes"
    payload = {
        "discipline": "speech_therapy",
        "title": "Episodio de prueba",
        "started_at": "2026-03-01T10:00:00Z",
    }
    no_consent = client.post(base_url, headers=auth_headers, json=payload)
    assert no_consent.status_code == 403
    assert db_session.query(TherapyEpisode).count() == 0

    _add_consent(db_session, test_clinic, test_patient)
    wrong_discipline = client.post(
        base_url,
        headers=auth_headers,
        json={**payload, "discipline": "chiropractic"},
    )
    assert wrong_discipline.status_code == 422


def test_therapy_routes_are_hidden_when_module_is_disabled(
    client, auth_headers, db_session, test_clinic, test_patient
):
    test_clinic.enabled_modules = default_modules_for("general_medicine")
    db_session.commit()
    response = client.get(
        f"/api/v1/doctor/patients/{test_patient.id}/therapy/episodes",
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_therapy_episodes_do_not_cross_clinic_boundaries(
    client, auth_headers, db_session, test_clinic
):
    _configure_therapy(test_clinic)
    other_clinic = Clinic(name="Otra clínica terapia", slug="otra-clinica-terapia")
    db_session.add(other_clinic)
    db_session.flush()
    other_patient = Patient(
        full_name="Paciente de otro tenant",
        email="other-therapy-patient@example.test",
        clinic_id=other_clinic.id,
    )
    db_session.add(other_patient)
    db_session.commit()

    response = client.get(
        f"/api/v1/doctor/patients/{other_patient.id}/therapy/episodes",
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_therapy_migration_creates_and_drops_tables():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "add_therapy_workflows.py"
    )
    spec = importlib.util.spec_from_file_location("therapy_workflow_migration", migration_path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()
    tables = set(inspect(engine).get_table_names())
    assert {"therapy_episodes", "therapy_goals", "therapy_sessions"}.issubset(tables)
    assert {
        column["name"] for column in inspect(engine).get_columns("therapy_sessions")
    } >= {"session_notes", "home_program", "goals_addressed"}

    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
    tables = set(inspect(engine).get_table_names())
    assert not {"therapy_episodes", "therapy_goals", "therapy_sessions"}.intersection(tables)
    engine.dispose()