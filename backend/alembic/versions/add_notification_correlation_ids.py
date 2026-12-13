"""Add opaque notification correlation IDs to legacy WhatsApp records.

Revision ID: add_notification_correlation_ids
Revises: add_notification_deliveries
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa


revision = "add_notification_correlation_ids"
down_revision = "add_notification_deliveries"
branch_labels = None
depends_on = None


TABLE_COLUMNS = {
    "whatsapp_broadcasts": {
        "notification_group_id": sa.String(length=36),
    },
    "whatsapp_message_jobs": {
        "notification_delivery_id": sa.String(length=36),
        "source_event_id": sa.String(length=36),
    },
}
INDEXES = (
    ("ix_whatsapp_broadcasts_notification_group_id", "whatsapp_broadcasts", "notification_group_id"),
    ("ix_whatsapp_message_jobs_notification_delivery_id", "whatsapp_message_jobs", "notification_delivery_id"),
    ("ix_whatsapp_message_jobs_source_event_id", "whatsapp_message_jobs", "source_event_id"),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    for table_name, columns in TABLE_COLUMNS.items():
        if table_name not in tables:
            continue
        existing_columns = {
            column["name"] for column in inspector.get_columns(table_name)
        }
        for column_name, column_type in columns.items():
            if column_name not in existing_columns:
                op.add_column(
                    table_name,
                    sa.Column(column_name, column_type, nullable=True),
                )

    for index_name, table_name, column_name in INDEXES:
        if table_name not in tables:
            continue
        existing_indexes = {
            index["name"] for index in sa.inspect(bind).get_indexes(table_name)
        }
        if index_name not in existing_indexes:
            op.create_index(index_name, table_name, [column_name])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    for index_name, table_name, _ in INDEXES:
        if table_name in tables:
            existing_indexes = {
                index["name"] for index in sa.inspect(bind).get_indexes(table_name)
            }
            if index_name in existing_indexes:
                op.drop_index(index_name, table_name=table_name)

    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    for table_name, columns in TABLE_COLUMNS.items():
        if table_name not in tables:
            continue
        existing_columns = {
            column["name"] for column in inspector.get_columns(table_name)
        }
        for column_name in columns:
            if column_name in existing_columns:
                op.drop_column(table_name, column_name)