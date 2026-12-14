"""Allow insurer income receipts without a linked policy, invoice, or consultation."""
from alembic import op
import sqlalchemy as sa


revision = "standalone_insurer_receipts"
down_revision = "diagnostic_workflow_records"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("insurance_collections") as batch_op:
        batch_op.add_column(sa.Column("insurer_name", sa.String(length=200), nullable=True))
        batch_op.alter_column(
            "consultation_id",
            existing_type=sa.Integer(),
            existing_nullable=False,
            nullable=True,
        )

    op.execute(sa.text(
        "UPDATE insurance_collections "
        "SET insurer_name = (SELECT insurance_providers.name "
        "FROM insurance_providers "
        "WHERE insurance_providers.id = insurance_collections.insurer_id) "
        "WHERE insurer_name IS NULL AND insurer_id IS NOT NULL"
    ))


def downgrade():
    connection = op.get_bind()
    has_standalone_receipts = connection.execute(sa.text(
        "SELECT 1 FROM insurance_collections WHERE consultation_id IS NULL LIMIT 1"
    )).first()
    if has_standalone_receipts:
        raise RuntimeError(
            "Cannot downgrade while standalone insurer receipts without consultations exist."
        )

    with op.batch_alter_table("insurance_collections") as batch_op:
        batch_op.alter_column(
            "consultation_id",
            existing_type=sa.Integer(),
            existing_nullable=True,
            nullable=False,
        )
        batch_op.drop_column("insurer_name")