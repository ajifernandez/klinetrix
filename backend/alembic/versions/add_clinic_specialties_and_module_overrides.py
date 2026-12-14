"""Add composable clinic profiles and module overrides."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.core.clinic_config import (
    ALL_MODULES,
    ClinicType,
    module_overrides_for_modules,
)


revision = "clinic_specialties_overrides"
down_revision = "schema_v1"
branch_labels = None
depends_on = None


JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "clinics" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("clinics")}
    if "clinic_specialties" not in columns:
        op.add_column(
            "clinics",
            sa.Column("clinic_specialties", JSON_TYPE, nullable=False, server_default=sa.text("'[]'")),
        )
    if "module_overrides" not in columns:
        op.add_column(
            "clinics",
            sa.Column("module_overrides", JSON_TYPE, nullable=False, server_default=sa.text("'{}'")),
        )

    clinics = sa.table(
        "clinics",
        sa.column("id", sa.Integer()),
        sa.column("clinic_type", sa.String(length=32)),
        sa.column("enabled_modules", JSON_TYPE),
        sa.column("clinic_specialties", JSON_TYPE),
        sa.column("module_overrides", JSON_TYPE),
    )
    rows = bind.execute(
        sa.select(clinics.c.id, clinics.c.clinic_type, clinics.c.enabled_modules)
    ).mappings().all()
    for row in rows:
        clinic_type = row["clinic_type"] or ClinicType.GENERAL_MEDICINE.value
        if clinic_type not in {item.value for item in ClinicType}:
            clinic_type = ClinicType.GENERAL_MEDICINE.value
        specialties = [] if clinic_type == ClinicType.POLYCLINIC.value else [clinic_type]
        effective_modules = list(row["enabled_modules"] or [])
        known_modules = [module for module in effective_modules if module in ALL_MODULES]
        overrides = module_overrides_for_modules(specialties, known_modules, clinic_type)
        bind.execute(
            clinics.update()
            .where(clinics.c.id == row["id"])
            .values(
                clinic_type=clinic_type,
                clinic_specialties=specialties,
                module_overrides=overrides,
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "clinics" not in sa.inspect(bind).get_table_names():
        return
    columns = {column["name"] for column in sa.inspect(bind).get_columns("clinics")}
    if "module_overrides" in columns:
        op.drop_column("clinics", "module_overrides")
    if "clinic_specialties" in columns:
        op.drop_column("clinics", "clinic_specialties")