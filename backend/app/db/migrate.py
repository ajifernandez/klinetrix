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
    ("users", "is_demo", "BOOLEAN DEFAULT FALSE"),
    ("patients", "tax_id", "VARCHAR"),
    ("patients", "address", "VARCHAR"),
    ("patients", "email_hash", "VARCHAR(64)"),
    ("consultations", "service_id", "INTEGER"),
    ("consultations", "verification_expires_at", "TIMESTAMP"),
    ("consultations", "price", "NUMERIC(10,2)"),
    ("consultations", "reminder_24h_sent_at", "TIMESTAMP"),
    ("consultations", "reminder_1h_sent_at", "TIMESTAMP"),
    ("payments", "method", "VARCHAR DEFAULT 'card'"),
    ("insurances", "provider_id", "INTEGER"),
    ("plans", "included_users", "INTEGER DEFAULT 10"),
    ("plans", "excess_user_price", "NUMERIC(10,2) DEFAULT 0"),
    ("plans", "included_workstations", "INTEGER DEFAULT 1"),
    ("plans", "excess_workstation_price", "NUMERIC(10,2) DEFAULT 0"),
    ("plans", "pricing_version", "INTEGER DEFAULT 0"),
    ("clinics", "billable_workstations", "INTEGER DEFAULT 1"),
    ("clinics", "read_only_until", "TIMESTAMP"),
    ("clinic_plan_overrides", "included_workstations", "INTEGER"),
    ("clinic_plan_overrides", "excess_workstation_price", "NUMERIC(10,2)"),
    ("invoices", "excess_users", "INTEGER DEFAULT 0"),
    ("invoices", "addons_charges", "NUMERIC(10,2) DEFAULT 0"),
    ("invoices", "lines", "TEXT"),
    ("invoices", "kind", "VARCHAR(12) DEFAULT 'invoice'"),
    ("invoices", "refund_of_id", "INTEGER"),
    ("invoices", "number", "INTEGER"),
    ("invoices", "name", "VARCHAR(40)"),
    ("invoices", "buyer_info", "TEXT"),
    ("invoices", "seller_info", "TEXT"),
    ("invoices", "vat_rate", "NUMERIC(5,2) DEFAULT 0"),
    ("invoices", "vat_total", "NUMERIC(10,2) DEFAULT 0"),
    ("invoices", "net_total", "NUMERIC(10,2) DEFAULT 0"),
    ("invoices", "payment_attempts", "INTEGER DEFAULT 0"),
    ("invoices", "refunded", "NUMERIC(10,2) DEFAULT 0"),
    ("invoices", "gateway_id", "VARCHAR"),
    ("invoices", "gateway_status", "TEXT"),
    ("invoices", "billing_date", "TIMESTAMP"),
    ("clinics", "logo_data", "BYTEA"),
    ("clinics", "logo_mime", "VARCHAR"),
    ("clinics", "agenda_start_hour", "INTEGER DEFAULT 8"),
    ("clinics", "agenda_end_hour", "INTEGER DEFAULT 21"),
    ("clinics", "slot_minutes", "INTEGER DEFAULT 30"),
    ("users", "tax_id", "VARCHAR"),
    ("users", "address", "VARCHAR"),
    ("users", "irpf_pct", "NUMERIC(5,2)"),
    ("consultations", "remind_whatsapp", "BOOLEAN DEFAULT FALSE"),
    ("addons", "released", "BOOLEAN DEFAULT TRUE"),
    ("addons", "included_units", "INTEGER DEFAULT 0"),
    ("addons", "unit_price", "NUMERIC(10,4) DEFAULT 0"),
    ("addons", "unit_label", "VARCHAR(30)"),
    ("clinic_addons", "quantity", "INTEGER DEFAULT 1"),
    ("patient_consents", "signature", "TEXT"),
    ("patient_invoices", "record_hash", "VARCHAR(64)"),
    ("patient_invoices", "prev_hash", "VARCHAR(64)"),
    ("patient_invoices", "payment_reference", "VARCHAR(100)"),
    ("insurance_collections", "invoice_id", "INTEGER"),
    ("payments", "payment_reference", "VARCHAR(100)"),
    ("self_invoices", "payment_method", "VARCHAR(20)"),
    ("self_invoices", "payment_reference", "VARCHAR(100)"),
    ("users", "ical_token", "VARCHAR"),
    ("plans", "is_free", "BOOLEAN DEFAULT FALSE"),
    ("consultations", "whatsapp_last_sent_at", "TIMESTAMP"),
    ("consultations", "email_reminder_24h_sent_at", "TIMESTAMP"),
    ("whatsapp_broadcasts", "queued", "INTEGER DEFAULT 0"),
    ("whatsapp_broadcasts", "skipped", "INTEGER DEFAULT 0"),
    ("whatsapp_broadcasts", "status", "VARCHAR(20) DEFAULT 'completed'"),
    ("whatsapp_broadcasts", "sender_account", "VARCHAR(80)"),
    ("clinical_records", "author_id", "INTEGER"),
    ("clinical_records", "amends_id", "INTEGER"),
    ("clinical_records", "record_hash", "VARCHAR(64)"),
    ("clinical_records", "prev_hash", "VARCHAR(64)"),
    ("clinic_services", "first_visit_discount_pct", "NUMERIC(5,2) DEFAULT 0"),
    ("clinics", "email_invoices", "BOOLEAN DEFAULT FALSE"),
    ("clinic_discounts", "line_type", "VARCHAR(10) DEFAULT 'discount'"),
    ("invoices", "discount_total", "NUMERIC(10,2) DEFAULT 0"),
    ("clinical_documents", "patient_signature", "TEXT"),
    ("impersonation_sessions", "mode", "VARCHAR(24) DEFAULT 'impersonation'"),
    ("impersonation_sessions", "expires_at", "TIMESTAMP"),
    ("audit_logs", "support_access_session_id", "INTEGER"),
]


