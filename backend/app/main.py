import os
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.api_v1 import api_router
from app.core.config import get_settings
from app.core.security import get_password_hash
from app.core.tenant_middleware import TenantMiddleware
from app.db.session import Base, SessionLocal, engine
from app.services.audit import log_access
from app.models import consultation  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.clinic import Clinic, ClinicWorkstationSession  # noqa: F401
from app.models.consent import PatientConsent  # noqa: F401
from app.models.plan import Plan, ClinicUsage, ClinicLimitOverride, Invoice  # noqa: F401
from app.models.addon import Addon, ClinicAddon, AddonUsage, PlanChangeLog, RETIRED_ADDON_CODES  # noqa: F401
from app.models.clinic_ops import CashRegisterClose, ClinicService, InsuranceCollection, InsuranceProvider, PatientInvoice, PatientInvoiceLine, PatientPackage, PrivateConsultationRate  # noqa: F401
from app.models.extras import (  # noqa: F401
    AgendaBlock, ImagingStudy, LabResult, WhatsappBroadcast, WhatsappClinicAccount, WhatsappMessageJob,
)
from app.models.saas import ClinicBilling, ClinicDiscount, ClinicPlanOverride, InvoiceIssuer, InvoicePaymentAttempt  # noqa: F401
from app.models.documents import ClinicalDocument, DocumentTemplate, SelfInvoice  # noqa: F401
from app.db.migrate import encrypt_existing_clinical_data, ensure_columns, ensure_unique_indexes
from app.models.insurance import Insurance  # noqa: F401
from app.models.prescription import Prescription, PrescriptionItem  # noqa: F401
from app.models.impersonation import ImpersonationSession  # noqa: F401
from app.models.lead import DemoRequest  # noqa: F401
from app.models.membership import ClinicInvitation, ClinicMembership  # noqa: F401
from app.messaging.models import OutboxEvent, ProcessedDomainEvent  # noqa: F401
from app.features.notifications.domain.models import NotificationDelivery  # noqa: F401
from app.models.user import User, Patient
from app.models.history import ClinicalRecord
from app.models.template import ClinicalTemplate
from app.models.clinical_layout_preference import ClinicalLayoutPreference  # noqa: F401
from app.models.consultation import Consultation, ConsultationStatus, Payment, PaymentStatus


settings = get_settings()


def _create_tables():
    """Create database tables if they don't exist (and add new columns to old ones)."""
    if settings.AUTO_CREATE_TABLES:
        Base.metadata.create_all(bind=engine)
        ensure_columns(engine)
        ensure_unique_indexes(engine)
    encrypt_existing_clinical_data(engine)  # also when tables are managed elsewhere: columns must be TEXT and encrypted


ADDON_CATALOG = [
    # code, name, description, monthly price, pricing model, released, included units, unit price, unit label
    ("whatsapp_reminders", "Recordatorios por WhatsApp", "Recordatorios automatizados desde una cuenta vinculada por QR. Usa automatización de WhatsApp Web, no la API oficial de Meta; incluye un bono mensual de mensajes.", "29.00", "metered", True, 300, "0.06", "mensajes"),
    ("online_booking", "Reserva online", "Página pública de reserva con huecos libres de cada médico (/booking?clinic=...).", "19.00", "flat", True, 0, "0", None),
    ("waiting_room", "Sala de espera virtual", "Check-in del paciente y posición en la cola. El tiempo mostrado es orientativo.", "19.00", "flat", True, 0, "0", None),
    ("patient_portal", "Portal del paciente", "Acceso del paciente por enlace de email a sus citas (con anulación), documentos y facturas.", "39.00", "flat", True, 0, "0", None),
    ("lab_integration", "Resultados de laboratorio", "Carga manual de resultados y recepción mediante API por clave de clínica. No incluye conectores preconfigurados con laboratorios.", "49.00", "flat", True, 0, "0", None),
    ("medical_imaging", "Adjuntos de imagen clínica", "Almacenamiento y visualización básica de imágenes PNG, JPG y WebP de hasta 4 MB. No es un PACS ni un visor DICOM.", "59.00", "flat", True, 0, "0", None),
    ("calendar_sync", "Calendario iCal privado", "Feed iCal privado y unidireccional de la agenda del profesional. No sincroniza cambios desde Google Calendar.", "9.00", "flat", True, 0, "0", None),
    ("e_signature", "Firma electrónica (en desarrollo)", "Pendiente de implementación y revisión jurídica. No se ofrece como firma cualificada ni se garantiza validez legal.", "19.00", "flat", False, 0, "0", None),
    ("fhir_export", "Exportación FHIR R4", "Exportación unidireccional de datos clínicos en un Bundle FHIR R4. La compatibilidad con un sistema receptor concreto no está garantizada.", "49.00", "flat", True, 0, "0", None),
]


