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


def test_event_migrations_are_repeatable_and_create_tables_without_foreign_keys():
    engine = create_engine("sqlite:///:memory:")
    outbox_migration = _load_migration("add_event_outbox.py")
    delivery_migration = _load_migration("add_notification_deliveries.py")
    correlation_migration = _load_migration("add_notification_correlation_ids.py")

    with engine.begin() as connection:
        connection.execute(
            text("CREATE TABLE whatsapp_broadcasts (id INTEGER PRIMARY KEY)")
        )
        connection.execute(
            text("CREATE TABLE whatsapp_message_jobs (id INTEGER PRIMARY KEY)")
        )
        connection.execute(text("INSERT INTO whatsapp_broadcasts (id) VALUES (17)"))
        connection.execute(text("INSERT INTO whatsapp_message_jobs (id) VALUES (23)"))

    for migration in (outbox_migration, delivery_migration, correlation_migration):
        _run_migration(engine, migration, "upgrade")
        _run_migration(engine, migration, "upgrade")

    inspector = inspect(engine)
    assert {"outbox_events", "notification_deliveries"}.issubset(
        set(inspector.get_table_names())
    )
    assert inspector.get_foreign_keys("outbox_events") == []
    assert inspector.get_foreign_keys("notification_deliveries") == []
    assert {
        "notification_group_id"
    }.issubset(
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
    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT id FROM whatsapp_broadcasts")
        ).scalar_one() == 17
        assert connection.execute(
            text("SELECT id FROM whatsapp_message_jobs")
        ).scalar_one() == 23

    _run_migration(engine, correlation_migration, "downgrade")

    _run_migration(engine, delivery_migration, "downgrade")
    _run_migration(engine, outbox_migration, "downgrade")
    assert "notification_deliveries" not in inspect(engine).get_table_names()
    assert "outbox_events" not in inspect(engine).get_table_names()
    engine.dispose()