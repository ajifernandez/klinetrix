"""Hide selected clinical add-ons and disable historical activations.

Revision ID: hide_clinical_addons
Revises: retire_e_signature
Create Date: 2026-12-12
"""
from alembic import op
import sqlalchemy as sa


revision = "hide_clinical_addons"
down_revision = "retire_e_signature"
branch_labels = None
depends_on = None


HIDDEN_ADDONS = ("medical_imaging", "calendar_sync", "lab_integration", "waiting_room")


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
        .where(addons.c.code.in_(HIDDEN_ADDONS))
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
            .where(clinic_addons.c.addon_code.in_(HIDDEN_ADDONS))
            .values(enabled=False)
        )


def downgrade() -> None:
    # Do not restore commercial availability or historical clinic activations.
    pass