def _seed_addons():
    """Add-on catalog. New add-ons = new row here (or via /platform/addons); gating is by code."""
    from decimal import Decimal

    db = SessionLocal()
    try:
        for code, name, desc, price, model, released, inc, uprice, label in ADDON_CATALOG:
            row = db.query(Addon).filter(Addon.code == code).first()
            if not row:
                db.add(Addon(code=code, name=name, description=desc, monthly_price=Decimal(price), pricing_model=model,
                             released=released, included_units=inc, unit_price=Decimal(uprice), unit_label=label))
            else:
                row.name, row.description = name, desc
                if code == "calendar_sync":
                    row.pricing_model = "flat"
                if row.released is None:
                    row.released = released
                if row.pricing_model == "flat" and model == "metered" and not row.included_units:
                    # Preserve existing WhatsApp prices while moving usage to bundle + overage.
                    row.pricing_model, row.included_units = model, inc
                    row.unit_price, row.unit_label = Decimal(uprice), label
        for code in RETIRED_ADDON_CODES:
            row = db.query(Addon).filter(Addon.code == code).first()
            if row:
                row.is_active = False
                row.released = False
                if code == "video_consultation":
                    row.name = "Módulo interno deshabilitado"
                    row.description = "Funcionalidad retirada del catálogo público."
                    row.monthly_price = Decimal("0")
                    row.pricing_model = "flat"
                    row.included_units = 0
                    row.unit_price = Decimal("0")
                    row.unit_label = None
                db.query(ClinicAddon).filter(
                    ClinicAddon.addon_code == code, ClinicAddon.enabled.is_(True)
                ).update({"enabled": False}, synchronize_session=False)
        db.commit()
    finally:
        db.close()


def _backfill_tenancy():
    """One-off, idempotent: attach legacy rows (clinic_id NULL) to the oldest clinic and
    repair derived data, so tenant scoping doesn't hide pre-multitenancy records."""
    import re

    from decimal import Decimal

    from app.core.security import blind_index
    from app.models.insurance import Insurance as InsuranceModel

    db = SessionLocal()
    try:
        clinic = db.query(Clinic).order_by(Clinic.id.asc()).first()
        if not clinic:
            return
        for m in (Patient, Consultation, Payment, ClinicalRecord, ClinicalTemplate, Prescription,
                  InsuranceModel, PatientConsent):
            db.query(m).filter(m.clinic_id.is_(None)).update({"clinic_id": clinic.id}, synchronize_session=False)
        db.query(User).filter(User.role == "specialist", User.is_medical_professional.is_(False)).update(
            {"is_medical_professional": True}, synchronize_session=False)
        for c in db.query(Clinic).filter(Clinic.slug.is_(None)).all():
            c.slug = re.sub(r"[^a-z0-9]+", "-", c.name.lower()).strip("-") or f"clinic-{c.id}"
        for p in db.query(Patient).filter(Patient.email_hash.is_(None)).all():
            p.email_hash = blind_index(p.email)
        # policy: owner + 2 administrative users are free on every plan; consultations are unlimited
        db.query(Plan).filter(Plan.included_users.in_([5, 10, 15, 50])).update(
            {"included_users": 2}, synchronize_session=False)
        db.query(Plan).filter(Plan.excess_user_price == 0).update(
            {"excess_user_price": Decimal("5.00")}, synchronize_session=False)
        db.commit()
        from app.features.identity.memberships import ensure_legacy_memberships

        ensure_legacy_memberships(db)
    except Exception as e:
        print(f"Error backfilling tenancy: {e}")
        db.rollback()
    finally:
        db.close()




def _seed_commercial_demo():
    """Realistic star patients with complete histories for sales demos."""
    if not settings.SEED_DEMO_DATA:
        return
    from app.services.commercial_seed import seed_commercial_demo

    db = SessionLocal()
    try:
        clinic = db.query(Clinic).order_by(Clinic.id.asc()).first()
        if clinic:
            print(f"Commercial demo seed: {seed_commercial_demo(db, clinic)}")
    except Exception as e:
        print(f"Error seeding commercial demo: {e}")
        db.rollback()
    finally:
        db.close()


