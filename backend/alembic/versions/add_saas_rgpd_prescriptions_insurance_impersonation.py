"""Add SaaS, RGPD, prescriptions, insurance, impersonation tables

This migration creates all tables added in Phase 2 (SaaS billing), Phase 3
(RGPD, prescriptions, insurance, monitoring) and the impersonation feature.

Idempotent: safe to re-run when AUTO_CREATE_TABLES has already created tables.

Revision ID: add_saas_rgpd_prescriptions_insurance_impersonation
Revises: add_medical_professional_fields
Create Date: 2026-11-20 09:50:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_phase2_phase3_tables'
down_revision = 'add_medical_professional_fields'
branch_labels = None
depends_on = None


def _safe_execute(func, *args, **kwargs):
    """Execute a function and rollback the connection on failure."""
    try:
        func(*args, **kwargs)
    except Exception:
        connection = op.get_bind()
        connection.rollback()


def upgrade():
    # ─── Enums ──────────────────────────────────────────────────────────────

    _safe_execute(lambda: sa.Enum("active", "suspended", "trial", name="clinic_statuses").create(op.get_bind(), checkfirst=True))
    _safe_execute(lambda: sa.Enum("consultations", "doctors", "rooms", name="limit_override_types").create(op.get_bind(), checkfirst=True))
    _safe_execute(lambda: sa.Enum("draft", "sent", "paid", "overdue", name="invoice_statuses").create(op.get_bind(), checkfirst=True))

    # ─── Plans ──────────────────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "plans",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("name", sa.String(100), nullable=False, unique=True),
                sa.Column("description", sa.Text, nullable=True),
                sa.Column("monthly_price", sa.Numeric(10, 2), nullable=False, server_default="0.0"),
                sa.Column("currency", sa.String(3), server_default="EUR"),
                sa.Column("consultations_limit", sa.Integer, nullable=False, server_default="100"),
                sa.Column("doctors_limit", sa.Integer, nullable=False, server_default="5"),
                sa.Column("rooms_limit", sa.Integer, nullable=False, server_default="3"),
                sa.Column("storage_limit_gb", sa.Integer, nullable=False, server_default="10"),
                sa.Column("excess_consultation_price", sa.Numeric(10, 2), nullable=False, server_default="0.0"),
                sa.Column("excess_doctor_price", sa.Numeric(10, 2), nullable=False, server_default="0.0"),
                sa.Column("excess_room_price", sa.Numeric(10, 2), nullable=False, server_default="0.0"),
                sa.Column("is_active", sa.Boolean, server_default="true"),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("updated_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_plans_id", "plans", ["id"]),
            op.create_index("ix_plans_name", "plans", ["name"], unique=True),
        )
    )

    # ─── Clinics ────────────────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "clinics",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("name", sa.String, nullable=False),
                sa.Column("domain", sa.String, unique=True, nullable=True),
                sa.Column("logo_url", sa.String, nullable=True),
                sa.Column("primary_color", sa.String, nullable=True),
                sa.Column("is_active", sa.Boolean, server_default="true"),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("updated_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("plan_id", sa.Integer, sa.ForeignKey("plans.id"), nullable=True),
                sa.Column("status", sa.Enum("active", "suspended", "trial", name="clinic_statuses"), server_default="active", nullable=False),
                sa.Column("trial_ends_at", sa.DateTime, nullable=True),
                sa.Column("suspended_at", sa.DateTime, nullable=True),
                sa.Column("suspension_reason", sa.Text, nullable=True),
                sa.Column("payment_failures", sa.Integer, server_default="0"),
            ),
            op.create_index("ix_clinics_id", "clinics", ["id"]),
            op.create_index("ix_clinics_name", "clinics", ["name"]),
        )
    )

    # ─── Add clinic_id to existing tables ───────────────────────────────────

    _safe_execute(lambda: op.add_column("users", sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True)))
    _safe_execute(lambda: op.add_column("patients", sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True)))
    _safe_execute(lambda: op.add_column("consultations", sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True)))
    _safe_execute(lambda: op.add_column("clinical_records", sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True)))
    _safe_execute(lambda: op.add_column("payments", sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True)))

    # ─── Clinic Usage ───────────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "clinic_usage",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=False),
                sa.Column("month", sa.String(7), nullable=False),
                sa.Column("consultations_count", sa.Integer, server_default="0"),
                sa.Column("active_doctors", sa.Integer, server_default="0"),
                sa.Column("video_minutes", sa.Integer, server_default="0"),
                sa.Column("storage_mb", sa.Integer, server_default="0"),
                sa.Column("yellow_alert_sent", sa.Boolean, server_default="false"),
                sa.Column("red_alert_sent", sa.Boolean, server_default="false"),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("updated_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_clinic_usage_id", "clinic_usage", ["id"]),
            op.create_index("ix_clinic_usage_clinic_id", "clinic_usage", ["clinic_id"]),
            op.create_index("ix_clinic_usage_month", "clinic_usage", ["month"]),
        )
    )

    # ─── Clinic Limit Overrides ─────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "clinic_limit_overrides",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=False),
                sa.Column("override_type", sa.Enum("consultations", "doctors", "rooms", name="limit_override_types"), nullable=False),
                sa.Column("extra_limit", sa.Integer, nullable=False),
                sa.Column("expires_at", sa.DateTime, nullable=False),
                sa.Column("reason", sa.Text, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("created_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
            ),
            op.create_index("ix_clinic_limit_overrides_id", "clinic_limit_overrides", ["id"]),
            op.create_index("ix_clinic_limit_overrides_clinic_id", "clinic_limit_overrides", ["clinic_id"]),
        )
    )

    # ─── Invoices ───────────────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "invoices",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=False),
                sa.Column("month", sa.String(7), nullable=False),
                sa.Column("plan_base_price", sa.Numeric(10, 2), nullable=False, server_default="0.0"),
                sa.Column("excess_consultations", sa.Integer, server_default="0"),
                sa.Column("excess_doctors", sa.Integer, server_default="0"),
                sa.Column("excess_charges", sa.Numeric(10, 2), nullable=False, server_default="0.0"),
                sa.Column("total_amount", sa.Numeric(10, 2), nullable=False, server_default="0.0"),
                sa.Column("currency", sa.String(3), server_default="EUR"),
                sa.Column("status", sa.Enum("draft", "sent", "paid", "overdue", name="invoice_statuses"), server_default="draft", nullable=False),
                sa.Column("due_date", sa.DateTime, nullable=False),
                sa.Column("paid_at", sa.DateTime, nullable=True),
                sa.Column("pdf_url", sa.String, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("updated_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_invoices_id", "invoices", ["id"]),
            op.create_index("ix_invoices_clinic_id", "invoices", ["clinic_id"]),
            op.create_index("ix_invoices_month", "invoices", ["month"]),
        )
    )

    # ─── Clinical Templates ─────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "clinical_templates",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("name", sa.String(120), nullable=False),
                sa.Column("description", sa.Text, nullable=True),
                sa.Column("chief_complaint", sa.Text, nullable=True),
                sa.Column("background", sa.Text, nullable=True),
                sa.Column("assessment", sa.Text, nullable=True),
                sa.Column("plan", sa.Text, nullable=True),
                sa.Column("allergies", sa.Text, nullable=True),
                sa.Column("medications", sa.Text, nullable=True),
                sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
                sa.Column("created_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True),
            ),
            op.create_index("ix_clinical_templates_id", "clinical_templates", ["id"]),
            op.create_index("ix_clinical_templates_name", "clinical_templates", ["name"]),
        )
    )

    # ─── Audit Logs (RGPD) ──────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "audit_logs",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
                sa.Column("user_email", sa.String, nullable=True),
                sa.Column("action", sa.String(50), nullable=False),
                sa.Column("resource_type", sa.String(50), nullable=False),
                sa.Column("resource_id", sa.Integer, nullable=False),
                sa.Column("patient_id", sa.Integer, sa.ForeignKey("patients.id"), nullable=True),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True),
                sa.Column("ip_address", sa.String(45), nullable=True),
                sa.Column("user_agent", sa.String(500), nullable=True),
                sa.Column("details", sa.Text, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_audit_logs_id", "audit_logs", ["id"]),
            op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"]),
            op.create_index("ix_audit_logs_action", "audit_logs", ["action"]),
            op.create_index("ix_audit_logs_resource_id", "audit_logs", ["resource_id"]),
            op.create_index("ix_audit_logs_patient_id", "audit_logs", ["patient_id"]),
            op.create_index("ix_audit_logs_clinic_id", "audit_logs", ["clinic_id"]),
            op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"]),
        )
    )

    # ─── Patient Consents (RGPD) ────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "patient_consents",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("patient_id", sa.Integer, sa.ForeignKey("patients.id"), nullable=False),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True),
                sa.Column("consent_type", sa.String(50), nullable=False, server_default="data_processing"),
                sa.Column("version", sa.String(20), nullable=False, server_default="1.0"),
                sa.Column("text_hash", sa.String(64), nullable=True),
                sa.Column("is_active", sa.Boolean, server_default="true"),
                sa.Column("consented_at", sa.DateTime, nullable=False),
                sa.Column("revoked_at", sa.DateTime, nullable=True),
                sa.Column("ip_address", sa.String(45), nullable=True),
                sa.Column("user_agent", sa.String(500), nullable=True),
                sa.Column("notes", sa.Text, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("updated_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_patient_consents_id", "patient_consents", ["id"]),
            op.create_index("ix_patient_consents_patient_id", "patient_consents", ["patient_id"]),
            op.create_index("ix_patient_consents_clinic_id", "patient_consents", ["clinic_id"]),
        )
    )

    # ─── Prescriptions ──────────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "prescriptions",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("consultation_id", sa.Integer, sa.ForeignKey("consultations.id"), nullable=True),
                sa.Column("patient_id", sa.Integer, sa.ForeignKey("patients.id"), nullable=False),
                sa.Column("doctor_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True),
                sa.Column("diagnosis", sa.Text, nullable=True),
                sa.Column("notes", sa.Text, nullable=True),
                sa.Column("prescription_date", sa.Date, server_default=sa.text("current_date")),
                sa.Column("pdf_url", sa.String, nullable=True),
                sa.Column("generated", sa.Integer, server_default="0"),
                sa.Column("status", sa.String(20), server_default="active"),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("updated_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_prescriptions_id", "prescriptions", ["id"]),
            op.create_index("ix_prescriptions_consultation_id", "prescriptions", ["consultation_id"]),
            op.create_index("ix_prescriptions_patient_id", "prescriptions", ["patient_id"]),
            op.create_index("ix_prescriptions_doctor_id", "prescriptions", ["doctor_id"]),
            op.create_index("ix_prescriptions_clinic_id", "prescriptions", ["clinic_id"]),
        )
    )

    # ─── Prescription Items ─────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "prescription_items",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("prescription_id", sa.Integer, sa.ForeignKey("prescriptions.id"), nullable=False),
                sa.Column("medication_name", sa.String(200), nullable=False),
                sa.Column("dosage", sa.String(100), nullable=False),
                sa.Column("frequency", sa.String(200), nullable=False),
                sa.Column("duration", sa.String(100), nullable=True),
                sa.Column("route", sa.String(100), nullable=True),
                sa.Column("instructions", sa.Text, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_prescription_items_id", "prescription_items", ["id"]),
            op.create_index("ix_prescription_items_prescription_id", "prescription_items", ["prescription_id"]),
        )
    )

    # ─── Insurances ─────────────────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "insurances",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("patient_id", sa.Integer, sa.ForeignKey("patients.id"), nullable=False),
                sa.Column("clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True),
                sa.Column("provider_name", sa.String(200), nullable=False),
                sa.Column("policy_number", sa.String(100), nullable=True),
                sa.Column("group_number", sa.String(100), nullable=True),
                sa.Column("coverage_percentage", sa.Numeric(5, 2), server_default="0.0"),
                sa.Column("copay_amount", sa.Numeric(10, 2), nullable=True),
                sa.Column("is_active", sa.Boolean, server_default="true"),
                sa.Column("start_date", sa.Date, nullable=True),
                sa.Column("end_date", sa.Date, nullable=True),
                sa.Column("notes", sa.String(500), nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
                sa.Column("updated_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_insurances_id", "insurances", ["id"]),
            op.create_index("ix_insurances_patient_id", "insurances", ["patient_id"]),
            op.create_index("ix_insurances_clinic_id", "insurances", ["clinic_id"]),
        )
    )

    # ─── Impersonation Sessions ─────────────────────────────────────────────

    _safe_execute(
        lambda: (
            op.create_table(
                "impersonation_sessions",
                sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
                sa.Column("impersonator_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
                sa.Column("impersonator_email", sa.String, nullable=False),
                sa.Column("target_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
                sa.Column("target_user_email", sa.String, nullable=False),
                sa.Column("target_clinic_id", sa.Integer, sa.ForeignKey("clinics.id"), nullable=True),
                sa.Column("session_token", sa.String(64), unique=True, nullable=False),
                sa.Column("is_active", sa.Boolean, server_default="true"),
                sa.Column("reason", sa.Text, nullable=True),
                sa.Column("ip_address", sa.String(45), nullable=True),
                sa.Column("user_agent", sa.String(500), nullable=True),
                sa.Column("started_at", sa.DateTime, nullable=False, server_default=sa.text("now()")),
                sa.Column("ended_at", sa.DateTime, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.text("now()")),
            ),
            op.create_index("ix_impersonation_sessions_id", "impersonation_sessions", ["id"]),
            op.create_index("ix_impersonation_sessions_impersonator_id", "impersonation_sessions", ["impersonator_id"]),
            op.create_index("ix_impersonation_sessions_target_user_id", "impersonation_sessions", ["target_user_id"]),
            op.create_index("ix_impersonation_sessions_target_clinic_id", "impersonation_sessions", ["target_clinic_id"]),
            op.create_index("ix_impersonation_sessions_session_token", "impersonation_sessions", ["session_token"]),
        )
    )


def downgrade():
    # Drop tables in reverse order
    op.drop_table("impersonation_sessions")
    op.drop_table("insurances")
    op.drop_table("prescription_items")
    op.drop_table("prescriptions")
    op.drop_table("patient_consents")
    op.drop_table("audit_logs")
    op.drop_table("clinical_templates")
    op.drop_table("invoices")
    op.drop_table("clinic_limit_overrides")
    op.drop_table("clinic_usage")

    # Drop clinic_id from existing tables
    try:
        op.drop_column("payments", "clinic_id")
    except Exception:
        pass
    try:
        op.drop_column("clinical_records", "clinic_id")
    except Exception:
        pass
    try:
        op.drop_column("consultations", "clinic_id")
    except Exception:
        pass
    try:
        op.drop_column("patients", "clinic_id")
    except Exception:
        pass
    try:
        op.drop_column("users", "clinic_id")
    except Exception:
        pass

    op.drop_table("clinics")
    op.drop_table("plans")

    # Drop enums
    invoice_statuses = sa.Enum("draft", "sent", "paid", "overdue", name="invoice_statuses")
    invoice_statuses.drop(op.get_bind(), checkfirst=True)

    limit_override_types = sa.Enum("consultations", "doctors", "rooms", name="limit_override_types")
    limit_override_types.drop(op.get_bind(), checkfirst=True)

    clinic_statuses = sa.Enum("active", "suspended", "trial", name="clinic_statuses")
    clinic_statuses.drop(op.get_bind(), checkfirst=True)
