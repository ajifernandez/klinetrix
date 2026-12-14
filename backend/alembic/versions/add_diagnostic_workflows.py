"""Add separate diagnostic orders and results."""

from alembic import op
import sqlalchemy as sa


revision = "diagnostic_workflow_records"
down_revision = "audiology_assessment_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "diagnostic_orders" not in tables:
        op.create_table(
            "diagnostic_orders",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"), nullable=False),
            sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
            sa.Column("test_code", sa.String(length=64), nullable=True),
            sa.Column("test_name", sa.Text(), nullable=False),
            sa.Column("indication", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "status IN ('requested', 'scheduled', 'completed', 'cancelled')",
                name="ck_diagnostic_orders_status",
            ),
        )
        op.create_index(
            "ix_diagnostic_orders_clinic_patient_requested_at",
            "diagnostic_orders",
            ["clinic_id", "patient_id", "requested_at"],
        )
    if "diagnostic_results" not in tables:
        op.create_table(
            "diagnostic_results",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"), nullable=False),
            sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("diagnostic_orders.id"), nullable=False),
            sa.Column("clinical_document_id", sa.Integer(), sa.ForeignKey("clinical_documents.id"), nullable=True),
            sa.Column("performed_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("result_summary", sa.Text(), nullable=True),
            sa.Column("structured_values", sa.Text(), nullable=False),
            sa.Column("source", sa.String(length=24), nullable=False),
            sa.Column("provenance", sa.Text(), nullable=False),
            sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("clinic_id", "order_id", name="uq_diagnostic_results_order"),
            sa.CheckConstraint(
                "source IN ('manual', 'document_review')",
                name="ck_diagnostic_results_source",
            ),
        )
        op.create_index(
            "ix_diagnostic_results_clinic_patient_performed_at",
            "diagnostic_results",
            ["clinic_id", "patient_id", "performed_at"],
        )


def downgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "diagnostic_results" in tables:
        op.drop_index(
            "ix_diagnostic_results_clinic_patient_performed_at",
            table_name="diagnostic_results",
        )
        op.drop_table("diagnostic_results")
    if "diagnostic_orders" in tables:
        op.drop_index(
            "ix_diagnostic_orders_clinic_patient_requested_at",
            table_name="diagnostic_orders",
        )
        op.drop_table("diagnostic_orders")