"""Add per-clinic staff memberships and invitation records.

Revision ID: add_clinic_memberships
Revises: add_payment_read_only_grace
Create Date: 2026-11-26
"""
from alembic import op
import sqlalchemy as sa


revision = "add_clinic_memberships"
down_revision = "add_payment_read_only_grace"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if "clinic_memberships" not in tables:
        op.create_table(
            "clinic_memberships",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False),
            sa.Column("role", sa.String(length=32), nullable=False, server_default="specialist"),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
            sa.Column("is_medical_professional", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("commission_pct", sa.Numeric(5, 2), nullable=True),
            sa.Column("ical_token", sa.String(), nullable=True),
            sa.Column("invited_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("user_id", "clinic_id", name="uq_clinic_membership_user_clinic"),
        )
        op.create_index("ix_clinic_memberships_id", "clinic_memberships", ["id"])
        op.create_index("ix_clinic_membership_clinic_status", "clinic_memberships", ["clinic_id", "status"])
        op.create_index("ix_clinic_membership_user_status", "clinic_memberships", ["user_id", "status"])
        op.create_index("ix_clinic_memberships_ical_token", "clinic_memberships", ["ical_token"], unique=True)

    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if "clinic_invitations" not in tables:
        op.create_table(
            "clinic_invitations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False),
            sa.Column("email", sa.String(length=320), nullable=False),
            sa.Column("role", sa.String(length=32), nullable=False),
            sa.Column("token_hash", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
            sa.Column("invited_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("accepted_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("accepted_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("token_hash", name="uq_clinic_invitation_token_hash"),
        )
        op.create_index("ix_clinic_invitations_id", "clinic_invitations", ["id"])
        op.create_index("ix_clinic_invitations_email", "clinic_invitations", ["email"])
        op.create_index("ix_clinic_invitation_clinic_email_status", "clinic_invitations", ["clinic_id", "email", "status"])
        op.create_index("ix_clinic_invitations_token_hash", "clinic_invitations", ["token_hash"], unique=True)

    op.get_bind().execute(sa.text(
        "INSERT INTO clinic_memberships "
        "(user_id, clinic_id, role, status, is_medical_professional, commission_pct, ical_token, created_at, updated_at) "
        "SELECT u.id, u.clinic_id, COALESCE(u.role, 'specialist'), 'active', "
        "(COALESCE(u.is_medical_professional, FALSE) OR COALESCE(u.role, 'specialist') IN ('specialist', 'medical_admin')), u.commission_pct, "
        "u.ical_token, COALESCE(u.created_at, CURRENT_TIMESTAMP), "
        "COALESCE(u.updated_at, CURRENT_TIMESTAMP) "
        "FROM users u WHERE u.clinic_id IS NOT NULL AND COALESCE(u.is_superuser, FALSE) = FALSE "
        "AND NOT EXISTS (SELECT 1 FROM clinic_memberships m "
        "WHERE m.user_id = u.id AND m.clinic_id = u.clinic_id)"
    ))


def downgrade() -> None:
    op.drop_table("clinic_invitations")
    op.drop_table("clinic_memberships")