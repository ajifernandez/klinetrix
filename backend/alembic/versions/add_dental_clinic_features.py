"""Add dental resources, chart history, treatment plans and installments."""

from alembic import op
import sqlalchemy as sa


revision = "add_dental_clinic_features"
down_revision = "clinic_vertical_config"
branch_labels = None
depends_on = None


def _tables(bind):
    return set(sa.inspect(bind).get_table_names())


def _indexes(bind, table_name):
    return {index["name"] for index in sa.inspect(bind).get_indexes(table_name)}


def upgrade() -> None:
    bind = op.get_bind()
    tables = _tables(bind)

    if "clinic_locations" not in tables:
        op.create_table(
            "clinic_locations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("address", sa.String(length=300), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("clinic_id", "name", name="uq_clinic_location_name"),
        )

    tables = _tables(bind)
    if "dental_chairs" not in tables:
        op.create_table(
            "dental_chairs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("location_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.ForeignKeyConstraint(["location_id"], ["clinic_locations.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("clinic_id", "location_id", "name", name="uq_dental_chair_location_name"),
        )

    tables = _tables(bind)
    if "dental_chart_revisions" not in tables:
        op.create_table(
            "dental_chart_revisions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("patient_id", sa.Integer(), nullable=False),
            sa.Column("odontogram", sa.Text(), nullable=False),
            sa.Column("periodontogram", sa.Text(), nullable=False),
            sa.Column("note", sa.Text(), nullable=True),
            sa.Column("recorded_by_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
            sa.ForeignKeyConstraint(["recorded_by_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    tables = _tables(bind)
    if "dental_treatment_catalog" not in tables:
        op.create_table(
            "dental_treatment_catalog",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("code", sa.String(length=40), nullable=False),
            sa.Column("name", sa.String(length=180), nullable=False),
            sa.Column("specialty", sa.String(length=100), nullable=False, server_default="Odontología"),
            sa.Column("price", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("tax_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
            sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("clinic_id", "code", name="uq_dental_catalog_clinic_code"),
        )

    tables = _tables(bind)
    if "dental_treatment_plans" not in tables:
        op.create_table(
            "dental_treatment_plans",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("patient_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=180), nullable=False),
            sa.Column("status", sa.String(length=12), nullable=False, server_default="draft"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("acceptance_signature", sa.Text(), nullable=True),
            sa.Column("accepted_at", sa.DateTime(), nullable=True),
            sa.Column("created_by_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
            sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    tables = _tables(bind)
    if "dental_treatment_phases" not in tables:
        op.create_table(
            "dental_treatment_phases",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("plan_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.ForeignKeyConstraint(["plan_id"], ["dental_treatment_plans.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("plan_id", "position", name="uq_dental_phase_position"),
        )

    tables = _tables(bind)
    if "dental_treatment_items" not in tables:
        op.create_table(
            "dental_treatment_items",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("phase_id", sa.Integer(), nullable=False),
            sa.Column("catalog_item_id", sa.Integer(), nullable=True),
            sa.Column("tooth_number", sa.Text(), nullable=True),
            sa.Column("surface", sa.Text(), nullable=True),
            sa.Column("name", sa.Text(), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("quantity", sa.Numeric(8, 2), nullable=False, server_default="1"),
            sa.Column("unit_price", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("tax_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.ForeignKeyConstraint(["phase_id"], ["dental_treatment_phases.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["catalog_item_id"], ["dental_treatment_catalog.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    tables = _tables(bind)
    if "dental_installments" not in tables:
        op.create_table(
            "dental_installments",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("plan_id", sa.Integer(), nullable=False),
            sa.Column("patient_id", sa.Integer(), nullable=False),
            sa.Column("invoice_id", sa.Integer(), nullable=True),
            sa.Column("amount", sa.Numeric(10, 2), nullable=False),
            sa.Column("due_date", sa.Date(), nullable=False),
            sa.Column("paid_at", sa.DateTime(), nullable=True),
            sa.Column("payment_method", sa.String(length=20), nullable=True),
            sa.Column("status", sa.String(length=12), nullable=False, server_default="scheduled"),
            sa.Column("created_by_id", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.ForeignKeyConstraint(["plan_id"], ["dental_treatment_plans.id"]),
            sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
            sa.ForeignKeyConstraint(["invoice_id"], ["patient_invoices.id"]),
            sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("invoice_id", name="uq_dental_installment_invoice"),
        )

    index_specs = {
        "clinic_locations": (("ix_clinic_locations_clinic_id", ["clinic_id"]),),
        "dental_chairs": (
            ("ix_dental_chairs_clinic_id", ["clinic_id"]),
            ("ix_dental_chairs_clinic_location", ["clinic_id", "location_id"]),
        ),
        "dental_chart_revisions": (
            ("ix_dental_chart_revisions_clinic_id", ["clinic_id"]),
            ("ix_dental_chart_revisions_patient_id", ["patient_id"]),
            ("ix_dental_chart_patient_created", ["clinic_id", "patient_id", "created_at"]),
        ),
        "dental_treatment_catalog": (
            ("ix_dental_treatment_catalog_clinic_id", ["clinic_id"]),
            ("ix_dental_catalog_clinic_active", ["clinic_id", "is_active"]),
        ),
        "dental_treatment_plans": (
            ("ix_dental_treatment_plans_clinic_id", ["clinic_id"]),
            ("ix_dental_treatment_plans_patient_id", ["patient_id"]),
            ("ix_dental_plan_patient_status", ["clinic_id", "patient_id", "status"]),
        ),
        "dental_treatment_phases": (
            ("ix_dental_treatment_phases_clinic_id", ["clinic_id"]),
            ("ix_dental_treatment_phases_plan_id", ["plan_id"]),
        ),
        "dental_treatment_items": (
            ("ix_dental_treatment_items_clinic_id", ["clinic_id"]),
            ("ix_dental_treatment_items_phase_id", ["phase_id"]),
        ),
        "dental_installments": (
            ("ix_dental_installments_clinic_id", ["clinic_id"]),
            ("ix_dental_installments_plan_id", ["plan_id"]),
            ("ix_dental_installments_patient_id", ["patient_id"]),
            ("ix_dental_installment_plan_status", ["clinic_id", "plan_id", "status"]),
        ),
    }
    for table_name, indexes in index_specs.items():
        existing = _indexes(bind, table_name)
        for index_name, columns in indexes:
            if index_name not in existing:
                op.create_index(index_name, table_name, columns)

    tables = _tables(bind)
    if "consultations" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("consultations")}
        with op.batch_alter_table("consultations") as batch:
            if "location_id" not in columns:
                batch.add_column(sa.Column("location_id", sa.Integer(), nullable=True))
                batch.create_foreign_key(
                    "fk_consultations_location_id_clinic_locations",
                    "clinic_locations",
                    ["location_id"],
                    ["id"],
                )
            if "chair_id" not in columns:
                batch.add_column(sa.Column("chair_id", sa.Integer(), nullable=True))
                batch.create_foreign_key(
                    "fk_consultations_chair_id_dental_chairs", "dental_chairs", ["chair_id"], ["id"]
                )
        current_indexes = _indexes(bind, "consultations")
        for name, column in (
            ("ix_consultations_location_id", "location_id"),
            ("ix_consultations_chair_id", "chair_id"),
        ):
            if name not in current_indexes:
                op.create_index(name, "consultations", [column])


def downgrade() -> None:
    bind = op.get_bind()
    tables = _tables(bind)
    if "consultations" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("consultations")}
        foreign_keys = {
            key.get("name") for key in sa.inspect(bind).get_foreign_keys("consultations")
        }
        indexes = _indexes(bind, "consultations")
        with op.batch_alter_table("consultations") as batch:
            for name in ("ix_consultations_chair_id", "ix_consultations_location_id"):
                if name in indexes:
                    op.drop_index(name, table_name="consultations")
            if "chair_id" in columns:
                if "fk_consultations_chair_id_dental_chairs" in foreign_keys:
                    batch.drop_constraint("fk_consultations_chair_id_dental_chairs", type_="foreignkey")
                batch.drop_column("chair_id")
            if "location_id" in columns:
                if "fk_consultations_location_id_clinic_locations" in foreign_keys:
                    batch.drop_constraint("fk_consultations_location_id_clinic_locations", type_="foreignkey")
                batch.drop_column("location_id")

    for table_name in (
        "dental_installments", "dental_treatment_items", "dental_treatment_phases",
        "dental_treatment_plans", "dental_treatment_catalog", "dental_chart_revisions",
        "dental_chairs", "clinic_locations",
    ):
        if table_name not in _tables(bind):
            continue
        for index in _indexes(bind, table_name):
            op.drop_index(index, table_name=table_name)
        op.drop_table(table_name)