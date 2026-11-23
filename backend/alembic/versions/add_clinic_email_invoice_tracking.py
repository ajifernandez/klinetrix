"""Add clinic email config and invoice email tracking columns.

Revision ID: add_clinic_email_invoice_tracking
Revises: add_insurance_coll
Create Date: 2026-11-23
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_clinic_email_invoice_tracking'
down_revision = 'add_insurance_coll'
branch_labels = None
depends_on = None


def upgrade():
    # Clinic email config fields
    for col_name, col_type, default in [
        ("postmark_server_token", sa.String(), None),
        ("from_email", sa.String(), None),
        ("from_name", sa.String(), None),
        ("reply_to_email", sa.String(), None),
        ("custom_domain_verified", sa.Boolean(), False),
    ]:
        exists = op.get_context().dialect.name == "postgresql" and \
            op.execute(sa.text(
                f"SELECT 1 FROM information_schema.columns WHERE table_name='clinics' AND column_name='{col_name}'"
            )).scalar() is not None
        if not exists:
            if default is not None:
                op.add_column("clinics", sa.Column(col_name, col_type, server_default=str(default).lower() if isinstance(default, bool) else str(default)))
            else:
                op.add_column("clinics", sa.Column(col_name, col_type, nullable=True))

    # PatientInvoice email tracking fields
    for col_name, col_type, default in [
        ("email_status", sa.String(12), "pending"),
        ("postmark_message_id", sa.String(), None),
        ("email_sent_at", sa.DateTime(), None),
        ("email_error_detail", sa.String(), None),
    ]:
        exists = op.get_context().dialect.name == "postgresql" and \
            op.execute(sa.text(
                f"SELECT 1 FROM information_schema.columns WHERE table_name='patient_invoices' AND column_name='{col_name}'"
            )).scalar() is not None
        if not exists:
            if col_name == "email_status":
                op.add_column("patient_invoices", sa.Column(col_name, col_type, server_default=default, nullable=False))
                op.create_index(op.f("ix_patient_invoices_email_status"), "patient_invoices", ["email_status"])
            elif col_name == "postmark_message_id":
                op.add_column("patient_invoices", sa.Column(col_name, col_type, nullable=True))
                op.create_index(op.f("ix_patient_invoices_postmark_message_id"), "patient_invoices", ["postmark_message_id"])
            else:
                op.add_column("patient_invoices", sa.Column(col_name, col_type, nullable=True))


def downgrade():
    for col_name in ["email_error_detail", "email_sent_at", "postmark_message_id", "email_status"]:
        op.drop_column("patient_invoices", col_name)
    for col_name in ["custom_domain_verified", "reply_to_email", "from_name", "from_email", "postmark_server_token"]:
        op.drop_column("clinics", col_name)
