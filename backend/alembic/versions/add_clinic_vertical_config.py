"""Add clinic vertical and enabled feature modules."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.core.clinic_config import default_modules_for


revision = "clinic_vertical_config"
down_revision = "merge_tanita_heads"
branch_labels = None
depends_on = None


JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "clinics" in tables:
        columns = {column["name"] for column in inspector.get_columns("clinics")}
        if "clinic_type" not in columns:
            op.add_column(
                "clinics",
                sa.Column(
                    "clinic_type",
                    sa.String(length=32),
                    nullable=False,
                    server_default="general_medicine",
                ),
            )
        if "enabled_modules" not in columns:
            op.add_column(
                "clinics",
                sa.Column(
                    "enabled_modules",
                    JSON_TYPE,
                    nullable=False,
                    server_default=sa.text("'[]'"),
                ),
            )
        clinics = sa.table(
            "clinics",
            sa.column("clinic_type", sa.String(length=32)),
            sa.column("enabled_modules", JSON_TYPE),
        )
        bind.execute(
            clinics.update()
            .where(clinics.c.enabled_modules == [])
            .values(
                clinic_type="general_medicine",
                enabled_modules=default_modules_for("general_medicine"),
            )
        )

    if "demo_requests" in tables:
        columns = {
            column["name"] for column in sa.inspect(bind).get_columns("demo_requests")
        }
        if "clinic_type" not in columns:
            op.add_column(
                "demo_requests",
                sa.Column(
                    "clinic_type",
                    sa.String(length=32),
                    nullable=False,
                    server_default="general_medicine",
                ),
            )


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "demo_requests" in tables:
        columns = {
            column["name"] for column in sa.inspect(bind).get_columns("demo_requests")
        }
        if "clinic_type" in columns:
            op.drop_column("demo_requests", "clinic_type")
    if "clinics" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("clinics")}
        if "enabled_modules" in columns:
            op.drop_column("clinics", "enabled_modules")
        if "clinic_type" in columns:
            op.drop_column("clinics", "clinic_type")