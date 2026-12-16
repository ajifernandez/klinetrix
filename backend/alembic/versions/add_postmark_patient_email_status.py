"""Track patient email delivery/suppression state and Postmark webhook idempotency."""

from alembic import op
import sqlalchemy as sa


revision = "postmark_patient_delivery_status"
down_revision = "remove_retired_addons"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "patients",
        sa.Column("email_delivery_status", sa.String(length=20), nullable=False, server_default="unknown"),
    )
    for column in (
        sa.Column("email_last_delivered_at", sa.DateTime(), nullable=True),
        sa.Column("email_bounced_at", sa.DateTime(), nullable=True),
        sa.Column("email_bounce_type", sa.String(length=48), nullable=True),
        sa.Column("email_complained_at", sa.DateTime(), nullable=True),
        sa.Column("email_suppressed_at", sa.DateTime(), nullable=True),
        sa.Column("email_suppression_reason", sa.String(length=32), nullable=True),
        sa.Column("email_suppression_email_hash", sa.String(length=64), nullable=True),
    ):
        op.add_column("patients", column)
    op.create_index(
        "ix_patients_email_suppression_email_hash",
        "patients",
        ["email_suppression_email_hash"],
    )
    op.create_table(
        "postmark_webhook_receipts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_key", sa.String(length=64), nullable=False),
        sa.Column("message_id", sa.String(length=128), nullable=False),
        sa.Column("record_type", sa.String(length=32), nullable=False),
        sa.Column("trace_id", sa.String(length=128), nullable=True),
        sa.Column("received_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("event_key", name="uq_postmark_webhook_event_key"),
    )
    op.create_index("ix_postmark_webhook_receipts_message_id", "postmark_webhook_receipts", ["message_id"])


def downgrade():
    op.drop_index("ix_postmark_webhook_receipts_message_id", table_name="postmark_webhook_receipts")
    op.drop_table("postmark_webhook_receipts")
    op.drop_index("ix_patients_email_suppression_email_hash", table_name="patients")
    for column in (
        "email_suppression_email_hash",
        "email_suppression_reason",
        "email_suppressed_at",
        "email_complained_at",
        "email_bounce_type",
        "email_bounced_at",
        "email_last_delivered_at",
        "email_delivery_status",
    ):
        op.drop_column("patients", column)