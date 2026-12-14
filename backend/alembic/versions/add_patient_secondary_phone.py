"""Add an encrypted secondary patient phone number."""
from alembic import op
import sqlalchemy as sa

import app.core.encrypted_type


revision = "patient_secondary_phone"
down_revision = "standalone_insurer_receipts"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "patients",
        sa.Column("phone_secondary", app.core.encrypted_type.EncryptedString(), nullable=True),
    )


def downgrade():
    op.drop_column("patients", "phone_secondary")