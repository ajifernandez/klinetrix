"""Create base tables (users, patients, clinics, consultations, payments, clinical_records)

This migration creates the core tables that were originally created via
Base.metadata.create_all() in main.py. It is the first migration in the chain
and is required for a clean database build.

Revision ID: create_base_tables
Revises:
Create Date: 2026-11-24 05:40:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision = 'create_base_tables'
down_revision = None
branch_labels = None
depends_on = None


def _table_exists(table_name):
    """Check if a table exists."""
    inspector = inspect(op.get_bind())
    return table_name in inspector.get_table_names()


def upgrade():
    # --- clinics (must come before users because users.clinic_id FK) ---
    if not _table_exists('clinics'):
        op.create_table(
            'clinics',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('name', sa.String(), nullable=False),
            sa.Column('domain', sa.String(), nullable=True),
            sa.Column('logo_url', sa.String(), nullable=True),
            sa.Column('primary_color', sa.String(), nullable=True),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
            sa.Column('slug', sa.String(), nullable=True),
            sa.Column('legal_name', sa.String(), nullable=True),
            sa.Column('tax_id', sa.String(), nullable=True),
            sa.Column('address', sa.String(), nullable=True),
            sa.Column('phone', sa.String(), nullable=True),
            sa.Column('email', sa.String(), nullable=True),
            sa.Column('invoice_prefix', sa.String(), nullable=True),
            sa.Column('default_tax_pct', sa.Numeric(5, 2), nullable=True),
            sa.Column('logo_data', sa.LargeBinary(), nullable=True),
            sa.Column('logo_mime', sa.String(), nullable=True),
            sa.Column('email_invoices', sa.Boolean(), nullable=True),
            sa.Column('postmark_server_token', sa.String(), nullable=True),
            sa.Column('from_email', sa.String(), nullable=True),
            sa.Column('from_name', sa.String(), nullable=True),
            sa.Column('reply_to_email', sa.String(), nullable=True),
            sa.Column('custom_domain_verified', sa.Boolean(), nullable=True),
            sa.Column('agenda_start_hour', sa.Integer(), nullable=True),
            sa.Column('agenda_end_hour', sa.Integer(), nullable=True),
            sa.Column('slot_minutes', sa.Integer(), nullable=True),
            sa.Column('plan_id', sa.Integer(), nullable=True),
            sa.Column('status', sa.Enum('active', 'suspended', 'trial', name='clinic_statuses'), nullable=False, server_default='active'),
            sa.Column('trial_ends_at', sa.DateTime(), nullable=True),
            sa.Column('suspended_at', sa.DateTime(), nullable=True),
            sa.Column('suspension_reason', sa.Text(), nullable=True),
            sa.Column('payment_failures', sa.Integer(), nullable=True),
        )
        op.create_index('ix_clinics_name', 'clinics', ['name'])
        op.create_index('ix_clinics_slug', 'clinics', ['slug'])
        op.create_unique_constraint('uq_clinics_domain', 'clinics', ['domain'])

    # --- users ---
    if not _table_exists('users'):
        op.create_table(
            'users',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('email', sa.String(), nullable=True),
            sa.Column('hashed_password', sa.String(), nullable=True),
            sa.Column('is_active', sa.Boolean(), nullable=True),
            sa.Column('is_superuser', sa.Boolean(), nullable=True),
            sa.Column('is_medical_professional', sa.Boolean(), nullable=True),
            sa.Column('role', sa.String(), nullable=True),
            sa.Column('full_name', sa.String(), nullable=True),
            sa.Column('license_number', sa.String(), nullable=True),
            sa.Column('specialty', sa.String(), nullable=True),
            sa.Column('is_first_login', sa.Boolean(), nullable=True),
            sa.Column('password_reset_token', sa.String(), nullable=True),
            sa.Column('password_reset_expires', sa.DateTime(), nullable=True),
            sa.Column('temporary_password', sa.String(), nullable=True),
            sa.Column('temporary_password_expires', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
            sa.Column('last_login', sa.DateTime(), nullable=True),
            sa.Column('commission_pct', sa.Numeric(5, 2), nullable=True),
            sa.Column('tax_id', sa.String(), nullable=True),
            sa.Column('address', sa.String(), nullable=True),
            sa.Column('irpf_pct', sa.Numeric(5, 2), nullable=True),
            sa.Column('ical_token', sa.String(), nullable=True),
            sa.Column('clinic_id', sa.Integer(), nullable=True),
            sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], ),
        )
        op.create_index('ix_users_email', 'users', ['email'], unique=True)
        op.create_index('ix_users_id', 'users', ['id'])
        op.create_index('ix_users_ical_token', 'users', ['ical_token'])
        op.create_unique_constraint('uq_users_license_number', 'users', ['license_number'])

    # --- patients ---
    if not _table_exists('patients'):
        op.create_table(
            'patients',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('full_name', sa.String(), nullable=True),
            sa.Column('email', sa.String(), nullable=True),
            sa.Column('phone', sa.String(), nullable=True),
            sa.Column('tax_id', sa.String(), nullable=True),
            sa.Column('address', sa.String(), nullable=True),
            sa.Column('email_hash', sa.String(64), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('clinic_id', sa.Integer(), nullable=True),
            sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], ),
        )
        op.create_index('ix_patients_id', 'patients', ['id'])
        op.create_index('ix_patients_full_name', 'patients', ['full_name'])
        op.create_index('ix_patients_email', 'patients', ['email'], unique=True)
        op.create_index('ix_patients_email_hash', 'patients', ['email_hash'])

    # --- consultations ---
    if not _table_exists('consultations'):
        op.create_table(
            'consultations',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('patient_id', sa.Integer(), nullable=False),
            sa.Column('doctor_id', sa.Integer(), nullable=False),
            sa.Column('clinic_id', sa.Integer(), nullable=True),
            sa.Column('consultation_type', sa.String(), nullable=True),
            sa.Column('specialty', sa.String(), nullable=False),
            sa.Column('reason_for_visit', sa.Text(), nullable=True),
            sa.Column('notes', sa.Text(), nullable=True),
            sa.Column('scheduled_at', sa.DateTime(), nullable=False),
            sa.Column('duration_minutes', sa.Integer(), nullable=True),
            sa.Column('status', sa.String(), nullable=True),
            sa.Column('service_id', sa.Integer(), nullable=True),
            sa.Column('price', sa.Numeric(10, 2), nullable=True),
            sa.Column('whatsapp_last_sent_at', sa.DateTime(), nullable=True),
            sa.Column('remind_whatsapp', sa.Boolean(), nullable=True),
            sa.Column('reminder_24h_sent_at', sa.DateTime(), nullable=True),
            sa.Column('reminder_1h_sent_at', sa.DateTime(), nullable=True),
            sa.Column('jitsi_room_name', sa.String(), nullable=True),
            sa.Column('jitsi_room_url', sa.String(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
            sa.Column('started_at', sa.DateTime(), nullable=True),
            sa.Column('ended_at', sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], ),
            sa.ForeignKeyConstraint(['doctor_id'], ['users.id'], ),
            sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], ),
        )
        op.create_index('ix_consultations_id', 'consultations', ['id'])

    # --- payments ---
    if not _table_exists('payments'):
        op.create_table(
            'payments',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('consultation_id', sa.Integer(), nullable=False),
            sa.Column('clinic_id', sa.Integer(), nullable=True),
            sa.Column('amount', sa.Numeric(10, 2), nullable=False),
            sa.Column('currency', sa.String(), nullable=True),
            sa.Column('status', sa.String(), nullable=True),
            sa.Column('method', sa.String(), nullable=True),
            sa.Column('stripe_payment_intent_id', sa.String(), nullable=True),
            sa.Column('stripe_session_id', sa.String(), nullable=True),
            sa.Column('stripe_customer_id', sa.String(), nullable=True),
            sa.Column('refund_amount', sa.Numeric(10, 2), nullable=True),
            sa.Column('stripe_refund_id', sa.String(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
            sa.Column('completed_at', sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], ),
            sa.ForeignKeyConstraint(['consultation_id'], ['consultations.id'], ),
        )
        op.create_index('ix_payments_id', 'payments', ['id'])
        op.create_unique_constraint('uq_payments_stripe_payment_intent_id', 'payments', ['stripe_payment_intent_id'])
        op.create_unique_constraint('uq_payments_stripe_session_id', 'payments', ['stripe_session_id'])

    # --- clinical_records ---
    if not _table_exists('clinical_records'):
        op.create_table(
            'clinical_records',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('patient_id', sa.Integer(), nullable=False),
            sa.Column('clinic_id', sa.Integer(), nullable=True),
            sa.Column('chief_complaint', sa.Text(), nullable=True),
            sa.Column('background', sa.Text(), nullable=True),
            sa.Column('assessment', sa.Text(), nullable=True),
            sa.Column('plan', sa.Text(), nullable=True),
            sa.Column('allergies', sa.Text(), nullable=True),
            sa.Column('medications', sa.Text(), nullable=True),
            sa.Column('custom_fields', sa.JSON(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('author_id', sa.Integer(), nullable=True),
            sa.Column('amends_id', sa.Integer(), nullable=True),
            sa.Column('record_hash', sa.String(64), nullable=True),
            sa.Column('prev_hash', sa.String(64), nullable=True),
            sa.ForeignKeyConstraint(['amends_id'], ['clinical_records.id'], ),
            sa.ForeignKeyConstraint(['author_id'], ['users.id'], ),
            sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], ),
            sa.ForeignKeyConstraint(['patient_id'], ['patients.id'], ),
        )
        op.create_index('ix_clinical_records_id', 'clinical_records', ['id'])
        op.create_index('ix_clinical_records_patient_id', 'clinical_records', ['patient_id'])
        op.create_index('ix_clinical_records_author_id', 'clinical_records', ['author_id'])
        op.create_index('ix_clinical_records_amends_id', 'clinical_records', ['amends_id'])

    # --- clinic_services (needed by consultations.service_id FK) ---
    if not _table_exists('clinic_services'):
        op.create_table(
            'clinic_services',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('clinic_id', sa.Integer(), nullable=True),
            sa.Column('name', sa.String(), nullable=True),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('price', sa.Numeric(10, 2), nullable=True),
            sa.Column('tax_pct', sa.Numeric(5, 2), nullable=True),
            sa.Column('is_active', sa.Boolean(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], ),
        )
        op.create_index('ix_clinic_services_id', 'clinic_services', ['id'])

    # --- alembic_version: widen version_num for long revision IDs ---
    if _table_exists('alembic_version'):
        try:
            op.execute("ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(255)")
        except Exception:
            pass  # Already wide enough or incompatible dialect


def downgrade():
    # Drop in reverse order of creation
    if _table_exists('clinic_services'):
        op.drop_table('clinic_services')
    if _table_exists('clinical_records'):
        op.drop_table('clinical_records')
    if _table_exists('payments'):
        op.drop_table('payments')
    if _table_exists('consultations'):
        op.drop_table('consultations')
    if _table_exists('patients'):
        op.drop_table('patients')
    if _table_exists('users'):
        op.drop_table('users')
    if _table_exists('clinics'):
        op.drop_table('clinics')
        sa.Enum('active', 'suspended', 'trial', name='clinic_statuses').drop(op.get_bind())
