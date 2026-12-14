from sqlalchemy import text

from app.schemas.dental import DentalChartUpdate, TreatmentPlanItemCreate, VALID_TEETH


def _dental_clinic(clinic):
    clinic.clinic_type = "dental"
    clinic.enabled_modules = [
        "agenda_by_chair", "odontogram", "periodontogram", "dental_treatment_plans",
        "installment_billing", "digital_consents", "multi_site",
    ]


def test_fdi_catalog_and_surface_schema_validate_supported_teeth_and_faces():
    assert 11 in VALID_TEETH and 48 in VALID_TEETH
    assert 51 in VALID_TEETH and 85 in VALID_TEETH
    payload = DentalChartUpdate.model_validate({
        "odontogram": {"11": {"vestibular": {"finding": "caries", "planned": True}}},
        "periodontogram": {"85": {"mesiobuccal": {"pocket_depth_mm": 4, "bleeding": True}}},
    })
    assert payload.odontogram["11"]["vestibular"].finding.value == "caries"


def test_dental_chart_rejects_non_fdi_tooth_and_unknown_surface():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        DentalChartUpdate.model_validate({"odontogram": {"49": {"vestibular": {"finding": "caries"}}}})
    with pytest.raises(ValidationError):
        DentalChartUpdate.model_validate({"odontogram": {"11": {"root": {"finding": "caries"}}}})


def test_treatment_item_schema_validates_tooth_and_surface_pairing():
    import pytest
    from pydantic import ValidationError

    valid = TreatmentPlanItemCreate(phase_id=1, catalog_item_id=1, tooth_number=11, surface="mesial")
    assert valid.tooth_number == 11
    with pytest.raises(ValidationError):
        TreatmentPlanItemCreate(phase_id=1, catalog_item_id=1, tooth_number=49)
    with pytest.raises(ValidationError):
        TreatmentPlanItemCreate(phase_id=1, catalog_item_id=1, surface="mesial")


def test_dental_chart_is_encrypted_versioned_and_tenant_scoped(
    client, db_session, test_clinic, test_patient, doctor_access_token
):
    _dental_clinic(test_clinic)
    db_session.commit()
    headers = {"Authorization": f"Bearer {doctor_access_token}"}
    response = client.put(
        f"/api/v1/dental/patients/{test_patient.id}/chart",
        headers=headers,
        json={
            "odontogram": {"11": {"vestibular": {"finding": "caries", "planned": True}}},
            "periodontogram": {"11": {"buccal": {"pocket_depth_mm": 4, "bleeding": True}}},
            "note": "Revisión de prueba",
        },
    )
    assert response.status_code == 201, response.text
    revision = db_session.execute(text(
        "SELECT odontogram, periodontogram, note FROM dental_chart_revisions WHERE patient_id = :patient_id"
    ), {"patient_id": test_patient.id}).one()
    assert "caries" not in revision.odontogram
    assert "pocket_depth_mm" not in revision.periodontogram
    assert "Revisión de prueba" not in revision.note

    read_response = client.get(
        f"/api/v1/dental/patients/{test_patient.id}/chart", headers=headers
    )
    assert read_response.status_code == 200
    assert read_response.json()["current"]["odontogram"]["11"]["vestibular"]["finding"] == "caries"


def test_dental_chart_hides_other_tenants_and_disabled_modules(
    client, db_session, test_clinic, test_patient, doctor_access_token
):
    from app.models.clinic import Clinic
    from app.models.user import Patient

    _dental_clinic(test_clinic)
    other_clinic = Clinic(name="Other clinic", slug="other-clinic", clinic_type="dental", enabled_modules=["odontogram"])
    db_session.add(other_clinic)
    db_session.flush()
    other_patient = Patient(full_name="Otra persona", email="other@example.test", clinic_id=other_clinic.id)
    db_session.add(other_patient)
    db_session.commit()
    headers = {"Authorization": f"Bearer {doctor_access_token}"}

    cross_tenant = client.get(
        f"/api/v1/dental/patients/{other_patient.id}/chart", headers=headers
    )
    assert cross_tenant.status_code == 404

    test_clinic.enabled_modules = []
    db_session.commit()
    disabled = client.get(
        f"/api/v1/dental/patients/{test_patient.id}/chart", headers=headers
    )
    assert disabled.status_code == 404


def test_dental_router_registered_with_module_protected_paths():
    from fastapi import FastAPI

    from app.features.api_registry import dental_router

    app = FastAPI()
    app.include_router(dental_router)
    paths = set(app.openapi()["paths"])
    assert "/dental/patients/{patient_id}/chart" in paths
    assert "/dental/patients/{patient_id}/plans/from-chart" in paths
    assert "/dental/installments/{installment_id}/pay" in paths


def test_commercial_demo_seed_creates_vertical_specific_dental_examples(
    db_session, test_clinic, test_doctor
):
    from app.models.consultation import Consultation
    from app.models.dental import DentalChartRevision, DentalChair, DentalTreatmentCatalog, DentalTreatmentPlan
    from app.services.commercial_seed import _seed_dental_demo
    from datetime import datetime

    _dental_clinic(test_clinic)
    db_session.commit()
    now = datetime.utcnow()
    result = _seed_dental_demo(db_session, test_clinic, test_doctor, now, now.replace(hour=0, minute=0, second=0, microsecond=0))

    assert result["vertical"] == "dental"
    assert result["patients"] == 5
    assert db_session.query(Consultation).filter(Consultation.clinic_id == test_clinic.id).count() == 5
    assert db_session.query(DentalChair).filter(DentalChair.clinic_id == test_clinic.id).count() == 2
    assert db_session.query(DentalTreatmentCatalog).filter(DentalTreatmentCatalog.clinic_id == test_clinic.id).count() >= 5
    assert db_session.query(DentalChartRevision).filter(DentalChartRevision.clinic_id == test_clinic.id).count() == 1
    assert db_session.query(DentalTreatmentPlan).filter(DentalTreatmentPlan.clinic_id == test_clinic.id).count() == 1