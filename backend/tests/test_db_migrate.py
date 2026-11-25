from types import SimpleNamespace

from app.db.migrate import ensure_columns


class _Connection:
    def __init__(self, statements):
        self.statements = statements

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execution_options(self, **_kwargs):
        return self

    def execute(self, statement):
        self.statements.append(str(statement))


class _Engine:
    dialect = SimpleNamespace(name="postgresql")

    def __init__(self):
        self.statements = []

    def connect(self):
        return _Connection(self.statements)

    def begin(self):
        return _Connection(self.statements)


def test_startup_migration_adds_is_demo_to_existing_users_table():
    engine = _Engine()

    ensure_columns(engine)

    assert "ALTER TABLE users ADD COLUMN IF NOT EXISTS is_demo BOOLEAN DEFAULT FALSE" in engine.statements
    assert "ALTER TABLE clinics ADD COLUMN IF NOT EXISTS read_only_until TIMESTAMP" in engine.statements