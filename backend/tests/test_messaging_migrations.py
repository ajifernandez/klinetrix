import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text


MIGRATION_DIR = Path(__file__).resolve().parents[1] / "alembic" / "versions"


def _load_migration(filename: str):
    migration_path = MIGRATION_DIR / filename
    spec = importlib.util.spec_from_file_location(
        filename.removesuffix(".py"), migration_path
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_migration(engine, migration, operation: str) -> None:
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            getattr(migration, operation)()


def test_initial_schema_includes_event_tables_without_cross_domain_foreign_keys():
    engine = create_engine("sqlite:///:memory:")
    baseline = _load_migration("schema_v1_initial_schema.py")
    _run_migration(engine, baseline, "upgrade")

    inspector = inspect(engine)
    assert {
        "outbox_events",
        "notification_deliveries",
        "processed_domain_events",
    }.issubset(set(inspector.get_table_names()))
    assert inspector.get_foreign_keys("outbox_events") == []
    assert inspector.get_foreign_keys("notification_deliveries") == []
    assert {"notification_group_id"}.issubset(
        {column["name"] for column in inspector.get_columns("whatsapp_broadcasts")}
    )
    assert {
        "notification_delivery_id",
        "source_event_id",
    }.issubset(
        {
            column["name"]
            for column in inspector.get_columns("whatsapp_message_jobs")
        }
    )
    assert {
        "email_reminder_24h_queued_at",
        "reminder_24h_queued_at",
        "reminder_1h_queued_at",
        "whatsapp_last_queued_at",
    }.issubset(
        {column["name"] for column in inspector.get_columns("consultations")}
    )
    assert {
        "ix_outbox_events_pending",
        "ix_outbox_events_published_at",
    }.issubset({index["name"] for index in inspector.get_indexes("outbox_events")})
    assert {
        "ix_notification_deliveries_due",
        "ix_notification_deliveries_tenant_created",
        "ix_notification_deliveries_group_id",
    }.issubset(
        {
            index["name"]
            for index in inspector.get_indexes("notification_deliveries")
        }
    )
    assert inspector.get_foreign_keys("whatsapp_message_jobs") == []
    assert inspector.get_foreign_keys("whatsapp_broadcasts") == []
    assert inspector.get_foreign_keys("whatsapp_clinic_accounts") == []
    _run_migration(engine, baseline, "downgrade")
    assert "notification_deliveries" not in inspect(engine).get_table_names()
    assert "outbox_events" not in inspect(engine).get_table_names()
    assert "processed_domain_events" not in inspect(engine).get_table_names()
    engine.dispose()