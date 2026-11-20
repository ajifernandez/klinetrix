"""Idempotent startup migrations.

AUTO_CREATE_TABLES only creates *missing tables*; it never adds columns to existing ones.
New columns on pre-existing tables are listed here and added with
`ADD COLUMN IF NOT EXISTS` (PostgreSQL). Fresh databases (and SQLite in tests) already
get every column from create_all(), so this is a no-op there.
"""
from sqlalchemy import text

# (table, column, DDL type [+ default])
NEW_COLUMNS = [
    ("clinics", "slug", "VARCHAR"),
    ("clinics", "legal_name", "VARCHAR"),
    ("clinics", "tax_id", "VARCHAR"),
    ("clinics", "address", "VARCHAR"),
    ("clinics", "phone", "VARCHAR"),
    ("clinics", "email", "VARCHAR"),
    ("clinics", "invoice_prefix", "VARCHAR DEFAULT 'F'"),
    ("clinics", "default_tax_pct", "NUMERIC(5,2) DEFAULT 0"),
    ("users", "commission_pct", "NUMERIC(5,2)"),  # NULL = not set yet; demo seed fills it once
    ("patients", "tax_id", "VARCHAR"),
    ("patients", "address", "VARCHAR"),
    ("patients", "email_hash", "VARCHAR(64)"),
    ("consultations", "service_id", "INTEGER"),
    ("consultations", "price", "NUMERIC(10,2)"),
    ("consultations", "reminder_24h_sent_at", "TIMESTAMP"),
    ("consultations", "reminder_1h_sent_at", "TIMESTAMP"),
    ("payments", "method", "VARCHAR DEFAULT 'card'"),
    ("insurances", "provider_id", "INTEGER"),
    ("plans", "included_users", "INTEGER DEFAULT 10"),
    ("plans", "excess_user_price", "NUMERIC(10,2) DEFAULT 0"),
    ("invoices", "excess_users", "INTEGER DEFAULT 0"),
    ("invoices", "addons_charges", "NUMERIC(10,2) DEFAULT 0"),
    ("invoices", "lines", "TEXT"),
]


def ensure_columns(engine) -> None:
    if engine.dialect.name != "postgresql":
        return
    with engine.begin() as conn:
        for table, col, ddl in NEW_COLUMNS:
            conn.execute(text(f'ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {ddl}'))
