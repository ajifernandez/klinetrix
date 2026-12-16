"""Alembic environment configuration."""
import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# Add the backend directory to the path so we can import app modules
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.db.session import Base, _get_database_url

# Import the same model set used by the application startup so a fresh schema is complete.
from app.models.audit import AuditLog  # noqa: F401
from app.models.clinic import Clinic, ClinicWorkstationSession  # noqa: F401
from app.models.consent import PatientConsent  # noqa: F401
from app.models.postmark import PostmarkWebhookReceipt  # noqa: F401
from app.models.plan import Plan, ClinicUsage, ClinicLimitOverride, Invoice  # noqa: F401
from app.models.addon import Addon, ClinicAddon, AddonUsage, PlanChangeLog  # noqa: F401
from app.models.clinic_ops import (  # noqa: F401
    CashRegisterClose,
    ClinicService,
    InsuranceCollection,
    InsuranceProvider,
    PatientInvoice,
    PatientInvoiceLine,
    PatientPackage,
    PrivateConsultationRate,
)
from app.models.extras import (  # noqa: F401
    AgendaBlock,
    ImagingStudy,
    LabResult,
    WhatsappBroadcast,
    WhatsappClinicAccount,
    WhatsappMessageJob,
)
from app.models.saas import (  # noqa: F401
    ClinicBilling,
    ClinicDiscount,
    ClinicPlanOverride,
    InvoiceIssuer,
    InvoicePaymentAttempt,
)
from app.models.documents import ClinicalDocument, DocumentTemplate, SelfInvoice  # noqa: F401
from app.models.user import User, Patient  # noqa: F401
from app.models.history import ClinicalRecord  # noqa: F401
from app.models.template import ClinicalTemplate  # noqa: F401
from app.models.clinical_layout_preference import ClinicalLayoutPreference  # noqa: F401
from app.models.consultation import Consultation, Payment  # noqa: F401
from app.models.prescription import Prescription, PrescriptionItem  # noqa: F401
from app.models.insurance import Insurance  # noqa: F401
from app.models.lead import DemoRequest  # noqa: F401
from app.models.dental import (  # noqa: F401
    ClinicLocation,
    DentalChair,
    DentalChartRevision,
    DentalInstallment,
    DentalTreatmentCatalog,
    DentalTreatmentItem,
    DentalTreatmentPhase,
    DentalTreatmentPlan,
)
from app.models.tanita import TanitaMeasurement  # noqa: F401
from app.models.nutrition import NutritionAssessment  # noqa: F401
from app.models.therapy import TherapyEpisode, TherapyGoal, TherapySession  # noqa: F401
from app.models.audiology import AudiologyAssessment  # noqa: F401
from app.models.diagnostics import DiagnosticOrder, DiagnosticResult  # noqa: F401
from app.models.impersonation import ImpersonationSession  # noqa: F401
from app.models.membership import ClinicInvitation, ClinicMembership  # noqa: F401
from app.models.oauth import OAuthIdentity  # noqa: F401
from app.models.support import SupportMessage, SupportTicket  # noqa: F401
from app.messaging.models import OutboxEvent, ProcessedDomainEvent  # noqa: F401
from app.features.notifications.domain.models import NotificationDelivery  # noqa: F401

# Alembic Config object
config = context.config

# Reuse the application's URL normalization so Alembic selects the installed PostgreSQL driver.
database_url = _get_database_url()
config.set_main_option("sqlalchemy.url", database_url)

# Setup logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            transactional_ddl=False,  # Allow idempotent migrations with try/except
        )

        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
