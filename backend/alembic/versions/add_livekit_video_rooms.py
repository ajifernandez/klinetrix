"""Add provider-neutral room fields for optional self-hosted LiveKit.

Revision ID: add_livekit_video_rooms
Revises: clinic_layout_prefs
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = "add_livekit_video_rooms"
down_revision = "clinic_layout_prefs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("consultations", sa.Column("video_provider", sa.String(length=20), nullable=True))
    op.add_column("consultations", sa.Column("video_room_name", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("consultations", "video_room_name")
    op.drop_column("consultations", "video_provider")