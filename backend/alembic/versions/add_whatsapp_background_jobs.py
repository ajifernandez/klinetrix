"""Persist WhatsApp sender identity and outbound reminder queue.

Revision ID: add_whatsapp_background_jobs
Revises: add_workstation_sessions
Create Date: 2026-11-25
"""
from alembic import op
import sqlalchemy as sa


revision = "add_whatsapp_background_jobs"
down_revision = "add_workstation_sessions"
branch_labels = None
depends_on = None


def _tables():
    return set(sa.inspect(op.get_bind()).get_table_names())


def _columns(table):
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def _add_column(table, column):
    if table in _tables() and column.name not in _columns(table):
        op.add_column(table, column)


def upgrade():
    if "whatsapp_clinic_accounts" not in _tables():
        op.create_table(
            "whatsapp_clinic_accounts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False),
            sa.Column("sender_number_encrypted", sa.Text(), nullable=True),
            sa.Column("sender_name_encrypted", sa.Text(), nullable=True),
            sa.Column("state", sa.String(length=20), nullable=False, server_default="not_linked"),
            sa.Column("connected_at", sa.DateTime(), nullable=True),
            sa.Column("last_seen_at", sa.DateTime(), nullable=True),
            sa.Column("worker_lease_until", sa.DateTime(), nullable=True),
            sa.Column("worker_lease_token", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
            sa.UniqueConstraint("clinic_id", name="uq_whatsapp_clinic_account"),
        )
    if "whatsapp_message_jobs" not in _tables():
        op.create_table(
            "whatsapp_message_jobs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False),
            sa.Column("broadcast_id", sa.Integer(), sa.ForeignKey("whatsapp_broadcasts.id", ondelete="SET NULL"), nullable=True),
            sa.Column("consultation_id", sa.Integer(), sa.ForeignKey("consultations.id", ondelete="SET NULL"), nullable=True),
            sa.Column("requested_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("message_type", sa.String(length=24), nullable=False),
            sa.Column("dedupe_key", sa.String(length=160), nullable=True, unique=True),
            sa.Column("recipient_encrypted", sa.Text(), nullable=True),
            sa.Column("message_encrypted", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="queued"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
            sa.Column("available_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
            sa.Column("locked_at", sa.DateTime(), nullable=True),
            sa.Column("sent_at", sa.DateTime(), nullable=True),
            sa.Column("last_error", sa.String(length=240), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        )

    for name, table, columns in (
        ("ix_whatsapp_clinic_accounts_clinic_id", "whatsapp_clinic_accounts", ["clinic_id"]),
        ("ix_whatsapp_clinic_accounts_worker_lease_until", "whatsapp_clinic_accounts", ["worker_lease_until"]),
        ("ix_whatsapp_message_jobs_clinic_id", "whatsapp_message_jobs", ["clinic_id"]),
        ("ix_whatsapp_message_jobs_broadcast_id", "whatsapp_message_jobs", ["broadcast_id"]),
        ("ix_whatsapp_message_jobs_consultation_id", "whatsapp_message_jobs", ["consultation_id"]),
        ("ix_whatsapp_message_jobs_status", "whatsapp_message_jobs", ["status"]),
        ("ix_whatsapp_message_jobs_available_at", "whatsapp_message_jobs", ["available_at"]),
        ("ix_whatsapp_message_jobs_created_at", "whatsapp_message_jobs", ["created_at"]),
        ("ix_whatsapp_jobs_due", "whatsapp_message_jobs", ["status", "available_at"]),
        ("ix_whatsapp_jobs_clinic_status", "whatsapp_message_jobs", ["clinic_id", "status"]),
    ):
        if table in _tables() and name not in {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table)}:
            op.create_index(name, table, columns)

    _add_column("consultations", sa.Column("email_reminder_24h_sent_at", sa.DateTime(), nullable=True))
    _add_column("whatsapp_broadcasts", sa.Column("queued", sa.Integer(), server_default="0"))
    _add_column("whatsapp_broadcasts", sa.Column("skipped", sa.Integer(), server_default="0"))
    _add_column("whatsapp_broadcasts", sa.Column("status", sa.String(length=20), nullable=False, server_default="completed"))
    _add_column("whatsapp_broadcasts", sa.Column("sender_account", sa.String(length=80), nullable=True))

    if "consultations" in _tables() and {"email_reminder_24h_sent_at", "reminder_24h_sent_at"}.issubset(_columns("consultations")):
        op.execute(
            "UPDATE consultations SET email_reminder_24h_sent_at = reminder_24h_sent_at "
            "WHERE email_reminder_24h_sent_at IS NULL AND reminder_24h_sent_at IS NOT NULL"
        )


def downgrade():
    tables = _tables()
    for table in ("whatsapp_message_jobs", "whatsapp_clinic_accounts"):
        if table in tables:
            op.drop_table(table)
    for table, columns in (
        ("whatsapp_broadcasts", ("sender_account", "status", "skipped", "queued")),
        ("consultations", ("email_reminder_24h_sent_at",)),
    ):
        if table in _tables():
            for name in columns:
                if name in _columns(table):
                    op.drop_column(table, name)