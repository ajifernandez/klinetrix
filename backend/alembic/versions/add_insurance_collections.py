"""add insurance_collections table

Revision ID: add_insurance_coll
Revises: add_private_cons_rates
Create Date: 2026-11-23
"""
from alembic import op
import sqlalchemy as sa

revision = "add_insurance_coll"
down_revision = None
branch_labels = None
depends_on = ("add_custom_fields_cr", "add_payment_method")


def upgrade():
    # Check if table already exists (idempotent)
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if "insurance_collections" in inspector.get_table_names():
        return

    op.create_table(
        "insurance_collections",
        sa.Column("id", sa.Integer, primary_key=True, index=True),
        sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=False, index=True),
        sa.Column("insurer_id", sa.Integer, sa.ForeignKey("insurance_providers.id"), nullable=True, index=True),
        sa.Column("consultation_id", sa.Integer, sa.ForeignKey("consultations.id"), nullable=False, index=True),
        sa.Column("collection_date", sa.Date, nullable=False),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("reference", sa.String(100), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=True),
    )


def downgrade():
    op.drop_table("insurance_collections")
