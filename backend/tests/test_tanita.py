import importlib.util
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine as create_sqlalchemy_engine
from sqlalchemy import inspect, text

from app.core.encrypted_type import is_encrypted
from app.features.clinical_management.api import tanita as tanita_api
from app.features.clinical_management.application.tanita_import import preview_tanita_csv
from app.features.clinical_management.application import tanita_reports
from app.models.audit import AuditLog
from app.models.clinic import Clinic
from app.models.consent import PatientConsent
from app.models.documents import ClinicalDocument
from app.models.tanita import TanitaMeasurement
from app.models.user import Patient
from app.schemas.tanita import TanitaMeasurementCreate, TanitaMeasurementUpdate


@pytest.fixture()
def active_data_processing_consent(db_session, test_clinic, test_patient):
    consent = PatientConsent(
        patient_id=test_patient.id,
        clinic_id=test_clinic.id,
        consent_type="data_processing",
        version="1.0",
        is_active=True,
        consented_at=datetime.utcnow(),
    )
    db_session.add(consent)
    db_session.commit()
    return consent


def test_preview_parses_spanish_csv_decimals_datetime_and_segments():
    csv_bytes = (
        "Exportación Tanita\n"
        "Fecha;Hora;Peso corporal;Grasa corporal %;Masa muscular;IMC;Agua corporal total;"
        "Grasa visceral;Masa ósea;TMB;Ingesta calórica diaria;Clasificación física;"
        "Perímetro abdominal;Left Arm Muscle;Right Arm Fat;Tronco Masa muscular\n"
        "13/02/2025;08:30;70,5;20,2;32,1;23,7;55,5;7;3,1;1500;2200;Atlético;"
        "82,0;2,1;0,8;16,5\n"
    ).encode("utf-8-sig")

    preview = preview_tanita_csv(csv_bytes)

    assert len(preview.rows) == 1
    row = preview.rows[0]
    assert row.measured_at == datetime(2025, 2, 13, 8, 30)
    assert row.metrics == {
        "weight": 70.5,
        "body_fat_pct": 20.2,
        "muscle_mass": 32.1,
        "bmi": 23.7,
        "total_body_water_pct": 55.5,
        "visceral_fat": 7.0,
        "bone_mass": 3.1,
        "bmr": 1500.0,
        "daily_calorie_intake": 2200.0,
        "physique_rating": "Atlético",
        "abdominal_circumference": 82.0,
    }
    assert row.segmental_metrics == {
        "muscle_arm_left": 2.1,
        "fat_arm_right": 0.8,
        "muscle_trunk_center": 16.5,
    }
    assert preview.issues == []


def test_preview_parses_english_comma_csv_and_us_date():
    preview = preview_tanita_csv(
        b'Date,Weight,Body Fat %,Physique Rating\n03/14/2025,72.4,18.3,"Athletic"\n'
    )

    assert preview.rows[0].measured_at == datetime(2025, 3, 14)
    assert preview.rows[0].metrics == {
        "weight": 72.4,
        "body_fat_pct": 18.3,
        "physique_rating": "Athletic",
    }


def test_preview_accepts_segmental_measurements_without_standard_metrics():
    preview = preview_tanita_csv(
        b"Date;Left Arm Muscle\n2025-03-14;2.4\n"
    )

    assert preview.rows[0].metrics == {}
    assert preview.rows[0].segmental_metrics == {"muscle_arm_left": 2.4}


def test_preview_reports_invalid_rows_without_dropping_valid_measurements():
    preview = preview_tanita_csv(
        b"Fecha;Peso\n13/02/2025;75\nfecha incorrecta;70\n14/02/2025;dato\n"
    )

    assert [row.metrics["weight"] for row in preview.rows] == [75.0]
    assert [issue.row_number for issue in preview.issues] == [3, 4]
    assert "fecha" in preview.issues[0].message.lower()
    assert "no numérico" in preview.issues[1].message


