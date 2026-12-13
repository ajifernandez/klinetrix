"""Add durable, tenant-scoped event outbox storage.

Revision ID: add_event_outbox
Revises: add_cash_register_recon
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa


revision = "add_event_outbox"
down_revision = "add_cash_register_recon"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "outbox_events" not in tables:
        op.create_table(
            "outbox_events",
            sa.Column("event_id", sa.String(length=36), nullable=False),
            sa.Column("event_type", sa.String(length=100), nullable=False),
            sa.Column("schema_version", sa.Integer(), nullable=False),
            sa.Column("tenant_id", sa.String(length=128), nullable=False),
            sa.Column("request_id", sa.String(length=128), nullable=False),
            sa.Column("envelope", sa.JSON(), nullable=False),
            sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
            sa.Column(
                "next_attempt_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_error", sa.String(length=128), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("event_id"),
        )
        tables.add("outbox_events")

    indexes = (
        (
            "ix_outbox_events_pending",
            ["published_at", "next_attempt_at", "created_at"],
        ),
        ("ix_outbox_events_published_at", ["published_at"]),
    )
    existing_indexes = {
        index["name"] for index in inspector.get_indexes("outbox_events")
    }
    for index_name, columns in indexes:
        if index_name not in existing_indexes:
            op.create_index(index_name, "outbox_events", columns)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "outbox_events" not in set(inspector.get_table_names()):
        return
    index_names = {index["name"] for index in inspector.get_indexes("outbox_events")}
    for index_name in ("ix_outbox_events_published_at", "ix_outbox_events_pending"):
        if index_name in index_names:
            op.drop_index(index_name, table_name="outbox_events")
    op.drop_table("outbox_events")