"""add custom_fields to clinical_records

Revision ID: add_custom_fields_cr
Revises: fix_clinic_is_active_nn
Create Date: 2026-01-23
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = 'add_custom_fields_cr'
down_revision = 'fix_clinic_is_active_nn'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    # Check if column already exists (idempotent)
    result = conn.execute(sa.text(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_name = 'clinical_records' AND column_name = 'custom_fields'"
    ))
    if result.fetchone():
        return

    op.add_column('clinical_records', sa.Column('custom_fields', JSONB, nullable=True))


def downgrade():
    op.drop_column('clinical_records', 'custom_fields')
