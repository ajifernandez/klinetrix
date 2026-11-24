"""Track and enforce concurrent clinic workstation sessions.

Revision ID: add_workstation_sessions
Revises: add_hybrid_pricing
Create Date: 2026-11-24
"""
from alembic import op
import sqlalchemy as sa


revision = "add_workstation_sessions"
down_revision = "add_hybrid_pricing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "clinic_workstation_sessions" in inspector.get_table_names():
        return
    op.create_table(
        "clinic_workstation_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_key", sa.String(length=64), nullable=False),
        sa.Column("session_key", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("clinic_id", "device_key", name="uq_clinic_workstation_device"),
    )
    op.create_index("ix_clinic_workstation_sessions_id", "clinic_workstation_sessions", ["id"])
    op.create_index("ix_clinic_workstation_sessions_session_key", "clinic_workstation_sessions", ["session_key"])
    op.create_index("ix_clinic_workstation_sessions_expires_at", "clinic_workstation_sessions", ["expires_at"])
    op.create_index("ix_workstation_clinic_expiry", "clinic_workstation_sessions", ["clinic_id", "expires_at"])
    op.create_index("ix_clinic_workstation_sessions_user_id", "clinic_workstation_sessions", ["user_id"])


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "clinic_workstation_sessions" in inspector.get_table_names():
        op.drop_table("clinic_workstation_sessions")