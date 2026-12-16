import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import (
    Column,
    Integer,
    JSON,
    MetaData,
    String,
    Table,
    create_engine,
    insert,
    select,
)

from app.core.clinic_config import (
    ALL_MODULES,
    CLINIC_PROFILES,
    CLINIC_TYPES,
    DEFAULT_MODULES_BY_CLINIC_TYPE,
    MODULE_CATALOG,
    ClinicType,
    default_modules_for,
    default_modules_for_specialties,
    normalize_clinic_specialties,
    normalize_module_overrides,
    resolve_modules,
)
from app.models.clinic import Clinic
from tests.test_clinic_ops import H, world  # noqa: F401


def test_vertical_catalog_covers_all_supported_profiles():
    assert set(CLINIC_TYPES) == {clinic_type.value for clinic_type in ClinicType}
    assert set(DEFAULT_MODULES_BY_CLINIC_TYPE) == set(CLINIC_TYPES)
    assert default_modules_for(ClinicType.GENERAL_MEDICINE) == [
        "agenda_by_practitioner", "clinical_notes", "standard_billing",
        "whatsapp_reminders", "digital_consents", "multi_site",
    ]
    assert "prescriptions" not in ALL_MODULES
    assert MODULE_CATALOG["prescriptions"]["availability"] == "retired"
    assert "recetas" not in CLINIC_PROFILES["general_medicine"]["description"].lower()
    assert default_modules_for("dental") == [
        "agenda_by_chair", "odontogram", "periodontogram", "dental_treatment_plans",
        "installment_billing", "whatsapp_reminders", "digital_consents", "multi_site",
    ]
    assert len(CLINIC_TYPES) == 14
    assert CLINIC_PROFILES["nutrition"]["availability"] == "available"
    assert {"nutrition_followup", "tanita_measurements"}.issubset(
        default_modules_for("nutrition")
    )
    assert CLINIC_PROFILES["audiology"]["availability"] == "available"
    assert "audiology_assessments" in default_modules_for("audiology")
    assert CLINIC_PROFILES["ambulatory_diagnostics"]["availability"] == "available"
    assert "diagnostic_workflow" in default_modules_for("ambulatory_diagnostics")
    assert MODULE_CATALOG["external_diagnostic_integrations"]["availability"] == "planned"
    assert all(
        CLINIC_PROFILES[profile]["availability"] == "available"
        and "therapy_management" in default_modules_for(profile)
        for profile in ("speech_therapy", "occupational_therapy", "chiropractic")
    )


def test_new_clinic_model_defaults_to_existing_medical_profile(db_session):
    clinic = Clinic(name="Legacy behavior", slug="legacy-behavior")
    db_session.add(clinic)
    db_session.commit()
    db_session.refresh(clinic)
    assert clinic.clinic_type == "general_medicine"
    assert clinic.enabled_modules == default_modules_for("general_medicine")
    assert clinic.clinic_specialties == ["general_medicine"]
    assert clinic.module_overrides == {"enabled": [], "disabled": []}


def test_new_vertical_clinic_gets_its_own_modules_when_created_directly(db_session):
    clinic = Clinic(name="Dental direct", slug="dental-direct", clinic_type="dental")
    db_session.add(clinic)
    db_session.commit()
    db_session.refresh(clinic)
    assert clinic.enabled_modules == default_modules_for("dental")
    assert clinic.clinic_specialties == ["dental"]


def test_directly_created_combined_clinic_gets_union_of_profile_modules(db_session):
    clinic = Clinic(
        name="Mixed direct",
        slug="mixed-direct",
        clinic_type="polyclinic",
        clinic_specialties=["general_medicine", "dental"],
    )
    db_session.add(clinic)
    db_session.commit()
    db_session.refresh(clinic)

    assert set(clinic.enabled_modules) == set(
        default_modules_for("general_medicine") + default_modules_for("dental")
    )


def test_combined_profiles_resolve_the_union_without_duplicate_modules():
    resolved = default_modules_for_specialties(["general_medicine", "dental"])

    assert resolved == list(dict.fromkeys(
        default_modules_for("general_medicine") + default_modules_for("dental")
    ))
    assert resolved.count("whatsapp_reminders") == 1


def test_module_overrides_apply_enable_and_disable_sets():
    overrides = {"enabled": ["odontogram"], "disabled": ["clinical_notes"]}

    assert resolve_modules(["general_medicine"], overrides) == [
        module for module in default_modules_for("general_medicine") if module != "clinical_notes"
    ] + ["odontogram"]
    assert normalize_module_overrides(overrides) == overrides


def test_invalid_profile_and_module_overrides_are_rejected():
    try:
        normalize_clinic_specialties(["general_medicine", "unknown"])
    except ValueError as exc:
        assert "desconocidas" in str(exc)
    else:
        raise AssertionError("Unknown profile was accepted")

    try:
        normalize_module_overrides({"enabled": ["not_a_module"]})
    except ValueError as exc:
        assert "desconocidos" in str(exc)
    else:
        raise AssertionError("Unknown module was accepted")

    assert ALL_MODULES


