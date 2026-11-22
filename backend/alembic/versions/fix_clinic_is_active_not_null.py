"""Fix clinics.is_active to NOT NULL with default true.

The column was created without NOT NULL, allowing NULL values that caused
impersonation to fail with 'Cannot impersonate a suspended clinic' because
Python evaluates `not None` as True.

This migration:
1. Sets any NULL values to true
2. Adds the NOT NULL constraint
3. Sets the server default

Revision ID: fix_clinic_is_active_not_null
Revises: add_phase2_phase3_tables
Create Date: 2026-11-20 13:12:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'fix_clinic_is_active_nn'
down_revision = 'add_template_specialty_layout'
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()

    # 1. Fix any NULL values first
    connection.execute(
        sa.text("UPDATE clinics SET is_active = true WHERE is_active IS NULL")
    )

    # 2. Alter column to NOT NULL with server default
    connection.execute(
        sa.text(
            "ALTER TABLE clinics ALTER COLUMN is_active SET NOT NULL, "
            "ALTER COLUMN is_active SET DEFAULT true"
        )
    )


def downgrade():
    connection = op.get_bind()
    connection.execute(
        sa.text(
            "ALTER TABLE clinics ALTER COLUMN is_active DROP NOT NULL, "
            "ALTER COLUMN is_active DROP DEFAULT"
        )
    )
