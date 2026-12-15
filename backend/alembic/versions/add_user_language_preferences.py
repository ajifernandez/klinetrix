"""Persist language preferences for clinic users and patient portal accounts."""

from alembic import op
import sqlalchemy as sa


revision = "user_language_preferences"
down_revision = "patient_secondary_phone"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("users", "patients"):
        op.add_column(
            table,
            sa.Column(
                "preferred_language",
                sa.String(length=2),
                nullable=False,
                server_default="es",
            ),
        )


def downgrade():
    for table in ("patients", "users"):
        op.drop_column(table, "preferred_language")