def test_clinic_settings_api_saves_available_profiles_and_rejects_planned_module(client, world):
    response = client.patch(
        "/api/v1/clinic/config",
        headers=H(world["owner_a"]),
        json={
            "clinic_type": "polyclinic",
            "clinic_specialties": ["general_medicine", "dental"],
        },
    )

    assert response.status_code == 200, response.text
    config = response.json()
    assert config["clinic_type"] == "polyclinic"
    assert config["clinic_specialties"] == ["general_medicine", "dental"]
    assert set(config["enabled_modules"]) == set(
        default_modules_for("general_medicine") + default_modules_for("dental")
    )
    assert config["module_overrides"] == {"enabled": [], "disabled": []}
    assert config["module_catalog"]["prescriptions"]["availability"] == "retired"
    assert "prescriptions" not in config["available_modules"]

    response = client.patch(
        "/api/v1/clinic/config",
        headers=H(world["owner_a"]),
        json={"clinic_specialties": ["nutrition"]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["clinic_specialties"] == ["nutrition"]

    response = client.patch(
        "/api/v1/clinic/config",
        headers=H(world["owner_a"]),
        json={
            "module_overrides": {
                "enabled": ["external_diagnostic_integrations"],
                "disabled": [],
            }
        },
    )
    assert response.status_code == 422

    response = client.patch(
        "/api/v1/clinic/config",
        headers=H(world["owner_a"]),
        json={"module_overrides": {"enabled": ["prescriptions"], "disabled": []}},
    )
    assert response.status_code == 422


def test_migration_removes_retired_prescriptions_module_without_deleting_history():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "retire_prescriptions_module.py"
    )
    spec = importlib.util.spec_from_file_location("retire_prescriptions_module", migration_path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    metadata = MetaData()
    clinics = Table(
        "clinics",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("enabled_modules", JSON, nullable=False),
        Column("module_overrides", JSON, nullable=False),
    )
    prescriptions = Table(
        "prescriptions",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("clinic_id", Integer, nullable=False),
    )
    metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(
            insert(clinics),
            [
                {
                    "id": 1,
                    "enabled_modules": ["clinical_notes", "prescriptions"],
                    "module_overrides": {"enabled": ["prescriptions"], "disabled": []},
                },
                {
                    "id": 2,
                    "enabled_modules": ["clinical_notes"],
                    "module_overrides": {"enabled": [], "disabled": ["prescriptions"]},
                },
            ],
        )
        connection.execute(insert(prescriptions), {"id": 91, "clinic_id": 1})
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()

        clinic_rows = connection.execute(select(clinics).order_by(clinics.c.id)).mappings().all()
        history_count = connection.execute(select(prescriptions.c.id)).all()

    for row in clinic_rows:
        assert "prescriptions" not in row["enabled_modules"]
        assert "prescriptions" not in row["module_overrides"]["enabled"]
        assert "prescriptions" not in row["module_overrides"]["disabled"]
    assert len(history_count) == 1


def test_migration_preserves_existing_effective_modules_and_leaves_polyclinic_unmapped():
    migration_path = (
        Path(__file__).parents[1]
        / "alembic"
        / "versions"
        / "add_clinic_specialties_and_module_overrides.py"
    )
    spec = importlib.util.spec_from_file_location(
        "clinic_specialty_migration", migration_path
    )
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite://")
    metadata = MetaData()
    clinics = Table(
        "clinics",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("clinic_type", String(32), nullable=False),
        Column("enabled_modules", JSON, nullable=False),
    )
    metadata.create_all(engine)
    general_modules = default_modules_for("general_medicine")
    dental_modules = ["agenda_by_chair", "standard_billing", "whatsapp_reminders"]
    polyclinic_modules = ["agenda_by_practitioner", "whatsapp_reminders"]
    with engine.begin() as connection:
        connection.execute(
            insert(clinics),
            [
                {"id": 1, "clinic_type": "general_medicine", "enabled_modules": general_modules},
                {"id": 2, "clinic_type": "dental", "enabled_modules": dental_modules},
                {"id": 3, "clinic_type": "polyclinic", "enabled_modules": polyclinic_modules},
            ],
        )
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()

        migrated_clinics = Table(
            "clinics", MetaData(), autoload_with=connection
        )
        rows = connection.execute(
            select(migrated_clinics).order_by(migrated_clinics.c.id)
        ).mappings().all()

    assert rows[0]["clinic_specialties"] == ["general_medicine"]
    assert resolve_modules(
        rows[0]["clinic_specialties"], rows[0]["module_overrides"], "general_medicine"
    ) == general_modules
    assert rows[1]["clinic_specialties"] == ["dental"]
    assert set(
        resolve_modules(
            rows[1]["clinic_specialties"], rows[1]["module_overrides"], "dental"
        )
    ) == set(dental_modules)
    assert rows[2]["clinic_specialties"] == []
    assert resolve_modules(
        rows[2]["clinic_specialties"], rows[2]["module_overrides"], "polyclinic"
    ) == polyclinic_modules