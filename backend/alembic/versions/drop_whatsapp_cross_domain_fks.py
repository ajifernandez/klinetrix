"""Remove legacy WhatsApp foreign keys while retaining opaque ID columns.

Revision ID: drop_whatsapp_cross_domain_fks
Revises: add_notify_outcomes
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa


revision = "drop_whatsapp_cross_domain_fks"
down_revision = "add_notify_outcomes"
branch_labels = None
depends_on = None


FOREIGN_KEYS = {
    "whatsapp_broadcasts": (
        (
            "fk_whatsapp_broadcasts_clinic_id_clinics",
            ["clinic_id"],
            "clinics",
            ["id"],
            None,
        ),
        (
            "fk_whatsapp_broadcasts_user_id_users",
            ["user_id"],
            "users",
            ["id"],
            None,
        ),
    ),
    "whatsapp_clinic_accounts": (
        (
            "fk_whatsapp_clinic_accounts_clinic_id_clinics",
            ["clinic_id"],
            "clinics",
            ["id"],
            "CASCADE",
        ),
    ),
    "whatsapp_message_jobs": (
        (
            "fk_whatsapp_message_jobs_clinic_id_clinics",
            ["clinic_id"],
            "clinics",
            ["id"],
            "CASCADE",
        ),
        (
            "fk_whatsapp_message_jobs_broadcast_id_whatsapp_broadcasts",
            ["broadcast_id"],
            "whatsapp_broadcasts",
            ["id"],
            "SET NULL",
        ),
        (
            "fk_whatsapp_message_jobs_consultation_id_consultations",
            ["consultation_id"],
            "consultations",
            ["id"],
            "SET NULL",
        ),
        (
            "fk_whatsapp_message_jobs_requested_by_user_id_users",
            ["requested_by_user_id"],
            "users",
            ["id"],
            "SET NULL",
        ),
    ),
}
NAMING_CONVENTION = {
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"
}


def _generated_name(table_name: str, fk: dict) -> str:
    return (
        "fk_"
        + table_name
        + "_"
        + fk["constrained_columns"][0]
        + "_"
        + fk["referred_table"]
    )


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    for table_name in FOREIGN_KEYS:
        if table_name not in tables:
            continue
        foreign_keys = inspector.get_foreign_keys(table_name)
        if not foreign_keys:
            continue
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table(
                table_name,
                recreate="always",
                naming_convention=NAMING_CONVENTION,
            ) as batch:
                for foreign_key in foreign_keys:
                    batch.drop_constraint(
                        foreign_key.get("name") or _generated_name(table_name, foreign_key),
                        type_="foreignkey",
                    )
        else:
            for foreign_key in foreign_keys:
                if foreign_key.get("name"):
                    op.drop_constraint(
                        foreign_key["name"], table_name, type_="foreignkey"
                    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    for table_name, constraints in FOREIGN_KEYS.items():
        if table_name not in tables:
            continue
        current = inspector.get_foreign_keys(table_name)
        current_columns = {
            tuple(foreign_key["constrained_columns"]) for foreign_key in current
        }
        missing = [
            constraint
            for constraint in constraints
            if tuple(constraint[1]) not in current_columns
        ]
        if not missing:
            continue
        with op.batch_alter_table(table_name) as batch:
            for name, local_columns, referred_table, referred_columns, ondelete in missing:
                batch.create_foreign_key(
                    name,
                    referred_table,
                    local_columns,
                    referred_columns,
                    ondelete=ondelete,
                )