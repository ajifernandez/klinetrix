"""Add explicit Google identity links for staff and patient portal accounts."""

from alembic import op
import sqlalchemy as sa

from app.core.encrypted_type import EncryptedString


revision = "google_oauth_identities"
down_revision = "user_language_preferences"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "oauth_identities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider", sa.String(length=32), nullable=False, server_default="google"),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("provider_email", EncryptedString(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("patient_email_hash", sa.String(length=64), nullable=True),
        sa.Column("linked_at", sa.DateTime(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("provider", "user_id", name="uq_oauth_provider_user"),
        sa.UniqueConstraint("provider", "patient_email_hash", name="uq_oauth_provider_patient"),
        sa.CheckConstraint(
            "(user_id IS NOT NULL AND patient_email_hash IS NULL) OR "
            "(user_id IS NULL AND patient_email_hash IS NOT NULL)",
            name="ck_oauth_identity_owner",
        ),
    )
    op.create_index("ix_oauth_identities_user_id", "oauth_identities", ["user_id"])
    op.create_index("ix_oauth_identities_patient_email_hash", "oauth_identities", ["patient_email_hash"])
    op.create_index(
        "uq_oauth_staff_subject",
        "oauth_identities",
        ["provider", "subject"],
        unique=True,
        postgresql_where=sa.text("user_id IS NOT NULL"),
        sqlite_where=sa.text("user_id IS NOT NULL"),
    )
    op.create_index(
        "uq_oauth_patient_subject",
        "oauth_identities",
        ["provider", "subject"],
        unique=True,
        postgresql_where=sa.text("patient_email_hash IS NOT NULL"),
        sqlite_where=sa.text("patient_email_hash IS NOT NULL"),
    )


def downgrade():
    op.drop_index("uq_oauth_patient_subject", table_name="oauth_identities")
    op.drop_index("uq_oauth_staff_subject", table_name="oauth_identities")
    op.drop_index("ix_oauth_identities_patient_email_hash", table_name="oauth_identities")
    op.drop_index("ix_oauth_identities_user_id", table_name="oauth_identities")
    op.drop_table("oauth_identities")