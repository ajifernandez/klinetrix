import importlib.util
from pathlib import Path
from decimal import Decimal

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text

from app.core.addon_catalog import BLOCKED_ADDON_CODES
from app.core.permissions import clinic_has_addon
from app.models.addon import Addon, ClinicAddon
from tests.test_clinic_ops import H, make_consultation, mk_user, world  # noqa: F401


def test_retired_feature_routes_are_not_registered(client, world):
    consultation = make_consultation(world)
    patient_id = world["pat_a"].id
    headers = H(world["doc_a"])

    assert client.get("/api/v1/calendar-sync/ical-link", headers=headers).status_code == 404
    assert client.get(f"/api/v1/labs/patient/{patient_id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/imaging/patient/{patient_id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/waiting-room/patient/{consultation.id}", headers=headers).status_code == 404


def test_retired_codes_are_hidden_and_cannot_be_recreated_or_enabled(client, world):
    db = world["db"]
    admin = mk_user(db, "retired-addons-admin@example.test", "superuser", None, is_superuser=True)
    for code in BLOCKED_ADDON_CODES:
        db.add(Addon(code=code, name=code, monthly_price=Decimal("0"), is_active=False, released=False))
        db.add(ClinicAddon(clinic_id=world["a"].id, addon_code=code, enabled=True))
    db.commit()

    catalog = client.get("/api/v1/platform/addons", headers=H(admin))
    assert catalog.status_code == 200, catalog.text
    assert not (BLOCKED_ADDON_CODES & {item["code"] for item in catalog.json()})
    assert all(not clinic_has_addon(db, world["a"].id, code) for code in BLOCKED_ADDON_CODES)

    for code in BLOCKED_ADDON_CODES:
        created = client.post(
            "/api/v1/platform/addons",
            headers=H(admin),
            json={"code": code, "name": "Should remain retired", "monthly_price": 0},
        )
        assert created.status_code == 400
        enabled = client.put(
            f"/api/v1/platform/clinics/{world['a'].id}/addons/{code}",
            headers=H(admin),
            json={"enabled": True},
        )
        assert enabled.status_code == 404


def test_retirement_migration_removes_catalog_assignments_and_ical_secrets_but_keeps_usage_history():
    migration_path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "remove_retired_addons.py"
    spec = importlib.util.spec_from_file_location("remove_retired_addons", migration_path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    connection = engine.connect()
    transaction = connection.begin()
    try:
        connection.execute(text("CREATE TABLE addons (code VARCHAR PRIMARY KEY)"))
        connection.execute(text("CREATE TABLE clinic_addons (addon_code VARCHAR NOT NULL)"))
        connection.execute(text("CREATE TABLE addon_usage (addon_code VARCHAR NOT NULL)"))
        connection.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, ical_token VARCHAR)"))
        connection.execute(text("CREATE INDEX ix_users_ical_token ON users (ical_token)"))
        connection.execute(text("CREATE TABLE clinic_memberships (id INTEGER PRIMARY KEY, ical_token VARCHAR)"))
        connection.execute(text("CREATE INDEX ix_clinic_memberships_ical_token ON clinic_memberships (ical_token)"))
        for code in BLOCKED_ADDON_CODES:
            connection.execute(text("INSERT INTO addons (code) VALUES (:code)"), {"code": code})
            connection.execute(text("INSERT INTO clinic_addons (addon_code) VALUES (:code)"), {"code": code})
            connection.execute(text("INSERT INTO addon_usage (addon_code) VALUES (:code)"), {"code": code})

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        assert connection.execute(text("SELECT COUNT(*) FROM addons")).scalar_one() == 0
        assert connection.execute(text("SELECT COUNT(*) FROM clinic_addons")).scalar_one() == 0
        assert connection.execute(text("SELECT COUNT(*) FROM addon_usage")).scalar_one() == len(BLOCKED_ADDON_CODES)
        assert "ical_token" not in {column["name"] for column in inspect(connection).get_columns("users")}
        assert "ical_token" not in {column["name"] for column in inspect(connection).get_columns("clinic_memberships")}
    finally:
        transaction.rollback()
        connection.close()
        engine.dispose()