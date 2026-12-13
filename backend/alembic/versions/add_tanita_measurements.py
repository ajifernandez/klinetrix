"""Add encrypted Tanita measurements to the clinical record."""

from alembic import op
import sqlalchemy as sa


revision = "add_tanita_measurements"
down_revision = "add_notify_outcomes"
branch_labels = None
depends_on = None


TABLE_NAME = "tanita_measurements"
INDEX_NAME = "ix_tanita_measurements_clinic_patient_measured_at"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if TABLE_NAME not in set(inspector.get_table_names()):
        op.create_table(
            TABLE_NAME,
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("clinic_id", sa.Integer(), nullable=False),
            sa.Column("patient_id", sa.Integer(), nullable=False),
            sa.Column("measured_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("source", sa.String(length=10), nullable=False, server_default="manual"),
            sa.Column("metrics", sa.Text(), nullable=False),
            sa.Column("segmental_metrics", sa.Text(), nullable=False),
            sa.Column("source_row_number", sa.Integer(), nullable=True),
            sa.Column("created_by_id", sa.Integer(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.Column("corrected_by_id", sa.Integer(), nullable=True),
            sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("correction_reason", sa.Text(), nullable=True),
            sa.CheckConstraint("source IN ('csv', 'manual')", name="ck_tanita_measurements_source"),
            sa.ForeignKeyConstraint(["clinic_id"], ["clinics.id"]),
            sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
            sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["corrected_by_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    inspector = sa.inspect(bind)
    existing_indexes = {index["name"] for index in inspector.get_indexes(TABLE_NAME)}
    if INDEX_NAME not in existing_indexes:
        op.create_index(
            INDEX_NAME,
            TABLE_NAME,
            ["clinic_id", "patient_id", "measured_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if TABLE_NAME not in set(inspector.get_table_names()):
        return
    existing_indexes = {index["name"] for index in inspector.get_indexes(TABLE_NAME)}
    if INDEX_NAME in existing_indexes:
        op.drop_index(INDEX_NAME, table_name=TABLE_NAME)
    op.drop_table(TABLE_NAME)