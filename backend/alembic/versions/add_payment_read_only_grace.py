"""Persist the two-day read-only billing grace deadline.

Revision ID: add_payment_read_only_grace
Revises: add_whatsapp_background_jobs
Create Date: 2026-11-25
"""
from alembic import op
import sqlalchemy as sa


revision = "add_payment_read_only_grace"
down_revision = "add_whatsapp_background_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "read_only_until" not in {column["name"] for column in inspector.get_columns("clinics")}:
        op.add_column("clinics", sa.Column("read_only_until", sa.DateTime(), nullable=True))


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "read_only_until" in {column["name"] for column in inspector.get_columns("clinics")}:
        op.drop_column("clinics", "read_only_until")