def _seed_clinic_defaults():
    """Demo tariffs, insurers and commissions so the billing screens aren't empty."""
    from decimal import Decimal
    from app.core.clinic_config import default_modules_for
    from app.models.dental import ClinicLocation

    db = SessionLocal()
    try:
        clinic = db.query(Clinic).order_by(Clinic.id.asc()).first()
        if not clinic or not settings.SEED_DEMO_DATA:
            return
        modules = clinic.enabled_modules
        if modules is None:
            modules = default_modules_for(clinic.clinic_type)
        if "multi_site" in modules and not db.query(ClinicLocation).filter(
            ClinicLocation.clinic_id == clinic.id,
            ClinicLocation.is_active.is_(True),
        ).count():
            db.add(ClinicLocation(
                clinic_id=clinic.id,
                name="Sede principal demo",
                address="Dirección de muestra",
            ))
        # patient_invoicing is a core feature (price 0) — no longer needs explicit seeding
        if not db.query(ClinicService).filter(ClinicService.clinic_id == clinic.id).count():
            service_defaults = {
                "general_medicine": (("Primera consulta", "60", 45), ("Consulta de revisión", "40", 30)),
                "dental": (("Primera visita odontológica", "55", 45), ("Limpieza dental", "70", 45)),
                "physiotherapy": (("Sesión de fisioterapia", "50", 45), ("Valoración funcional", "65", 60)),
                "aesthetic": (("Valoración estética", "50", 30), ("Tratamiento facial", "120", 60)),
                "psychology": (("Primera sesión", "65", 60), ("Sesión de seguimiento", "55", 50)),
                "podiatry": (("Quiropodia", "38", 30), ("Estudio biomecánico", "75", 60)),
                "ophthalmology": (("Consulta oftalmológica", "70", 40), ("Revisión visual", "45", 30)),
                "polyclinic": (("Primera consulta", "60", 45), ("Consulta de revisión", "40", 30)),
            }
            for name, price, mins in service_defaults.get(clinic.clinic_type, service_defaults["general_medicine"]):
                db.add(ClinicService(clinic_id=clinic.id, name=name, price=Decimal(price),
                                     tax_pct=0, duration_minutes=mins))
        if "standard_billing" in modules and not db.query(InsuranceProvider).filter(InsuranceProvider.clinic_id == clinic.id).count():
            for name in ("Adeslas", "Sanitas", "DKV"):
                db.add(InsuranceProvider(clinic_id=clinic.id, name=name, payment_days=30,
                                         default_coverage_pct=Decimal("80")))
        from app.models.membership import ClinicMembership

        for membership in (
            db.query(ClinicMembership)
            .filter(
                ClinicMembership.clinic_id == clinic.id,
                (ClinicMembership.role.in_(["specialist", "medical_admin"]) | ClinicMembership.is_medical_professional.is_(True)),
                ClinicMembership.commission_pct.is_(None),
            )
            .all()
        ):
            membership.commission_pct = Decimal("60")
        db.commit()
    except Exception as e:
        print(f"Error seeding clinic defaults: {e}")
        db.rollback()
    finally:
        db.close()




def _ensure_free_plan():
    """No-op: Free plan removed — replaced by 14-day trial on Professional plan."""
    pass


