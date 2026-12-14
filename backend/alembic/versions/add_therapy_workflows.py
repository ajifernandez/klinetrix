"""Add encrypted therapy episodes, goals and sessions."""

from alembic import op
import sqlalchemy as sa


revision = "therapy_episode_workflows"
down_revision = "nutrition_assessment_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "therapy_episodes" not in tables:
        op.create_table(
            "therapy_episodes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"), nullable=False),
            sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
            sa.Column("discipline", sa.String(length=32), nullable=False),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("referral_reason", sa.Text(), nullable=True),
            sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "discipline IN ('speech_therapy', 'occupational_therapy', 'chiropractic')",
                name="ck_therapy_episodes_discipline",
            ),
            sa.CheckConstraint(
                "status IN ('active', 'paused', 'completed')",
                name="ck_therapy_episodes_status",
            ),
        )
        op.create_index(
            "ix_therapy_episodes_clinic_patient_started_at",
            "therapy_episodes",
            ["clinic_id", "patient_id", "started_at"],
        )
    if "therapy_goals" not in tables:
        op.create_table(
            "therapy_goals",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"), nullable=False),
            sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
            sa.Column("episode_id", sa.Integer(), sa.ForeignKey("therapy_episodes.id"), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("target_date", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "status IN ('active', 'achieved', 'deferred')",
                name="ck_therapy_goals_status",
            ),
        )
        op.create_index(
            "ix_therapy_goals_clinic_episode",
            "therapy_goals",
            ["clinic_id", "episode_id"],
        )
    if "therapy_sessions" not in tables:
        op.create_table(
            "therapy_sessions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("clinic_id", sa.Integer(), sa.ForeignKey("clinics.id"), nullable=False),
            sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=False),
            sa.Column("episode_id", sa.Integer(), sa.ForeignKey("therapy_episodes.id"), nullable=False),
            sa.Column("consultation_id", sa.Integer(), sa.ForeignKey("consultations.id"), nullable=True),
            sa.Column("performed_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("duration_minutes", sa.Integer(), nullable=False),
            sa.Column("session_notes", sa.Text(), nullable=True),
            sa.Column("home_program", sa.Text(), nullable=True),
            sa.Column("goals_addressed", sa.Text(), nullable=False),
            sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "duration_minutes >= 5 AND duration_minutes <= 480",
                name="ck_therapy_sessions_duration",
            ),
            sa.UniqueConstraint(
                "clinic_id", "consultation_id", name="uq_therapy_sessions_consultation"
            ),
        )
        op.create_index(
            "ix_therapy_sessions_clinic_episode_performed_at",
            "therapy_sessions",
            ["clinic_id", "episode_id", "performed_at"],
        )


def downgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "therapy_sessions" in tables:
        op.drop_index("ix_therapy_sessions_clinic_episode_performed_at", table_name="therapy_sessions")
        op.drop_table("therapy_sessions")
    if "therapy_goals" in tables:
        op.drop_index("ix_therapy_goals_clinic_episode", table_name="therapy_goals")
        op.drop_table("therapy_goals")
    if "therapy_episodes" in tables:
        op.drop_index("ix_therapy_episodes_clinic_patient_started_at", table_name="therapy_episodes")
        op.drop_table("therapy_episodes")