def test_preview_marks_existing_and_in_file_duplicate_candidates_without_writing():
    measured_at = datetime(2025, 2, 13, 8, 30)
    existing = SimpleNamespace(id=44, measured_at=measured_at)
    preview = preview_tanita_csv(
        b"Fecha;Hora;Peso\n13/02/2025;08:30;70\n13/02/2025;08:30;71\n",
        existing_measurements=[existing],
    )

    assert len(preview.rows) == 2
    assert preview.duplicate_candidates[0].candidate_measurement_id == 44
    assert preview.duplicate_candidates[1].matched_row_number == 2
    assert preview.duplicate_candidates[0].row_number == 2
    assert preview.duplicate_candidates[1].row_number == 3


def test_preview_rejects_csv_without_a_date_column():
    with pytest.raises(ValueError, match="fecha reconocible"):
        preview_tanita_csv(b"Peso;Grasa corporal %\n70;20\n")


def test_preview_reports_csv_with_header_but_no_measurements():
    preview = preview_tanita_csv(b"Date;Weight\n")

    assert preview.rows == []
    assert preview.issues[0].row_number is None
    assert "no contiene filas" in preview.issues[0].message


def test_manual_schema_validates_metric_catalog_and_finite_values():
    measurement = TanitaMeasurementCreate(
        measured_at=datetime(2025, 2, 13),
        metrics={"weight": 70.5},
        segmental_metrics={"muscle_arm_left": "2.1"},
    )

    assert measurement.metrics == {"weight": 70.5}
    assert measurement.segmental_metrics == {"muscle_arm_left": 2.1}
    with pytest.raises(ValueError, match="no reconocidas"):
        TanitaMeasurementCreate(
            measured_at=datetime(2025, 2, 13), metrics={"unknown": 1}
        )
    with pytest.raises(ValueError, match="finito"):
        TanitaMeasurementCreate(
            measured_at=datetime(2025, 2, 13), metrics={"weight": float("inf")}
        )
    correction = TanitaMeasurementUpdate(
        metrics={},
        segmental_metrics={"muscle_arm_left": 2.1},
        correction_reason="Retirar valor mal transcrito",
    )
    assert correction.metrics == {}


def test_tanita_metrics_are_encrypted_in_database(db_session, test_clinic, test_patient, test_doctor):
    measurement = TanitaMeasurement(
        clinic_id=test_clinic.id,
        patient_id=test_patient.id,
        measured_at=datetime(2025, 2, 13, 8, 30),
        source="manual",
        metrics={"weight": 70.5},
        segmental_metrics={"muscle_arm_left": 2.1},
        created_by_id=test_doctor.id,
    )
    db_session.add(measurement)
    db_session.commit()

    stored_metrics, stored_segments = db_session.execute(
        text(
            "SELECT metrics, segmental_metrics FROM tanita_measurements WHERE id = :id"
        ),
        {"id": measurement.id},
    ).one()
    assert is_encrypted(stored_metrics)
    assert is_encrypted(stored_segments)
    db_session.expire_all()
    loaded = db_session.get(TanitaMeasurement, measurement.id)
    assert loaded.metrics == {"weight": 70.5}
    assert loaded.segmental_metrics == {"muscle_arm_left": 2.1}


