"""add payment method column

Revision ID: add_payment_method
Revises: fix_clinic_is_active_not_null
Create Date: 2026-11-23
"""
from alembic import op
import sqlalchemy as sa

revision = "add_payment_method"
down_revision = "fix_clinic_is_active_not_null"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    columns = [col["name"] for col in inspector.get_columns("payments")]
    if "method" not in columns:
        op.add_column(
            "payments",
            sa.Column(
                "method",
                sa.String(length=50),
                nullable=True,
                server_default="card",
            ),
        )


def downgrade():
    connection = op.get_bind()
    inspector = sa.inspect(connection)
    columns = [col["name"] for col in inspector.get_columns("payments")]
    if "method" in columns:
        op.drop_column("payments", "method")
