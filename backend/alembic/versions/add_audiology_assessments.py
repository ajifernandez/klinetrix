"""Add encrypted seriated audiology assessments."""

from alembic import op
import sqlalchemy as sa


revision = "audiology_assessment_records"
down_revision = "therapy_episode_workflows"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "audiology_assessments" in sa.inspect(op.get_bind()).get_table_names():
        return
    op.create_table(
        "audiology_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"), nullable=False),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
        sa.Column(
            "clinical_document_id",
            sa.Integer(),
            sa.ForeignKey("clinical_documents.id"),
            nullable=True,
        ),
        sa.Column("performed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("test_type", sa.String(length=24), nullable=False),
        sa.Column("threshold_unit", sa.String(length=16), nullable=False, server_default="dB HL"),
        sa.Column("thresholds", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=24), nullable=False),
        sa.Column("provenance", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "test_type IN ('air_conduction', 'bone_conduction')",
            name="ck_audiology_assessments_test_type",
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'document_review')",
            name="ck_audiology_assessments_source",
        ),
    )
    op.create_index(
        "ix_audiology_assessments_clinic_patient_performed_at",
        "audiology_assessments",
        ["clinic_id", "patient_id", "performed_at"],
    )


def downgrade() -> None:
    if "audiology_assessments" not in sa.inspect(op.get_bind()).get_table_names():
        return
    op.drop_index(
        "ix_audiology_assessments_clinic_patient_performed_at",
        table_name="audiology_assessments",
    )
    op.drop_table("audiology_assessments")