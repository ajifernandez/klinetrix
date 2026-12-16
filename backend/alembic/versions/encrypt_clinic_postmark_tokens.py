"""Encrypt clinic-specific Postmark credentials in the existing clinics table."""

from alembic import op
import sqlalchemy as sa


revision = "encrypt_clinic_postmark_tokens"
down_revision = "postmark_patient_delivery_status"
branch_labels = None
depends_on = None


def upgrade():
    from app.core.encrypted_type import is_encrypted
    from app.core.security import encrypt_data

    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, postmark_server_token FROM clinics WHERE postmark_server_token IS NOT NULL AND postmark_server_token <> ''")
    )
    for clinic_id, token in rows:
        if is_encrypted(token):
            continue
        connection.execute(
            sa.text("UPDATE clinics SET postmark_server_token = :token WHERE id = :id"),
            {"token": encrypt_data(token), "id": clinic_id},
        )


def downgrade():
    raise RuntimeError(
        "Clinic Postmark tokens are encrypted at rest; do not restore plaintext credentials from this migration."
    )