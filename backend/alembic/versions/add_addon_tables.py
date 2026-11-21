"""Add add-on tables: addons, clinic_addons, addon_usage, plan_change_log

These tables power the platform add-on system: superadmin manages a catalog
(Addon), enables add-ons per clinic (ClinicAddon), and metered consumption
is tracked (AddonUsage). Commercial changes are audited (PlanChangeLog).

Idempotent: safe to re-run when AUTO_CREATE_TABLES has already created tables.

Revision ID: add_addon_tables
Revises: add_phase2_phase3_tables
Create Date: 2026-11-21 21:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_addon_tables'
down_revision = 'add_phase2_phase3_tables'
branch_labels = None
depends_on = None


def _safe_execute(func, *args, **kwargs):
    """Execute a function and rollback the connection on failure."""
    try:
        func(*args, **kwargs)
    except Exception:
        connection = op.get_bind()
        connection.rollback()


def upgrade():
    # ─── Addon Catalog ──────────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "addons",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("code", sa.String(60), unique=True, nullable=False, index=True),
                sa.Column("name", sa.String(120), nullable=False),
                sa.Column("description", sa.Text, nullable=True),
                sa.Column("monthly_price", sa.Numeric(10, 2), nullable=False, server_default="0.0"),
                sa.Column("pricing_model", sa.String(20), nullable=False, server_default="flat"),
                sa.Column("included_units", sa.Integer, nullable=True),
                sa.Column("unit_price", sa.Numeric(10, 4), nullable=True),
                sa.Column("unit_label", sa.String(30), nullable=True),
                sa.Column("is_active", sa.Boolean, server_default="true"),
                sa.Column("released", sa.Boolean, server_default="true"),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_addons_id", "addons", ["id"]),
            op.create_index("ix_addons_code", "addons", ["code"], unique=True),
        )
    )

    # ─── Clinic Addon Activations ───────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "clinic_addons",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=False, index=True),
                sa.Column("addon_code", sa.String(60), sa.ForeignKey("addons.code"), nullable=False, index=True),
                sa.Column("enabled", sa.Boolean, server_default="true", nullable=False),
                sa.Column("custom_price", sa.Numeric(10, 2), nullable=True),
                sa.Column("quantity", sa.Integer, nullable=True, server_default="1"),
                sa.Column("config", sa.Text, nullable=True),
                sa.Column("activated_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("expires_at", sa.DateTime, nullable=True),
                sa.Column("notes", sa.Text, nullable=True),
            ),
            op.create_index("ix_clinic_addons_id", "clinic_addons", ["id"]),
            op.create_index("ix_clinic_addons_clinic_id", "clinic_addons", ["clinic_id"]),
            op.create_index("ix_clinic_addons_addon_code", "clinic_addons", ["addon_code"]),
            op.create_unique_constraint("uq_clinic_addon", "clinic_addons", ["clinic_id", "addon_code"]),
        )
    )

    # ─── Addon Usage (metered consumption) ──────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "addon_usage",
                sa.Column("id", sa.Integer, primary_key=True),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=False, index=True),
                sa.Column("addon_code", sa.String(60), nullable=False, index=True),
                sa.Column("month", sa.String(7), nullable=False),
                sa.Column("units", sa.Integer, nullable=False, server_default="0"),
            ),
            op.create_index("ix_addon_usage_id", "addon_usage", ["id"]),
            op.create_index("ix_addon_usage_clinic_id", "addon_usage", ["clinic_id"]),
            op.create_index("ix_addon_usage_addon_code", "addon_usage", ["addon_code"]),
            op.create_unique_constraint("uq_addon_usage", "addon_usage", ["clinic_id", "addon_code", "month"]),
        )
    )

    # ─── Plan Change Log (audit trail) ──────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "plan_change_log",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=False, index=True),
                sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
                sa.Column("user_email", sa.String, nullable=True),
                sa.Column("action", sa.String(40), nullable=False),
                sa.Column("detail", sa.Text, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()"), index=True),
            ),
            op.create_index("ix_plan_change_log_id", "plan_change_log", ["id"]),
            op.create_index("ix_plan_change_log_clinic_id", "plan_change_log", ["clinic_id"]),
            op.create_index("ix_plan_change_log_created_at", "plan_change_log", ["created_at"]),
        )
    )


def downgrade():
    op.drop_table("plan_change_log")
    op.drop_table("addon_usage")
    op.drop_table("clinic_addons")
    op.drop_table("addons")