def test_initial_schema_creates_and_drops_tanita_table():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "schema_v1_initial_schema.py"
    )
    spec = importlib.util.spec_from_file_location("initial_schema", migration_path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_sqlalchemy_engine("sqlite://")

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()
    assert "tanita_measurements" in inspect(engine).get_table_names()
    assert {
        column["name"] for column in inspect(engine).get_columns("tanita_measurements")
    } >= {"metrics", "segmental_metrics", "correction_reason", "source_row_number"}
    assert {
        index["name"]
        for index in inspect(engine).get_indexes("patient_invoices")
        if index["unique"]
    } >= {"uq_patient_invoices_clinic_number"}
    assert {
        index["name"]
        for index in inspect(engine).get_indexes("payments")
        if index["unique"]
    } >= {"uq_payments_consultation"}

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.downgrade()
    assert "tanita_measurements" not in inspect(engine).get_table_names()
    engine.dispose()


def test_tanita_api_creates_lists_and_corrects_manual_measurements(
    client, auth_headers, test_patient, db_session, test_doctor,
    active_data_processing_consent,
):
    base_url = f"/api/v1/doctor/patients/{test_patient.id}/tanita"
    created = client.post(
        base_url,
        headers=auth_headers,
        json={
            "measured_at": "2025-02-13T08:30:00",
            "metrics": {"weight": 70.5, "body_fat_pct": 20.2},
            "segmental_metrics": {"muscle_arm_left": 2.1},
        },
    )

    assert created.status_code == 201
    measurement = created.json()
    assert measurement["source"] == "manual"
    assert measurement["created_by_id"] == test_doctor.id
    assert measurement["metrics"]["weight"] == 70.5

    listed = client.get(base_url, headers=auth_headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [measurement["id"]]

    corrected = client.patch(
        f"{base_url}/{measurement['id']}",
        headers=auth_headers,
        json={
            "metrics": {"weight": 71.0, "body_fat_pct": 19.8},
            "correction_reason": "Corrección de transcripción",
        },
    )
    assert corrected.status_code == 200
    assert corrected.json()["metrics"]["weight"] == 71.0
    assert corrected.json()["corrected_by_id"] == test_doctor.id

    cleared_group = client.patch(
        f"{base_url}/{measurement['id']}",
        headers=auth_headers,
        json={
            "metrics": {},
            "correction_reason": "Retirar el grupo mal transcrito",
        },
    )
    assert cleared_group.status_code == 200
    assert cleared_group.json()["metrics"] == {}
    assert cleared_group.json()["segmental_metrics"] == {"muscle_arm_left": 2.1}

    empty_record = client.patch(
        f"{base_url}/{measurement['id']}",
        headers=auth_headers,
        json={
            "metrics": {},
            "segmental_metrics": {},
            "correction_reason": "Intento de vaciar la medición",
        },
    )
    assert empty_record.status_code == 422

    actions = {
        row.action
        for row in db_session.query(AuditLog)
        .filter(AuditLog.patient_id == test_patient.id)
        .all()
    }
    assert {
        "CREATE_TANITA_MEASUREMENT",
        "VIEW_TANITA_MEASUREMENTS",
        "CORRECT_TANITA_MEASUREMENT",
    }.issubset(actions)


def test_tanita_preview_does_not_persist_and_import_requires_duplicate_confirmation(
    client, auth_headers, test_patient, db_session, test_doctor,
    active_data_processing_consent,
):
    url = f"/api/v1/doctor/patients/{test_patient.id}/tanita"
    csv_file = (
        "DATAX.CSV",
        b"Fecha;Hora;Peso\n13/02/2025;08:30;70\n13/02/2025;08:30;71\n",
        "text/csv",
    )
    preview = client.post(f"{url}/preview", headers=auth_headers, files={"file": csv_file})

    assert preview.status_code == 200
    assert len(preview.json()["rows"]) == 2
    assert len(preview.json()["duplicate_candidates"]) == 1
    assert db_session.query(TanitaMeasurement).count() == 0

    blocked = client.post(f"{url}/import", headers=auth_headers, files={"file": csv_file})
    assert blocked.status_code == 409
    assert db_session.query(TanitaMeasurement).count() == 0

    imported = client.post(
        f"{url}/import",
        headers=auth_headers,
        files={"file": csv_file},
        params={"allow_duplicates": "true"},
    )
    assert imported.status_code == 201
    assert len(imported.json()["imported"]) == 2
    assert {row["source"] for row in imported.json()["imported"]} == {"csv"}
    assert {row["source_row_number"] for row in imported.json()["imported"]} == {
        2,
        3,
    }
    assert {row["created_by_id"] for row in imported.json()["imported"]} == {
        test_doctor.id
    }


def test_tanita_writes_require_active_data_processing_consent(
    client, auth_headers, test_patient, db_session
):
    response = client.post(
        f"/api/v1/doctor/patients/{test_patient.id}/tanita",
        headers=auth_headers,
        json={
            "measured_at": "2025-02-13T08:30:00",
            "metrics": {"weight": 70.5},
        },
    )

    assert response.status_code == 403
    assert db_session.query(TanitaMeasurement).filter(
        TanitaMeasurement.patient_id == test_patient.id
    ).count() == 0




def test_tanita_api_rejects_other_clinic_patients(client, auth_headers, db_session):
    other_clinic = Clinic(
        name="Other Clinic",
        slug="other-tanita-clinic",
        status="active",
    )
    db_session.add(other_clinic)
    db_session.flush()
    other_patient = Patient(
        full_name="Other Patient",
        email="other-tanita-patient@example.com",
        clinic_id=other_clinic.id,
    )
    db_session.add(other_patient)
    db_session.commit()

    response = client.get(
        f"/api/v1/doctor/patients/{other_patient.id}/tanita",
        headers=auth_headers,
    )

    assert response.status_code == 404


def test_tanita_api_does_not_allow_a_measurement_under_another_patient(
    client, auth_headers, test_patient, db_session, test_clinic, test_doctor
):
    measurement = TanitaMeasurement(
        clinic_id=test_clinic.id,
        patient_id=test_patient.id,
        measured_at=datetime(2025, 2, 13, 8, 30),
        source="manual",
        metrics={"weight": 70.5},
        segmental_metrics={},
        created_by_id=test_doctor.id,
    )
    other_patient = Patient(
        full_name="Another Patient",
        email="another-tanita-patient@example.com",
        clinic_id=test_clinic.id,
    )
    db_session.add_all([measurement, other_patient])
    db_session.commit()

    response = client.patch(
        f"/api/v1/doctor/patients/{other_patient.id}/tanita/{measurement.id}",
        headers=auth_headers,
        json={
            "metrics": {"weight": 71.0},
            "correction_reason": "Corrección",
        },
    )

    assert response.status_code == 404


def test_tanita_api_requires_clinical_permissions(
    client, test_clinic, test_patient
):
    from app.features.identity.dependencies import get_current_user
    from app.main import app

    reception_user = SimpleNamespace(
        id=987,
        email="reception@example.com",
        role="reception",
        is_superuser=False,
        is_medical_professional=False,
        clinic_id=test_clinic.id,
        clinic=test_clinic,
    )
    previous_override = app.dependency_overrides.get(get_current_user)
    app.dependency_overrides[get_current_user] = lambda: reception_user
    try:
        read_response = client.get(
            f"/api/v1/doctor/patients/{test_patient.id}/tanita"
        )
        write_response = client.post(
            f"/api/v1/doctor/patients/{test_patient.id}/tanita",
            json={
                "measured_at": "2025-02-13T08:30:00",
                "metrics": {"weight": 70.5},
            },
        )
        pdf_response = client.get(
            f"/api/v1/doctor/patients/{test_patient.id}/tanita/1/pdf"
        )
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_current_user, None)
        else:
            app.dependency_overrides[get_current_user] = previous_override

    assert read_response.status_code == 403
    assert write_response.status_code == 403
    assert pdf_response.status_code == 403


def test_official_tanita_report_escapes_patient_and_metric_content(monkeypatch):
    rendered = {}
    pdf_bytes = b"%PDF-1.4 mock\n%%EOF"

    def fake_render_pdf(html, language="es"):
        rendered["html"] = html
        return pdf_bytes

    monkeypatch.setattr(tanita_reports, "render_pdf", fake_render_pdf)
    measurement = SimpleNamespace(
        metrics={"weight": 70.5, "physique_rating": "<script>alert(1)</script>"},
        segmental_metrics={"muscle_arm_left": 2.1},
        source="csv",
        source_row_number=4,
        measured_at=datetime(2025, 2, 13, 8, 30),
        created_at=datetime(2025, 2, 13, 8, 35),
        created_by_id=12,
        created_by=SimpleNamespace(full_name="<Author>"),
        corrected_at=datetime(2025, 2, 14, 8, 35),
        corrected_by_id=13,
        corrected_by=SimpleNamespace(full_name="<Reviewer>"),
    )
    patient = SimpleNamespace(
        id=14,
        full_name="<Patient>",
        email="patient@example.test",
        phone="+34000000000",
    )
    clinic = SimpleNamespace(
        name="<Clinic>",
        legal_name=None,
        address="Calle 1",
        phone="+34910000000",
        email="clinic@example.test",
        primary_color="#1e40af",
    )

    result = tanita_reports.render_tanita_measurement_pdf(measurement, patient, clinic)

    assert result == pdf_bytes
    assert "&lt;Clinic&gt;" in rendered["html"]
    assert "&lt;Patient&gt;" in rendered["html"]
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered["html"]
    assert "&lt;Author&gt;" in rendered["html"]
    assert "70,5" in rendered["html"]
    assert "Corrección" in rendered["html"]
    assert "<script>alert(1)</script>" not in rendered["html"]


def test_tanita_trend_report_renders_only_selected_numeric_series(monkeypatch):
    rendered = {}
    pdf_bytes = b"%PDF-1.4 mock\n%%EOF"

    def fake_render_pdf(html, language="es"):
        rendered["html"] = html
        return pdf_bytes

    monkeypatch.setattr(tanita_reports, "render_pdf", fake_render_pdf)
    measurements = [
        SimpleNamespace(
            measured_at=datetime(2025, 2, 13),
            metrics={"weight": 80.0, "physique_rating": "Atlético"},
            segmental_metrics={},
        ),
        SimpleNamespace(
            measured_at=datetime(2025, 3, 13),
            metrics={"weight": 78.5, "physique_rating": "Activo"},
            segmental_metrics={},
        ),
    ]
    patient = SimpleNamespace(
        id=14,
        full_name="Paciente",
        email="patient@example.test",
        phone=None,
    )
    clinic = SimpleNamespace(
        name="Clínica",
        legal_name=None,
        address=None,
        phone=None,
        email=None,
        primary_color=None,
    )

    result = tanita_reports.render_tanita_trend_pdf(
        measurements, patient, clinic, ["weight"]
    )

    assert result == pdf_bytes
    assert rendered["html"].count("<polyline") == 1
    assert "Evolución de Peso" in rendered["html"]
    assert "80" in rendered["html"]
    assert "78,5" in rendered["html"]
    assert "Atlético" not in rendered["html"]
    with pytest.raises(ValueError, match="no reconocida"):
        tanita_reports.render_tanita_trend_pdf(
            measurements, patient, clinic, ["not_a_metric"]
        )


def test_tanita_pdf_endpoints_download_without_persisting_documents(
    client,
    auth_headers,
    test_clinic,
    test_patient,
    test_doctor,
    db_session,
    monkeypatch,
):
    pdf_bytes = b"%PDF-1.4 mock\n%%EOF"
    measurement = TanitaMeasurement(
        clinic_id=test_clinic.id,
        patient_id=test_patient.id,
        measured_at=datetime(2025, 2, 13, 8, 30),
        source="manual",
        metrics={"weight": 70.5},
        segmental_metrics={},
        created_by_id=test_doctor.id,
    )
    db_session.add(measurement)
    db_session.commit()
    documents_before = db_session.query(ClinicalDocument).count()
    trend_request = {}

    monkeypatch.setattr(
        tanita_api,
        "render_tanita_measurement_pdf",
        lambda *args: pdf_bytes,
    )

    def fake_trend_pdf(rows, patient, clinic, metric_keys):
        trend_request["measurement_ids"] = [row.id for row in rows]
        trend_request["metric_keys"] = metric_keys
        return pdf_bytes

    monkeypatch.setattr(tanita_api, "render_tanita_trend_pdf", fake_trend_pdf)
    official = client.get(
        f"/api/v1/doctor/patients/{test_patient.id}/tanita/{measurement.id}/pdf",
        headers=auth_headers,
    )
    trend = client.get(
        f"/api/v1/doctor/patients/{test_patient.id}/tanita/reports/trend.pdf",
        headers=auth_headers,
        params=[("metrics", "weight")],
    )

    assert official.status_code == 200
    assert official.headers["content-type"] == "application/pdf"
    assert "tanita_ficha_" in official.headers["content-disposition"]
    assert official.content.startswith(b"%PDF-1.4")
    assert trend.status_code == 200
    assert trend.headers["content-type"] == "application/pdf"
    assert "tanita_evolucion_" in trend.headers["content-disposition"]
    assert trend.content.startswith(b"%PDF-1.4")
    assert trend_request["measurement_ids"] == [measurement.id]
    assert trend_request["metric_keys"] == ["weight"]
    assert db_session.query(ClinicalDocument).count() == documents_before