def _seed_default_plan(db_session=None):
    """Create or migrate the standard hybrid workstation/clinician plans."""
    db = db_session or SessionLocal()
    owns_session = db_session is None
    try:
        from decimal import Decimal

        from app.models.saas import ClinicPlanOverride

        default_plans = [
            {
                "name": "Starter", "description": "1 puesto simultáneo y hasta 2 profesionales nominativos",
                "monthly_price": Decimal("29.00"), "currency": "EUR", "consultations_limit": 0,
                "doctors_limit": 2, "included_workstations": 1, "rooms_limit": 0, "storage_limit_gb": 10,
                "included_users": 2, "excess_user_price": Decimal("5.00"),
                "excess_consultation_price": Decimal("0"), "excess_doctor_price": Decimal("8.00"),
                "excess_workstation_price": Decimal("15.00"), "excess_room_price": Decimal("0"),
                "pricing_version": 2,
            },
            {
                "name": "Professional", "description": "3 puestos simultáneos y hasta 6 profesionales nominativos",
                "monthly_price": Decimal("59.00"), "currency": "EUR", "consultations_limit": 0,
                "doctors_limit": 6, "included_workstations": 3, "rooms_limit": 0, "storage_limit_gb": 50,
                "included_users": 2, "excess_user_price": Decimal("5.00"),
                "excess_consultation_price": Decimal("0"), "excess_doctor_price": Decimal("6.00"),
                "excess_workstation_price": Decimal("14.00"), "excess_room_price": Decimal("0"),
                "pricing_version": 2,
            },
            {
                "name": "Business", "description": "6 puestos simultáneos y hasta 12 profesionales nominativos",
                "monthly_price": Decimal("119.00"), "currency": "EUR", "consultations_limit": 0,
                "doctors_limit": 12, "included_workstations": 6, "rooms_limit": 0, "storage_limit_gb": 200,
                "included_users": 2, "excess_user_price": Decimal("5.00"),
                "excess_consultation_price": Decimal("0"), "excess_doctor_price": Decimal("5.00"),
                "excess_workstation_price": Decimal("13.00"), "excess_room_price": Decimal("0"),
                "pricing_version": 2,
            },
        ]

        for values in default_plans:
            plan = db.query(Plan).filter(Plan.name == values["name"]).first()
            if not plan:
                db.add(Plan(**values))
                continue
            if (plan.pricing_version or 0) < 2:
                # Preserve the terms clinics already signed up for; new customers get the hybrid catalog.
                clinics = db.query(Clinic).filter(Clinic.plan_id == plan.id).all()
                for clinic in clinics:
                    deal = db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic.id).first()
                    if not deal:
                        deal = ClinicPlanOverride(
                            clinic_id=clinic.id,
                            monthly_price=plan.monthly_price,
                            doctors_limit=plan.doctors_limit,
                            included_users=plan.included_users,
                            excess_doctor_price=plan.excess_doctor_price,
                            excess_user_price=plan.excess_user_price,
                            included_workstations=500,
                            excess_workstation_price=Decimal("0"),
                            notes="Tarifa anterior conservada al migrar a precios híbridos.",
                        )
                        db.add(deal)
                    else:
                        if deal.included_workstations is None:
                            deal.included_workstations = 500
                        if deal.excess_workstation_price is None:
                            deal.excess_workstation_price = Decimal("0")
                for key, value in values.items():
                    setattr(plan, key, value)

        db.commit()
        print("Hybrid pricing catalog ensured")
    except Exception as e:
        print(f"Error seeding default plans: {e}")
        db.rollback()
    finally:
        if owns_session:
            db.close()


def _assign_plan_to_clinic():
    """Assign the Starter plan to the default demo clinic if not already assigned."""
    db = SessionLocal()
    try:
        clinic = db.query(Clinic).first()
        if not clinic:
            db.close()
            return
        if clinic.plan_id:
            print(f"Clinic {clinic.id} already has plan {clinic.plan_id}")
            db.close()
            return
        starter_plan = db.query(Plan).filter(Plan.name == "Starter").first()
        if starter_plan:
            clinic.plan_id = starter_plan.id
            clinic.status = "active"
            db.commit()
            print(f"Assigned 'Starter' plan to clinic '{clinic.name}'")
    except Exception as e:
        print(f"Error assigning plan to clinic: {e}")
        db.rollback()
    finally:
        db.close()






@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle: startup and shutdown."""
    # Startup
    # Initialize Redis store (falls back to in-memory if Redis not configured)
    from app.services.redis_store import get_store

    get_store(settings.REDIS_URL if settings.REDIS_URL else None)

    _create_tables()
    _seed_default_plan()
    _ensure_free_plan()
    _seed_addons()
    _assign_plan_to_clinic()
    _backfill_tenancy()
    print(f"{settings.APP_BRAND_NAME} backend started successfully")
    yield
    # Shutdown
    print(f"{settings.APP_BRAND_NAME} backend shutting down")


# Disable OpenAPI docs in production to prevent API structure exposure
if settings.ENV == "production":
    _openapi_url = None
    _docs_url = None
    _redoc_url = None
else:
    _openapi_url = "/api/openapi.json"
    _docs_url = "/api/docs"
    _redoc_url = "/api/redoc"

app = FastAPI(
    title=settings.APP_BRAND_NAME,
    openapi_url=_openapi_url,
    docs_url=_docs_url,
    redoc_url=_redoc_url,
    lifespan=lifespan,
    redirect_slashes=False,
)


app.add_middleware(TenantMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request, call_next):
    """Tag every response with X-Request-ID and log 5xx / unhandled errors with it (support can grep it)."""
    import logging
    import uuid

    rid = (request.headers.get("x-request-id") or uuid.uuid4().hex[:12])[:64]
    try:
        response = await call_next(request)
    except Exception:
        logging.getLogger("telemed.request").exception("unhandled error id=%s %s %s", rid, request.method, request.url.path)
        raise
    if response.status_code >= 500:
        logging.getLogger("telemed.request").error("5xx id=%s %s %s -> %s", rid, request.method, request.url.path, response.status_code)
    response.headers["X-Request-ID"] = rid
    return response


@app.get("/api/health")
def health_check():
    from sqlalchemy import text

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok"}


app.include_router(api_router, prefix="/api/v1")
