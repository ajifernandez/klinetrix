"""Unify all migration heads

Revision ID: a1a25daba070
Revises: add_clinic_email_invoice_tracking, add_insurance_coll
Create Date: 2026-11-24 05:45:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1a25daba070'
down_revision = ('add_clinic_email_invoice_tracking', 'add_insurance_coll')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
