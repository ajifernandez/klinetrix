"""Add idempotent domain-result processing and pending reminder markers.

Revision ID: add_notify_outcomes
Revises: add_notification_correlation_ids
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa


revision = "add_notify_outcomes"
down_revision = "add_notification_correlation_ids"
branch_labels = None
depends_on = None


PENDING_MARKERS = (
    "email_reminder_24h_queued_at",
    "reminder_24h_queued_at",
    "reminder_1h_queued_at",
    "whatsapp_last_queued_at",
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "processed_domain_events" not in set(inspector.get_table_names()):
        op.create_table(
            "processed_domain_events",
            sa.Column("consumer_name", sa.String(length=80), nullable=False),
            sa.Column("event_id", sa.String(length=36), nullable=False),
            sa.Column(
                "processed_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.PrimaryKeyConstraint("consumer_name", "event_id"),
        )

    inspector = sa.inspect(bind)
    if "consultations" in set(inspector.get_table_names()):
        existing_columns = {
            column["name"] for column in inspector.get_columns("consultations")
        }
        for column_name in PENDING_MARKERS:
            if column_name not in existing_columns:
                op.add_column(
                    "consultations",
                    sa.Column(column_name, sa.DateTime(), nullable=True),
                )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "consultations" in set(inspector.get_table_names()):
        existing_columns = {
            column["name"] for column in inspector.get_columns("consultations")
        }
        for column_name in reversed(PENDING_MARKERS):
            if column_name in existing_columns:
                op.drop_column("consultations", column_name)

    if "processed_domain_events" in set(sa.inspect(bind).get_table_names()):
        op.drop_table("processed_domain_events")