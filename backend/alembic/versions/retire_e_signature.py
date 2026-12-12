"""Hide the e-signature add-on from clinics and disable historical activations.

Revision ID: retire_e_signature
Revises: add_livekit_video_rooms
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa


revision = "retire_e_signature"
down_revision = "add_livekit_video_rooms"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "addons" not in tables:
        return

    addons = sa.table(
        "addons",
        sa.column("code", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("released", sa.Boolean()),
    )
    bind.execute(
        sa.update(addons)
        .where(addons.c.code == "e_signature")
        .values(is_active=False, released=False)
    )

    if "clinic_addons" in tables:
        clinic_addons = sa.table(
            "clinic_addons",
            sa.column("addon_code", sa.String()),
            sa.column("enabled", sa.Boolean()),
        )
        bind.execute(
            sa.update(clinic_addons)
            .where(clinic_addons.c.addon_code == "e_signature")
            .values(enabled=False)
        )


def downgrade() -> None:
    # Do not restore commercial availability or historical clinic activations.
    pass