"""Add encrypted longitudinal nutrition assessments."""

from alembic import op
import sqlalchemy as sa


revision = "nutrition_assessment_records"
down_revision = "demo_request_specialties"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "nutrition_assessments" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "nutrition_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"), nullable=False),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column(
            "tanita_measurement_id",
            sa.Integer(),
            sa.ForeignKey("tanita_measurements.id"),
            nullable=True,
        ),
        sa.Column("assessment_type", sa.String(length=16), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dietary_pattern", sa.Text(), nullable=True),
        sa.Column("goals", sa.Text(), nullable=False),
        sa.Column("professional_notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "assessment_type IN ('initial', 'follow_up')",
            name="ck_nutrition_assessments_type",
        ),
    )
    op.create_index(
        "ix_nutrition_assessments_clinic_patient_recorded_at",
        "nutrition_assessments",
        ["clinic_id", "patient_id", "recorded_at"],
    )


def downgrade() -> None:
    if "nutrition_assessments" not in sa.inspect(op.get_bind()).get_table_names():
        return
    op.drop_index(
        "ix_nutrition_assessments_clinic_patient_recorded_at",
        table_name="nutrition_assessments",
    )
    op.drop_table("nutrition_assessments")