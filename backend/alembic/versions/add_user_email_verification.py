"""Track verification state for self-service clinic owner accounts."""

from alembic import op
import sqlalchemy as sa


revision = "user_email_verification"
down_revision = "retire_prescriptions_module"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column("users", sa.Column("email_verification_token", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("email_verification_expires", sa.DateTime(), nullable=True))


def downgrade():
    op.drop_column("users", "email_verification_expires")
    op.drop_column("users", "email_verification_token")
    op.drop_column("users", "email_verified")