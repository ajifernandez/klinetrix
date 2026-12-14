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
from app.models.diagnostics import DiagnosticOrder, DiagnosticResult
from app.models.documents import ClinicalDocument
from app.models.user import Patient


def _configure_diagnostics(clinic: Clinic) -> None:
    clinic.clinic_type = "ambulatory_diagnostics"
    clinic.clinic_specialties = ["ambulatory_diagnostics"]
    clinic.enabled_modules = default_modules_for("ambulatory_diagnostics")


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


def _order_payload():
    return {
        "test_code": "DEMO-TEST",
        "test_name": "Prueba ambulatoria",
        "indication": "Contexto de solicitud de demostración",
    }


def _result_payload(**overrides):
    return {
        "performed_at": "2026-03-14T10:00:00Z",
        "result_summary": "Resultado de prueba sintético",
        "structured_values": [{"label": "Resultado", "value": "Cualitativo de ejemplo", "unit": None}],
        "source": "manual",
        "provenance": "Captura manual de demostración",
        **overrides,
    }


def test_diagnostic_order_schedule_result_and_document_are_separate_and_audited(
    client, auth_headers, db_session, test_clinic, test_patient
):
    _configure_diagnostics(test_clinic)
    db_session.commit()
    _add_consent(db_session, test_clinic, test_patient)
    base_url = f"/api/v1/doctor/patients/{test_patient.id}/diagnostics/orders"

    created_order = client.post(base_url, headers=auth_headers, json=_order_payload())
    assert created_order.status_code == 201, created_order.text
    order_id = created_order.json()["id"]
    assert created_order.json()["status"] == "requested"
    assert created_order.json()["result"] is None

    scheduled = client.patch(
        f"{base_url}/{order_id}",
        headers=auth_headers,
        json={"status": "scheduled", "scheduled_at": "2026-03-20T10:00:00Z"},
    )
    assert scheduled.status_code == 200
    assert scheduled.json()["status"] == "scheduled"

    result = client.post(
        f"{base_url}/{order_id}/results",
        headers=auth_headers,
        json=_result_payload(),
    )
    assert result.status_code == 201, result.text
    body = result.json()
    assert body["status"] == "completed"
    assert body["result"]["source"] == "manual"
    assert body["result"]["structured_values"][0]["label"] == "Resultado"

    stored_name, stored_indication, stored_summary, stored_values, stored_provenance = db_session.execute(
        text(
            "SELECT o.test_name, o.indication, r.result_summary, r.structured_values, r.provenance "
            "FROM diagnostic_orders o JOIN diagnostic_results r ON r.order_id = o.id "
            "WHERE o.id = :id"
        ),
        {"id": order_id},
    ).one()
    assert all(is_encrypted(value) for value in (
        stored_name, stored_indication, stored_summary, stored_values, stored_provenance
    ))

    listed = client.get(base_url, headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == order_id
    actions = {
        row.action
        for row in db_session.query(AuditLog)
        .filter(AuditLog.patient_id == test_patient.id)
        .all()
    }
    assert {
        "CREATE_DIAGNOSTIC_ORDER",
        "UPDATE_DIAGNOSTIC_ORDER",
        "CREATE_DIAGNOSTIC_RESULT",
        "VIEW_DIAGNOSTIC_ORDERS",
    }.issubset(actions)


def test_diagnostic_workflow_requires_consent_and_same_patient_report(
    client, auth_headers, db_session, test_clinic, test_patient, test_doctor
):
    _configure_diagnostics(test_clinic)
    db_session.commit()
    base_url = f"/api/v1/doctor/patients/{test_patient.id}/diagnostics/orders"
    denied = client.post(base_url, headers=auth_headers, json=_order_payload())
    assert denied.status_code == 403
    assert db_session.query(DiagnosticOrder).count() == 0

    _add_consent(db_session, test_clinic, test_patient)
    order = client.post(base_url, headers=auth_headers, json=_order_payload())
    assert order.status_code == 201
    order_id = order.json()["id"]
    other_patient = Patient(
        full_name="Paciente diferente",
        email="different-diagnostic-patient@example.test",
        clinic_id=test_clinic.id,
    )
    db_session.add(other_patient)
    db_session.flush()
    document = ClinicalDocument(
        clinic_id=test_clinic.id,
        patient_id=other_patient.id,
        doctor_id=test_doctor.id,
        number=f"DOC-DIAG-{test_clinic.id}-01",
        doc_type="report",
        title="Informe de otro paciente",
        body="Documento de otra historia clínica",
        status="issued",
    )
    db_session.add(document)
    db_session.commit()

    response = client.post(
        f"{base_url}/{order_id}/results",
        headers=auth_headers,
        json=_result_payload(
            source="document_review",
            clinical_document_id=document.id,
        ),
    )
    assert response.status_code == 404
    assert db_session.query(DiagnosticResult).filter(
        DiagnosticResult.order_id == order_id
    ).count() == 0


def test_diagnostic_routes_require_profile_module_and_valid_transitions(
    client, auth_headers, db_session, test_clinic, test_patient
):
    _configure_diagnostics(test_clinic)
    db_session.commit()
    base_url = f"/api/v1/doctor/patients/{test_patient.id}/diagnostics/orders"
    request = client.post(base_url, headers=auth_headers, json=_order_payload())
    assert request.status_code == 403
    _add_consent(db_session, test_clinic, test_patient)
    request = client.post(base_url, headers=auth_headers, json=_order_payload())
    assert request.status_code == 201
    order_id = request.json()["id"]

    invalid_schedule = client.patch(
        f"{base_url}/{order_id}",
        headers=auth_headers,
        json={"status": "scheduled"},
    )
    assert invalid_schedule.status_code == 422

    test_clinic.enabled_modules = default_modules_for("general_medicine")
    db_session.commit()
    hidden = client.get(base_url, headers=auth_headers)
    assert hidden.status_code == 404


def test_diagnostic_migration_creates_and_drops_tables():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "add_diagnostic_workflows.py"
    )
    spec = importlib.util.spec_from_file_location("diagnostic_workflow_migration", migration_path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")

    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()
    tables = set(inspect(engine).get_table_names())
    assert {"diagnostic_orders", "diagnostic_results"}.issubset(tables)
    assert {
        column["name"] for column in inspect(engine).get_columns("diagnostic_results")
    } >= {"order_id", "clinical_document_id", "structured_values", "provenance"}

    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
    tables = set(inspect(engine).get_table_names())
    assert not {"diagnostic_orders", "diagnostic_results"}.intersection(tables)
    engine.dispose()