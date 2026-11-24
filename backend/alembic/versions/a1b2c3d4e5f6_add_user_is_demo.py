"""Add is_demo column to users

Revision ID: a1b2c3d4e5f6
Revises: a1a25daba070
Create Date: 2026-11-24 08:15:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "a1b2c3d4e5f6"
down_revision = "a1a25daba070"
branch_labels = None
depends_on = None


def _column_exists(table_name, column_name):
    inspector = inspect(op.get_bind())
    return column_name in [c['name'] for c in inspector.get_columns(table_name)]


def upgrade():
    if not _column_exists('users', 'is_demo'):
        op.add_column('users', sa.Column('is_demo', sa.Boolean(), nullable=True, server_default='false'))


def downgrade():
    if _column_exists('users', 'is_demo'):
        op.drop_column('users', 'is_demo')
