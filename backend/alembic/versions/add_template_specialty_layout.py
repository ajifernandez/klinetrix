"""Add specialty and layout_config to clinical_templates

These columns enable specialty-specific visual profiles: each specialty can
have a template with a `layout_config` JSON that defines which summary sections
and note form fields to display in the patient detail view.

Idempotent: safe to re-run when AUTO_CREATE_TABLES has already created columns.

Revision ID: add_template_specialty_layout
Revises: add_addon_tables
Create Date: 2026-11-22 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_template_specialty_layout'
down_revision = 'add_addon_tables'
branch_labels = None
depends_on = None


def _column_exists(table: str, column: str) -> bool:
    """Check if a column exists in a table."""
    from sqlalchemy import inspect
    conn = op.get_bind()
    inspector = inspect(conn)
    return column in [c['name'] for c in inspector.get_columns(table)]


def upgrade():
    connection = op.get_bind()

    # Add specialty column
    if not _column_exists("clinical_templates", "specialty"):
        try:
            op.add_column(
                "clinical_templates",
                sa.Column("specialty", sa.String(100), nullable=True, index=True)
            )
        except Exception:
            connection.rollback()

    # Add layout_config column (JSONB for PostgreSQL, JSON fallback)
    if not _column_exists("clinical_templates", "layout_config"):
        try:
            # Try JSONB first (PostgreSQL), fall back to JSON
            try:
                op.add_column(
                    "clinical_templates",
                    sa.Column("layout_config", sa.dialects.postgresql.JSONB, nullable=True)
                )
            except Exception:
                connection.rollback()
                if not _column_exists("clinical_templates", "layout_config"):
                    op.add_column(
                        "clinical_templates",
                        sa.Column("layout_config", sa.JSON, nullable=True)
                    )
        except Exception:
            connection.rollback()


def downgrade():
    connection = op.get_bind()
    if _column_exists("clinical_templates", "layout_config"):
        try:
            op.drop_column("clinical_templates", "layout_config")
        except Exception:
            connection.rollback()
    if _column_exists("clinical_templates", "specialty"):
        try:
            op.drop_column("clinical_templates", "specialty")
        except Exception:
            connection.rollback()
