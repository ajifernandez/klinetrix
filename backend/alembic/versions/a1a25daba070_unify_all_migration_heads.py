"""Unify all migration heads

Revision ID: a1a25daba070
Revises: add_clinic_email_invoice_tracking, add_custom_fields_cr, add_payment_method
Create Date: 2026-11-23 22:26:00.633723

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a1a25daba070'
down_revision = ('add_clinic_email_invoice_tracking', 'add_custom_fields_cr', 'add_payment_method')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
