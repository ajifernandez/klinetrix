"""Add private_consultation_rates table for monthly private consultation pricing.

Each clinic can define a private consultation price per month and optionally
per specialty, so the price can vary by month/year without modifying the
service tariffs.

Revision ID: add_private_consultation_rates
Revises: fix_clinic_is_active_nn
Create Date: 2026-11-23 07:10:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'add_private_cons_rates'
down_revision = 'fix_clinic_is_active_nn'
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()

    # Check if table already exists (idempotent)
    exists = connection.execute(
        sa.text("SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'private_consultation_rates')")
    ).scalar()
    if exists:
        return

    op.create_table(
        "private_consultation_rates",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=False, index=True),
        sa.Column("month", sa.String(7), nullable=False),  # YYYY-MM
        sa.Column("specialty", sa.String(100), nullable=True),
        sa.Column("price", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )


def downgrade():
    op.drop_table("private_consultation_rates")
