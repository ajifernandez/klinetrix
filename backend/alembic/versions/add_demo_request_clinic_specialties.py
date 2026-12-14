"""Persist requested disciplines on demo leads."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "demo_request_specialties"
down_revision = "clinic_specialties_overrides"
branch_labels = None
depends_on = None


JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "demo_requests" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("demo_requests")}
    if "clinic_specialties" in columns:
        return

    op.add_column(
        "demo_requests",
        sa.Column(
            "clinic_specialties",
            JSON_TYPE,
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )
    leads = sa.table(
        "demo_requests",
        sa.column("id", sa.Integer()),
        sa.column("clinic_type", sa.String(length=32)),
        sa.column("clinic_specialties", JSON_TYPE),
    )
    for row in bind.execute(sa.select(leads.c.id, leads.c.clinic_type)).mappings().all():
        clinic_type = row["clinic_type"] or "general_medicine"
        specialties = [] if clinic_type == "polyclinic" else [clinic_type]
        bind.execute(
            leads.update()
            .where(leads.c.id == row["id"])
            .values(clinic_specialties=specialties)
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "demo_requests" not in sa.inspect(bind).get_table_names():
        return
    columns = {column["name"] for column in sa.inspect(bind).get_columns("demo_requests")}
    if "clinic_specialties" in columns:
        op.drop_column("demo_requests", "clinic_specialties")