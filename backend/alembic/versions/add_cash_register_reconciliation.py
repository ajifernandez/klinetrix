"""Link insurer receipts to invoices and add clinic cash reconciliation."""
from alembic import op
import sqlalchemy as sa


revision = "add_cash_register_recon"
down_revision = "hide_clinical_addons"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    collection_columns = {column["name"] for column in inspector.get_columns("insurance_collections")}
    collection_foreign_keys = {fk.get("name") for fk in inspector.get_foreign_keys("insurance_collections")}
    collection_indexes = {index["name"] for index in inspector.get_indexes("insurance_collections")}
    if "invoice_id" not in collection_columns or "fk_insurance_collections_invoice_id_patient_invoices" not in collection_foreign_keys:
        with op.batch_alter_table("insurance_collections") as batch:
            if "invoice_id" not in collection_columns:
                batch.add_column(sa.Column("invoice_id", sa.Integer(), nullable=True))
            if "fk_insurance_collections_invoice_id_patient_invoices" not in collection_foreign_keys:
                batch.create_foreign_key(
                    "fk_insurance_collections_invoice_id_patient_invoices", "patient_invoices", ["invoice_id"], ["id"]
                )
    if "ix_insurance_collections_invoice_id" not in collection_indexes:
        op.create_index("ix_insurance_collections_invoice_id", "insurance_collections", ["invoice_id"])

    invoice_columns = {column["name"] for column in inspector.get_columns("self_invoices")}
    if "payment_method" not in invoice_columns:
        op.add_column("self_invoices", sa.Column("payment_method", sa.String(length=20), nullable=True))
    if "payment_reference" not in invoice_columns:
        op.add_column("self_invoices", sa.Column("payment_reference", sa.String(length=100), nullable=True))

    for table in ("patient_invoices", "payments"):
        columns = {column["name"] for column in inspector.get_columns(table)}
        if "payment_reference" not in columns:
            op.add_column(table, sa.Column("payment_reference", sa.String(length=100), nullable=True))

    if "cash_register_closes" not in inspector.get_table_names():
        op.create_table(
            "cash_register_closes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"), nullable=False),
            sa.Column("business_date", sa.Date(), nullable=False),
            sa.Column("opening_balance", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("cash_received", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("withdrawals", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("expected_balance", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("counted_balance", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("difference", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("closed_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("clinic_id", "business_date", name="uq_cash_register_close_day"),
        )
        op.create_index("ix_cash_register_closes_clinic_id", "cash_register_closes", ["clinic_id"])
        op.create_index("ix_cash_register_closes_business_date", "cash_register_closes", ["business_date"])

    # Older receipts were attached only to a consultation. Link them only where
    # there is exactly one matching insurer invoice, avoiding guessed allocations.
    op.execute(sa.text("""
        UPDATE insurance_collections
        SET invoice_id = (
            SELECT MIN(pi.id)
            FROM patient_invoices pi
            WHERE pi.clinic_id = insurance_collections.clinic_id
              AND pi.consultation_id = insurance_collections.consultation_id
              AND pi.payer_type = 'insurer'
              AND pi.insurer_id = insurance_collections.insurer_id
        )
        WHERE invoice_id IS NULL
          AND insurer_id IS NOT NULL
          AND 1 = (
            SELECT COUNT(*)
            FROM patient_invoices pi
            WHERE pi.clinic_id = insurance_collections.clinic_id
              AND pi.consultation_id = insurance_collections.consultation_id
              AND pi.payer_type = 'insurer'
              AND pi.insurer_id = insurance_collections.insurer_id
          )
    """))
    op.execute(sa.text("""
        UPDATE patient_invoices
        SET status = CASE
                WHEN (SELECT COALESCE(SUM(ic.amount), 0) FROM insurance_collections ic WHERE ic.invoice_id = patient_invoices.id) >= total THEN 'paid'
                ELSE 'issued'
            END,
            paid_at = CASE
                WHEN (SELECT COALESCE(SUM(ic.amount), 0) FROM insurance_collections ic WHERE ic.invoice_id = patient_invoices.id) >= total THEN paid_at
                ELSE NULL
            END,
            payment_method = CASE
                WHEN (SELECT COALESCE(SUM(ic.amount), 0) FROM insurance_collections ic WHERE ic.invoice_id = patient_invoices.id) >= total THEN 'insurance'
                ELSE NULL
            END
        WHERE payer_type = 'insurer'
          AND status != 'cancelled'
          AND EXISTS (SELECT 1 FROM insurance_collections ic WHERE ic.invoice_id = patient_invoices.id)
    """))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "cash_register_closes" in tables:
        op.drop_table("cash_register_closes")
    if "insurance_collections" in tables:
        indexes = {index["name"] for index in inspector.get_indexes("insurance_collections")}
        foreign_keys = {fk.get("name") for fk in inspector.get_foreign_keys("insurance_collections")}
        columns = {column["name"] for column in inspector.get_columns("insurance_collections")}
        if "ix_insurance_collections_invoice_id" in indexes:
            op.drop_index("ix_insurance_collections_invoice_id", table_name="insurance_collections")
        if "invoice_id" in columns or "fk_insurance_collections_invoice_id_patient_invoices" in foreign_keys:
            with op.batch_alter_table("insurance_collections") as batch:
                if "fk_insurance_collections_invoice_id_patient_invoices" in foreign_keys:
                    batch.drop_constraint("fk_insurance_collections_invoice_id_patient_invoices", type_="foreignkey")
                if "invoice_id" in columns:
                    batch.drop_column("invoice_id")
    if "self_invoices" in tables:
        columns = {column["name"] for column in inspector.get_columns("self_invoices")}
        if "payment_method" in columns or "payment_reference" in columns:
            with op.batch_alter_table("self_invoices") as batch:
                if "payment_reference" in columns:
                    batch.drop_column("payment_reference")
                if "payment_method" in columns:
                    batch.drop_column("payment_method")
    for table in ("patient_invoices", "payments"):
        if table in tables:
            columns = {column["name"] for column in inspector.get_columns(table)}
            if "payment_reference" in columns:
                with op.batch_alter_table(table) as batch:
                    batch.drop_column("payment_reference")