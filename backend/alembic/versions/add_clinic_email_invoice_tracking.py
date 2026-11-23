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


def _column_exists(table, column):
    """Check if a column exists in a table (idempotent migration)."""
    from sqlalchemy import inspect as sa_inspect
    conn = op.get_bind()
    inspector = sa_inspect(conn)
    return column in [c["name"] for c in inspector.get_columns(table)]


def upgrade():
    # Clinic email config fields
    if not _column_exists("clinics", "postmark_server_token"):
        op.add_column("clinics", sa.Column("postmark_server_token", sa.String(), nullable=True))
    if not _column_exists("clinics", "from_email"):
        op.add_column("clinics", sa.Column("from_email", sa.String(), nullable=True))
    if not _column_exists("clinics", "from_name"):
        op.add_column("clinics", sa.Column("from_name", sa.String(), nullable=True))
    if not _column_exists("clinics", "reply_to_email"):
        op.add_column("clinics", sa.Column("reply_to_email", sa.String(), nullable=True))
    if not _column_exists("clinics", "custom_domain_verified"):
        op.add_column("clinics", sa.Column("custom_domain_verified", sa.Boolean(), server_default="false"))

    # PatientInvoice email tracking fields
    if not _column_exists("patient_invoices", "email_status"):
        op.add_column("patient_invoices", sa.Column("email_status", sa.String(12), server_default="pending", nullable=False))
        op.create_index(op.f("ix_patient_invoices_email_status"), "patient_invoices", ["email_status"])
    if not _column_exists("patient_invoices", "postmark_message_id"):
        op.add_column("patient_invoices", sa.Column("postmark_message_id", sa.String(), nullable=True))
        op.create_index(op.f("ix_patient_invoices_postmark_message_id"), "patient_invoices", ["postmark_message_id"])
    if not _column_exists("patient_invoices", "email_sent_at"):
        op.add_column("patient_invoices", sa.Column("email_sent_at", sa.DateTime(), nullable=True))
    if not _column_exists("patient_invoices", "email_error_detail"):
        op.add_column("patient_invoices", sa.Column("email_error_detail", sa.String(), nullable=True))


def downgrade():
    for col_name in ["email_error_detail", "email_sent_at", "postmark_message_id", "email_status"]:
        if _column_exists("patient_invoices", col_name):
            op.drop_column("patient_invoices", col_name)
    for col_name in ["custom_domain_verified", "reply_to_email", "from_name", "from_email", "postmark_server_token"]:
        if _column_exists("clinics", col_name):
            op.drop_column("clinics", col_name)
