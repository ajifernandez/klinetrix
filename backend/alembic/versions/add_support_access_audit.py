"""Add explicit clinic support-access sessions and audit linkage.

Revision ID: add_support_access_audit
Revises: add_clinic_memberships
Create Date: 2026-11-30
"""
from alembic import op
import sqlalchemy as sa


revision = "add_support_access_audit"
down_revision = "add_clinic_memberships"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "impersonation_sessions" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("impersonation_sessions")}
        if "mode" not in columns:
            op.add_column(
                "impersonation_sessions",
                sa.Column("mode", sa.String(length=24), nullable=False, server_default="impersonation"),
            )
        if "expires_at" not in columns:
            op.add_column("impersonation_sessions", sa.Column("expires_at", sa.DateTime(), nullable=True))

    inspector = sa.inspect(op.get_bind())
    if "audit_logs" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("audit_logs")}
        if "support_access_session_id" not in columns:
            op.add_column(
                "audit_logs",
                sa.Column(
                    "support_access_session_id",
                    sa.Integer(),
                    sa.ForeignKey("impersonation_sessions.id"),
                    nullable=True,
                ),
            )
        indexes = {index["name"] for index in inspector.get_indexes("audit_logs")}
        if "ix_audit_logs_support_access_session_id" not in indexes:
            op.create_index(
                "ix_audit_logs_support_access_session_id",
                "audit_logs",
                ["support_access_session_id"],
            )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "audit_logs" in inspector.get_table_names():
        indexes = {index["name"] for index in inspector.get_indexes("audit_logs")}
        if "ix_audit_logs_support_access_session_id" in indexes:
            op.drop_index("ix_audit_logs_support_access_session_id", table_name="audit_logs")
        columns = {column["name"] for column in inspector.get_columns("audit_logs")}
        if "support_access_session_id" in columns:
            op.drop_column("audit_logs", "support_access_session_id")

    if "impersonation_sessions" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("impersonation_sessions")}
        if "expires_at" in columns:
            op.drop_column("impersonation_sessions", "expires_at")
        if "mode" in columns:
            op.drop_column("impersonation_sessions", "mode")