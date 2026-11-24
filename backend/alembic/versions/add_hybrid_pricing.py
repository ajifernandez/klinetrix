"""Add workstation-based hybrid pricing fields.

Revision ID: add_hybrid_pricing
Revises: a1b2c3d4e5f6, add_custom_fields_cr, add_payment_method
Create Date: 2026-11-24
"""
from alembic import op
import sqlalchemy as sa


revision = "add_hybrid_pricing"
down_revision = ("a1b2c3d4e5f6", "add_custom_fields_cr", "add_payment_method")
branch_labels = None
depends_on = None


def _add_column_if_missing(table: str, column: sa.Column) -> None:
    inspector = sa.inspect(op.get_bind())
    if table in inspector.get_table_names() and column.name not in {
        item["name"] for item in inspector.get_columns(table)
    }:
        op.add_column(table, column)


def upgrade() -> None:
    _add_column_if_missing(
        "plans",
        sa.Column("included_workstations", sa.Integer(), nullable=False, server_default="1"),
    )
    _add_column_if_missing(
        "plans",
        sa.Column("excess_workstation_price", sa.Numeric(10, 2), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        "plans",
        sa.Column("pricing_version", sa.Integer(), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        "clinics",
        sa.Column("billable_workstations", sa.Integer(), nullable=False, server_default="1"),
    )
    _add_column_if_missing("clinic_plan_overrides", sa.Column("included_workstations", sa.Integer(), nullable=True))
    _add_column_if_missing(
        "clinic_plan_overrides",
        sa.Column("excess_workstation_price", sa.Numeric(10, 2), nullable=True),
    )


def downgrade() -> None:
    for table, column in (
        ("clinic_plan_overrides", "excess_workstation_price"),
        ("clinic_plan_overrides", "included_workstations"),
        ("clinics", "billable_workstations"),
        ("plans", "pricing_version"),
        ("plans", "excess_workstation_price"),
        ("plans", "included_workstations"),
    ):
        inspector = sa.inspect(op.get_bind())
        if table in inspector.get_table_names() and column in {
            item["name"] for item in inspector.get_columns(table)
        }:
            op.drop_column(table, column)