"""Persist personal clinical view layouts per clinician and clinic.

Revision ID: clinic_layout_prefs
Revises: sellable_addon_catalog
Create Date: 2026-12-02
"""

import sqlalchemy as sa

from alembic import op

revision = "clinic_layout_prefs"
down_revision = "sellable_addon_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "clinical_layout_preferences" in sa.inspect(bind).get_table_names():
        return
    op.create_table(
        "clinical_layout_preferences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "clinic_id",
            sa.Integer(),
            sa.ForeignKey("clinics.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("preferences", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "user_id", "clinic_id", name="uq_clinical_layout_user_clinic"
        ),
    )
    op.create_index(
        "ix_clinical_layout_preferences_user_id",
        "clinical_layout_preferences",
        ["user_id"],
    )
    op.create_index(
        "ix_clinical_layout_preferences_clinic_id",
        "clinical_layout_preferences",
        ["clinic_id"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    if "clinical_layout_preferences" not in sa.inspect(bind).get_table_names():
        return
    op.drop_index(
        "ix_clinical_layout_preferences_clinic_id",
        table_name="clinical_layout_preferences",
    )
    op.drop_index(
        "ix_clinical_layout_preferences_user_id",
        table_name="clinical_layout_preferences",
    )
    op.drop_table("clinical_layout_preferences")