UNIQUE_INDEXES = [
    # legal numbering: one invoice number per clinic
    ("uq_patient_invoices_clinic_number", "patient_invoices", "(clinic_id, number)"),
    # the code treats payments as one-per-consultation (find-or-create)
    ("uq_payments_consultation", "payments", "(consultation_id)"),
]


def ensure_unique_indexes(engine) -> None:
    """Create the unique indexes; if legacy duplicates exist the index is skipped (logged) rather than blocking startup."""
    if engine.dialect.name != "postgresql":
        return
    import logging

    for name, table, cols in UNIQUE_INDEXES:
        try:
            with engine.begin() as conn:
                conn.execute(text(f"CREATE UNIQUE INDEX IF NOT EXISTS {name} ON {table} {cols}"))
        except Exception as exc:  # noqa: BLE001
            logging.getLogger(__name__).warning("Could not create unique index %s (duplicates?): %s", name, exc)


# (table, column) holding clinical content that must be stored encrypted. Keep in sync with the EncryptedText/EncryptedJSON models.
ENCRYPTED_CLINICAL_COLUMNS = [
    ("clinical_records", "chief_complaint"), ("clinical_records", "background"), ("clinical_records", "assessment"),
    ("clinical_records", "plan"), ("clinical_records", "allergies"), ("clinical_records", "medications"),
    ("clinical_records", "custom_fields"),
    ("consultations", "reason_for_visit"), ("consultations", "notes"),
    ("prescriptions", "diagnosis"), ("prescriptions", "notes"),
    ("prescription_items", "medication_name"), ("prescription_items", "dosage"), ("prescription_items", "frequency"),
    ("prescription_items", "duration"), ("prescription_items", "route"), ("prescription_items", "instructions"),
    ("clinical_documents", "body"), ("clinical_documents", "patient_signature"),
    ("tanita_measurements", "metrics"), ("tanita_measurements", "segmental_metrics"),
    ("tanita_measurements", "correction_reason"),
    ("dental_chart_revisions", "odontogram"), ("dental_chart_revisions", "periodontogram"),
    ("dental_chart_revisions", "note"), ("dental_treatment_plans", "notes"),
    ("dental_treatment_plans", "acceptance_signature"), ("dental_treatment_items", "notes"),
    ("dental_treatment_items", "name"), ("dental_treatment_items", "tooth_number"),
    ("dental_treatment_items", "surface"),
]


def encrypt_existing_clinical_data(engine, batch: int = 500) -> int:
    """Widen bounded/JSON columns to TEXT (PostgreSQL) and encrypt every legacy plaintext value. Idempotent.

    Rows already holding a Fernet token are skipped, so it is safe on every startup and after a partial run.
    """
    import logging

    from app.core.encrypted_type import FERNET_PREFIX
    from app.core.security import encrypt_data

    log = logging.getLogger(__name__)
    total = 0
    for table, col in ENCRYPTED_CLINICAL_COLUMNS:
        try:
            with engine.begin() as conn:
                if engine.dialect.name == "postgresql":
                    dtype = conn.execute(text(
                        "SELECT data_type FROM information_schema.columns WHERE table_name=:t AND column_name=:c"
                    ), {"t": table, "c": col}).scalar()
                    if dtype and dtype != "text":
                        conn.execute(text(f"ALTER TABLE {table} ALTER COLUMN {col} TYPE TEXT USING {col}::text"))
                while True:
                    rows = conn.execute(text(
                        f"SELECT id, {col} FROM {table} WHERE {col} IS NOT NULL AND {col} <> '' "
                        f"AND {col} NOT LIKE :p LIMIT :n"
                    ), {"p": FERNET_PREFIX + "%", "n": batch}).fetchall()
                    if not rows:
                        break
                    for rid, val in rows:
                        conn.execute(text(f"UPDATE {table} SET {col} = :v WHERE id = :i"), {"v": encrypt_data(val), "i": rid})
                    total += len(rows)
        except Exception as exc:  # noqa: BLE001  (table may not exist yet on a brand-new schema)
            log.warning("Clinical encryption backfill skipped for %s.%s: %s", table, col, exc)
    if total:
        log.info("Encrypted %s legacy clinical values", total)
    return total


def ensure_columns(engine) -> None:
    if engine.dialect.name != "postgresql":
        return
    # PostgreSQL enums can only grow outside a transaction block
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("ALTER TYPE invoice_statuses ADD VALUE IF NOT EXISTS 'lost'"))
    with engine.begin() as conn:
        for table, col, ddl in NEW_COLUMNS:
            conn.execute(text(f'ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {ddl}'))
        conn.execute(text(
            "UPDATE consultations SET email_reminder_24h_sent_at = reminder_24h_sent_at "
            "WHERE email_reminder_24h_sent_at IS NULL AND reminder_24h_sent_at IS NOT NULL"
        ))
