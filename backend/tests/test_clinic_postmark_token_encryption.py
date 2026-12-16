import importlib.util
from pathlib import Path

from sqlalchemy import create_engine, text

from app.core.encrypted_type import EncryptedString, is_encrypted
from app.core.security import encrypt_data


def test_migration_encrypts_existing_postmark_tokens_and_keeps_encrypted_values():
    migration_path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "encrypt_clinic_postmark_tokens.py"
    spec = importlib.util.spec_from_file_location("encrypt_clinic_postmark_tokens", migration_path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = create_engine("sqlite://")
    connection = engine.connect()
    transaction = connection.begin()
    original = "plain-postmark-server-token"
    already_encrypted = encrypt_data("already-encrypted-token")
    try:
        connection.execute(text("CREATE TABLE clinics (id INTEGER PRIMARY KEY, postmark_server_token VARCHAR)"))
        connection.execute(
            text("INSERT INTO clinics VALUES (1, :token), (2, :token2), (3, NULL)"),
            {"token": original, "token2": already_encrypted},
        )
        from alembic.migration import MigrationContext
        from alembic.operations import Operations

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        stored = dict(
            connection.execute(
                text("SELECT id, postmark_server_token FROM clinics WHERE postmark_server_token IS NOT NULL")
            ).all()
        )
        assert stored[1] != original
        assert is_encrypted(stored[1])
        assert EncryptedString().process_result_value(stored[1], connection.dialect) == original
        assert stored[2] == already_encrypted
        assert EncryptedString().process_result_value(stored[2], connection.dialect) == "already-encrypted-token"
    finally:
        transaction.rollback()
        connection.close()
        engine.dispose()