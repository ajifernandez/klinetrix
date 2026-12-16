"""Remove the retired prescriptions module from clinic configuration.

Historical prescription records remain available for patient data exports.
"""

from alembic import op
import sqlalchemy as sa


revision = "retire_prescriptions_module"
down_revision = "encrypt_clinic_postmark_tokens"
branch_labels = None
depends_on = None


def _without_retired_module(values):
    if not isinstance(values, list):
        return values
    return [value for value in values if value != "prescriptions"]


def upgrade():
    connection = op.get_bind()
    clinics = sa.Table("clinics", sa.MetaData(), autoload_with=connection)
    rows = connection.execute(
        sa.select(
            clinics.c.id,
            clinics.c.enabled_modules,
            clinics.c.module_overrides,
        )
    ).mappings().all()

    for row in rows:
        enabled_modules = _without_retired_module(row["enabled_modules"])
        module_overrides = row["module_overrides"]
        if isinstance(module_overrides, dict):
            module_overrides = {
                key: _without_retired_module(value) if key in ("enabled", "disabled") else value
                for key, value in module_overrides.items()
            }
        else:
            module_overrides = {"enabled": [], "disabled": []}
        if (
            enabled_modules != row["enabled_modules"]
            or module_overrides != row["module_overrides"]
        ):
            connection.execute(
                sa.update(clinics)
                .where(clinics.c.id == row["id"])
                .values(
                    enabled_modules=enabled_modules,
                    module_overrides=module_overrides,
                )
            )


def downgrade():
    raise RuntimeError(
        "The prescriptions module is retired; restoring its clinic activation state requires a product decision."
    )