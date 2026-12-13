"""Add isolated notification delivery state without cross-domain foreign keys.

Revision ID: add_notification_deliveries
Revises: add_event_outbox
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa


revision = "add_notification_deliveries"
down_revision = "add_event_outbox"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "notification_deliveries" not in set(inspector.get_table_names()):
        op.create_table(
            "notification_deliveries",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("tenant_id", sa.String(length=128), nullable=False),
            sa.Column("request_id", sa.String(length=128), nullable=False),
            sa.Column("source_event_id", sa.String(length=36), nullable=False),
            sa.Column("source_event_type", sa.String(length=100), nullable=False),
            sa.Column("appointment_id", sa.String(length=36), nullable=True),
            sa.Column("reminder_kind", sa.String(length=20), nullable=True),
            sa.Column("notification_group_id", sa.String(length=36), nullable=True),
            sa.Column("idempotency_key", sa.String(length=180), nullable=False),
            sa.Column("channel", sa.String(length=20), nullable=False),
            sa.Column("template_key", sa.String(length=64), nullable=False),
            sa.Column("recipient_encrypted", sa.Text(), nullable=True),
            sa.Column("recipient_label_encrypted", sa.Text(), nullable=True),
            sa.Column("payload_encrypted", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="queued"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
            sa.Column("available_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("locked_at", sa.DateTime(), nullable=True),
            sa.Column("sent_at", sa.DateTime(), nullable=True),
            sa.Column("provider", sa.String(length=80), nullable=True),
            sa.Column("provider_message_id", sa.String(length=160), nullable=True),
            sa.Column("last_error", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "source_event_id", "channel", name="uq_notification_source_channel"
            ),
            sa.UniqueConstraint(
                "idempotency_key", name="uq_notification_idempotency_key"
            ),
        )

    inspector = sa.inspect(bind)
    existing_indexes = {
        index["name"] for index in inspector.get_indexes("notification_deliveries")
    }
    indexes = (
        ("ix_notification_deliveries_due", ["status", "available_at"]),
        ("ix_notification_deliveries_tenant_created", ["tenant_id", "created_at"]),
        ("ix_notification_deliveries_group_id", ["notification_group_id"]),
        ("ix_notification_deliveries_appointment_id", ["appointment_id"]),
        ("ix_notification_deliveries_status", ["status"]),
        ("ix_notification_deliveries_available_at", ["available_at"]),
        ("ix_notification_deliveries_created_at", ["created_at"]),
    )
    for index_name, columns in indexes:
        if index_name not in existing_indexes:
            op.create_index(index_name, "notification_deliveries", columns)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "notification_deliveries" not in set(inspector.get_table_names()):
        return
    index_names = {
        index["name"] for index in inspector.get_indexes("notification_deliveries")
    }
    for index_name in (
        "ix_notification_deliveries_created_at",
        "ix_notification_deliveries_available_at",
        "ix_notification_deliveries_status",
        "ix_notification_deliveries_tenant_created",
        "ix_notification_deliveries_due",
        "ix_notification_deliveries_group_id",
        "ix_notification_deliveries_appointment_id",
    ):
        if index_name in index_names:
            op.drop_index(index_name, table_name="notification_deliveries")
    op.drop_table("notification_deliveries")