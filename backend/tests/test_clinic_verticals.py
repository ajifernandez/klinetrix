from app.core.clinic_config import (
    CLINIC_TYPES,
    DEFAULT_MODULES_BY_CLINIC_TYPE,
    ClinicType,
    default_modules_for,
)
from app.models.clinic import Clinic


def test_vertical_catalog_covers_all_supported_profiles():
    assert set(CLINIC_TYPES) == {clinic_type.value for clinic_type in ClinicType}
    assert set(DEFAULT_MODULES_BY_CLINIC_TYPE) == set(CLINIC_TYPES)
    assert default_modules_for(ClinicType.GENERAL_MEDICINE) == [
        "agenda_by_practitioner", "clinical_notes", "prescriptions", "standard_billing",
        "whatsapp_reminders", "digital_consents", "multi_site",
    ]
    assert default_modules_for("dental") == [
        "agenda_by_chair", "odontogram", "periodontogram", "dental_treatment_plans",
        "installment_billing", "whatsapp_reminders", "digital_consents", "multi_site",
    ]
    assert len(CLINIC_TYPES) == 8


def test_new_clinic_model_defaults_to_existing_medical_profile(db_session):
    clinic = Clinic(name="Legacy behavior", slug="legacy-behavior")
    db_session.add(clinic)
    db_session.commit()
    db_session.refresh(clinic)
    assert clinic.clinic_type == "general_medicine"
    assert clinic.enabled_modules == default_modules_for("general_medicine")


def test_new_vertical_clinic_gets_its_own_modules_when_created_directly(db_session):
    clinic = Clinic(name="Dental direct", slug="dental-direct", clinic_type="dental")
    db_session.add(clinic)
    db_session.commit()
    db_session.refresh(clinic)
    assert clinic.enabled_modules == default_modules_for("dental")