import os
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.api_v1 import api_router
from app.core.config import get_settings
from app.core.security import get_password_hash
from app.core.tenant_middleware import TenantMiddleware
from app.db.session import Base, SessionLocal, engine
from app.services.audit import log_access
from app.models import consultation  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.clinic import Clinic  # noqa: F401
from app.models.consent import PatientConsent  # noqa: F401
from app.models.plan import Plan, ClinicUsage, ClinicLimitOverride, Invoice  # noqa: F401
from app.models.addon import Addon, ClinicAddon, AddonUsage, PlanChangeLog  # noqa: F401
from app.models.clinic_ops import ClinicService, InsuranceCollection, InsuranceProvider, PatientInvoice, PatientInvoiceLine, PatientPackage, PrivateConsultationRate  # noqa: F401
from app.models.extras import AgendaBlock, ImagingStudy, LabResult, WhatsappBroadcast  # noqa: F401
from app.models.saas import ClinicBilling, ClinicDiscount, ClinicPlanOverride, InvoiceIssuer, InvoicePaymentAttempt  # noqa: F401
from app.models.documents import ClinicalDocument, DocumentTemplate, SelfInvoice  # noqa: F401
from app.db.migrate import ensure_columns
from app.models.insurance import Insurance  # noqa: F401
from app.models.prescription import Prescription, PrescriptionItem  # noqa: F401
from app.models.impersonation import ImpersonationSession  # noqa: F401
from app.models.user import User, Patient
from app.models.history import ClinicalRecord
from app.models.template import ClinicalTemplate
from app.models.consultation import Consultation, ConsultationStatus, Payment, PaymentStatus


settings = get_settings()


def _create_tables():
    """Create database tables if they don't exist (and add new columns to old ones)."""
    if settings.AUTO_CREATE_TABLES:
        Base.metadata.create_all(bind=engine)
        ensure_columns(engine)


ADDON_CATALOG = [
    # code, name, description, monthly price, pricing model, released, included units, unit price, unit label
    ("whatsapp_reminders", "Recordatorios por WhatsApp", "Marca en la agenda a qué pacientes recordar la cita; WhatsApp 24 h y 1 h antes. Incluye un bono mensual de mensajes.", "29.00", "metered", True, 300, "0.06", "mensajes"),
    ("online_booking", "Reserva online", "Página pública de reserva con huecos libres de cada médico (/booking?clinic=...).", "19.00", "flat", True, 0, "0", None),
    ("waiting_room", "Sala de espera virtual", "Cola de pacientes en espera con posición y tiempo estimado.", "19.00", "flat", True, 0, "0", None),
    ("video_consultation", "Videoconsulta", "Consultas por vídeo seguras (Jitsi) integradas en la cita. Incluye un bono mensual de minutos.", "35.00", "metered", True, 600, "0.03", "minutos"),
    ("patient_portal", "Portal del paciente", "Acceso del paciente por enlace de email a sus citas (con anulación), recetas, documentos y facturas.", "39.00", "flat", True, 0, "0", None),
    ("insurer_gateway", "Pasarela de aseguradoras", "Conexión directa con sociedades médicas (Adeslas, Sanitas, Asisa...) para validar la tarjeta y facturar automáticamente.", "59.00", "flat", False, 0, "0", None),
    ("signature_pad", "Firma biométrica", "Licencia por cada tableta de firma en recepción (consentimientos y documentos).", "9.00", "per_unit", False, 0, "0", None),
    ("lab_integration", "Integración con laboratorios", "Pedir analíticas y recibir resultados dentro de la historia clínica.", "49.00", "flat", True, 0, "0", None),
    ("medical_imaging", "Imagen médica", "Almacenamiento y visor de radiografías y dermatoscopías.", "59.00", "flat", True, 0, "0", None),
    ("calendar_sync", "Sincronización de calendarios", "Google Calendar / iCal para médicos y pacientes.", "9.00", "per_user", True, 0, "0", None),
    ("e_signature", "Firma electrónica", "Firma con validez legal de recetas, partes y consentimientos.", "19.00", "flat", False, 0, "0", None),
    ("fhir_export", "Interoperabilidad FHIR", "Exportación e integración con sistemas de historia clínica regionales.", "49.00", "flat", True, 0, "0", None),
    ("patient_invoicing", "Facturación al paciente", "Emitir facturas a pacientes privados (sin aseguradora) con número fiscal, cadena hash VeriFactu y envío por email. Funcionalidad base incluida.", "0.00", "flat", True, 0, "0", None),
]


RELEASED_NOW = {"patient_portal", "lab_integration", "medical_imaging", "calendar_sync", "fhir_export", "patient_invoicing"}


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
                if row.released is None:
                    row.released = released
                if code in RELEASED_NOW and row.released is False:
                    row.released = True  # feature now exists; price/description edits are left alone
                if row.pricing_model == "flat" and model == "metered" and not row.included_units:
                    # first deploy of metering: move WhatsApp/video to bundle + overage (price edits stay untouched)
                    row.pricing_model, row.included_units = model, inc
                    row.unit_price, row.unit_label = Decimal(uprice), label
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
        db.query(User).filter(User.clinic_id.is_(None), User.is_superuser.isnot(True)).update(
            {"clinic_id": clinic.id}, synchronize_session=False)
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
    except Exception as e:
        print(f"Error backfilling tenancy: {e}")
        db.rollback()
    finally:
        db.close()


def _seed_full_demo():
    """Rich multi-specialty demo (team, agenda, notes, invoices...) in the primary demo clinic. Opt out with DEMO_FULL_DATA=0."""
    if not settings.SEED_DEMO_DATA or os.getenv("DEMO_FULL_DATA", "1") != "1":
        return
    from app.services.demo_seed import seed_full_demo

    db = SessionLocal()
    try:
        clinic = db.query(Clinic).order_by(Clinic.id.asc()).first()
        if clinic:
            print(f"Full demo seed: {seed_full_demo(db, clinic)}")
    except Exception as e:
        print(f"Error seeding full demo: {e}")
        db.rollback()
    finally:
        db.close()


def _seed_commercial_demo():
    """Realistic star patients with complete histories for sales demos. Runs after _seed_full_demo()."""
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

    db = SessionLocal()
    try:
        clinic = db.query(Clinic).order_by(Clinic.id.asc()).first()
        if not clinic or not settings.SEED_DEMO_DATA:
            return
        # patient_invoicing is a core feature (price 0) — no longer needs explicit seeding
        if not db.query(ClinicService).filter(ClinicService.clinic_id == clinic.id).count():
            for name, price, mins in (("Primera consulta", "60", 45), ("Consulta de revisión", "40", 30),
                                      ("Videoconsulta", "35", 20)):
                db.add(ClinicService(clinic_id=clinic.id, name=name, price=Decimal(price),
                                     tax_pct=0, duration_minutes=mins))
        if not db.query(InsuranceProvider).filter(InsuranceProvider.clinic_id == clinic.id).count():
            for name in ("Adeslas", "Sanitas", "DKV"):
                db.add(InsuranceProvider(clinic_id=clinic.id, name=name, payment_days=30,
                                         default_coverage_pct=Decimal("80")))
        for u in db.query(User).filter(User.clinic_id == clinic.id, User.is_medical_professional.is_(True),
                                       User.commission_pct.is_(None)).all():
            u.commission_pct = Decimal("60")
        db.commit()
    except Exception as e:
        print(f"Error seeding clinic defaults: {e}")
        db.rollback()
    finally:
        db.close()




def _ensure_free_plan():
    """The Free plan always exists: lets a prospect explore the product (hard caps, no invoices, no card)."""
    from decimal import Decimal

    db = SessionLocal()
    try:
        if not db.query(Plan).filter(Plan.is_free.is_(True)).first():
            db.add(Plan(name="Free", description="Prueba el producto sin coste: 2 facultativos, 2 usuarios administrativos, sin add-ons de pago",
                        monthly_price=Decimal("0"), currency="EUR", consultations_limit=0, doctors_limit=2, rooms_limit=0,
                        storage_limit_gb=1, included_users=2, excess_user_price=Decimal("0"), excess_doctor_price=Decimal("0"),
                        excess_consultation_price=Decimal("0"), excess_room_price=Decimal("0"), is_free=True))
            db.commit()
    finally:
        db.close()


def _seed_default_plan():
    """Create default SaaS plans if they don't exist."""
    db = SessionLocal()
    try:
        existing = db.query(Plan).count()
        if existing > 0:
            print(f"Plans already exist ({existing}), skipping plan seed")
            db.close()
            return

        from decimal import Decimal

        # Pricing is per LICENCE: unlimited patients/consultations, owner + 2 admin users free,
        # doctors_limit = facultativos included in the base price, extra ones at excess_doctor_price.
        default_plans = [
            Plan(name="Starter", description="Clínica pequeña: 1 facultativo incluido", monthly_price=Decimal("29.00"),
                 currency="EUR", consultations_limit=0, doctors_limit=1, rooms_limit=0, storage_limit_gb=10,
                 included_users=2, excess_user_price=Decimal("5.00"), excess_consultation_price=Decimal("0"),
                 excess_doctor_price=Decimal("29.00"), excess_room_price=Decimal("0")),
            Plan(name="Professional", description="Clínica en crecimiento: 3 facultativos incluidos", monthly_price=Decimal("79.00"),
                 currency="EUR", consultations_limit=0, doctors_limit=3, rooms_limit=0, storage_limit_gb=50,
                 included_users=2, excess_user_price=Decimal("5.00"), excess_consultation_price=Decimal("0"),
                 excess_doctor_price=Decimal("25.00"), excess_room_price=Decimal("0")),
            Plan(name="Business", description="Grupo médico: 7 facultativos incluidos", monthly_price=Decimal("149.00"),
                 currency="EUR", consultations_limit=0, doctors_limit=7, rooms_limit=0, storage_limit_gb=200,
                 included_users=2, excess_user_price=Decimal("4.00"), excess_consultation_price=Decimal("0"),
                 excess_doctor_price=Decimal("19.00"), excess_room_price=Decimal("0")),
        ]
        for plan in default_plans:
            db.add(plan)
        db.commit()
        print(f"Created {len(default_plans)} default plans")
    except Exception as e:
        print(f"Error seeding default plans: {e}")
        db.rollback()
    finally:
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


def _seed_demo_consultations(doctor_id: int):
    """Seed demo consultations and payments for the financial dashboard."""
    if not settings.SEED_DEMO_DATA:
        return

    db = SessionLocal()
    try:
        # Only seed if no consultations exist yet
        existing = db.query(Consultation).count()
        if existing > 0:
            print(f"Demo seed: {existing} consultations already exist, skipping")
            db.close()
            return

        import random
        from datetime import timedelta

        doctor_clinic_id = db.query(User.clinic_id).filter(User.id == doctor_id).scalar()
        patients = db.query(Patient).all()
        if not patients:
            print("Demo seed: no patients to create consultations")
            db.close()
            return

        specialties = [
            "Medicina de familia", "Cardiología", "Dermatología",
            "Pediatría", "Traumatología", "Neurología", "Psiquiatría",
        ]
        reasons = [
            "Revisión periódica", "Consulta por síntomas", "Seguimiento tratamiento",
            "Segunda opinión", "Control post-operatorio", "Consulta urgente",
        ]
        consultation_types = ["video", "phone", "in_person"]

        # Create consultations spread across the last 3 months
        now = datetime.utcnow()
        consultations_created = 0
        payments_created = 0

        for i in range(30):  # 30 demo consultations
            patient = random.choice(patients)
            days_ago = random.randint(1, 90)
            scheduled = now - timedelta(days=days_ago, hours=random.randint(0, 12))

            # Determine status based on timing
            if days_ago > 5:
                status = random.choice([
                    ConsultationStatus.COMPLETED,
                    ConsultationStatus.COMPLETED,
                    ConsultationStatus.COMPLETED,
                    ConsultationStatus.CANCELLED,
                    ConsultationStatus.NO_SHOW,
                ])
            else:
                status = random.choice([
                    ConsultationStatus.COMPLETED,
                    ConsultationStatus.CONFIRMED,
                    ConsultationStatus.IN_PROGRESS,
                ])

            consultation = Consultation(
                patient_id=patient.id,
                doctor_id=doctor_id,
                clinic_id=doctor_clinic_id,
                consultation_type=random.choice(consultation_types),
                specialty=random.choice(specialties),
                reason_for_visit=random.choice(reasons),
                scheduled_at=scheduled,
                duration_minutes=random.choice([15, 30, 45]),
                status=status,
                price=random.choice([35.0, 40.0, 60.0]),
                jitsi_room_name=f"room-{i}" if status in [ConsultationStatus.IN_PROGRESS, ConsultationStatus.COMPLETED] else None,
                started_at=scheduled if status in [ConsultationStatus.IN_PROGRESS, ConsultationStatus.COMPLETED] else None,
                ended_at=(scheduled + timedelta(minutes=30)) if status == ConsultationStatus.COMPLETED else None,
                created_at=scheduled - timedelta(hours=1),
            )
            db.add(consultation)
            db.flush()

            # Create payment for completed/confirmed consultations
            if status in [ConsultationStatus.COMPLETED, ConsultationStatus.CONFIRMED]:
                amount = random.choice([25.0, 35.0, 45.0, 55.0, 65.0])
                payment_status = (
                    PaymentStatus.COMPLETED
                    if status == ConsultationStatus.COMPLETED
                    else PaymentStatus.PENDING
                )
                payment = Payment(
                    consultation_id=consultation.id,
                    clinic_id=doctor_clinic_id,
                    amount=amount,
                    currency="EUR",
                    status=payment_status,
                    completed_at=consultation.ended_at if payment_status == PaymentStatus.COMPLETED else None,
                    created_at=scheduled - timedelta(hours=1),
                )
                db.add(payment)
                payments_created += 1

            consultations_created += 1
            db.commit()

        print(
            f"Demo seed: created {consultations_created} consultations, "
            f"{payments_created} payments"
        )
    except Exception as e:
        print(f"Error seeding demo consultations: {e}")
        db.rollback()
    finally:
        db.close()


def _seed_demo_data():
    """Seed demo doctor, patients, and clinical records."""
    if not settings.SEED_DEMO_DATA:
        return

    db = SessionLocal()
    try:
        doctor_email = os.getenv("DEFAULT_DOCTOR_EMAIL", "beatrizjc87@gmail.com")
        doctor_full_name = os.getenv(
            "DEFAULT_DOCTOR_FULL_NAME", "Beatriz Jiménez Canet"
        )
        doctor_specialty = os.getenv("DEFAULT_DOCTOR_SPECIALTY", "Medicina de familia")
        doctor_password = os.getenv("DEFAULT_DOCTOR_PASSWORD", "ChangeMe123!")
        force_doctor_password = os.getenv("FORCE_DEFAULT_DOCTOR_PASSWORD", "0") == "1"

        print(
            "Demo seed enabled: "
            f"doctor_email={doctor_email} "
            f"force_doctor_password={force_doctor_password} "
            f"target_patients={os.getenv('DEMO_PATIENTS_COUNT', '100')}"
        )

        doctor = db.query(User).filter(User.email == doctor_email).first()
        if not doctor:
            doctor = User(
                email=doctor_email,
                hashed_password=get_password_hash(doctor_password),
                is_active=True,
                is_superuser=False,
                is_medical_professional=True,
                role="specialist",
                full_name=doctor_full_name,
                specialty=doctor_specialty,
                is_first_login=False,
            )
            db.add(doctor)
            db.commit()
            db.refresh(doctor)
            print(f"Demo seed: created default doctor {doctor_email}")
        elif force_doctor_password:
            doctor.hashed_password = get_password_hash(doctor_password)
            doctor.is_active = True
            doctor.is_medical_professional = True
            doctor.role = doctor.role or "specialist"
            doctor.is_first_login = False
            db.commit()
            print(f"Demo seed: updated password for default doctor {doctor_email}")
        else:
            print(f"Demo seed: default doctor exists {doctor_email}")

        # Seed demo patients and clinical records
        target_patients = int(os.getenv("DEMO_PATIENTS_COUNT", "100"))
        existing_patients = db.query(Patient).count()
        created = 0
        if existing_patients < target_patients:
            import random

            to_create = target_patients - existing_patients
            print(
                f"Demo seed: patients existing={existing_patients} "
                f"target={target_patients} to_create={to_create}"
            )

            first_names = [
                "María", "Lucía", "Paula", "Carmen", "Sara",
                "Laura", "Elena", "Claudia", "Ana", "Marta",
                "Juan", "Luis", "Pedro", "Carlos", "Javier",
                "Daniel", "Sergio", "Manuel", "Alberto", "Diego",
            ]
            last_names = [
                "García", "Fernández", "González", "Rodríguez", "López",
                "Martínez", "Sánchez", "Pérez", "Gómez", "Ruiz",
                "Hernández", "Jiménez", "Díaz", "Moreno", "Álvarez", "Muñoz",
            ]

            complaints = [
                "Fiebre y malestar general", "Dolor de garganta", "Tos persistente",
                "Dolor lumbar", "Cefalea", "Dolor abdominal", "Insomnio",
                "Ansiedad", "Revisión de HTA", "Control de diabetes",
            ]
            backgrounds = [
                "No antecedentes de interés", "HTA", "Diabetes tipo 2",
                "Asma", "Dislipemia", "Hipotiroidismo", "Migraña", "Ansiedad",
            ]
            plans = [
                "Reposo e hidratación. Paracetamol si precisa.",
                "Solicitar analítica básica y control en 7 días.",
                "Derivar a especialista si no mejora en 2 semanas.",
                "Ajuste de tratamiento y control de constantes.",
                "Educación sanitaria y seguimiento.",
            ]
            allergies = [
                "Sin alergias conocidas", "Alergia a penicilina",
                "Alergia a AINEs", "Alergia estacional (polen)",
            ]
            medications = [
                "Ninguna", "Enalapril 10mg", "Metformina 850mg",
                "Salbutamol inhalador", "Atorvastatina 20mg", "Levotiroxina 50mcg",
            ]

            for i in range(target_patients - existing_patients):
                first_name = random.choice(first_names)
                last_name = random.choice(last_names)
                email = f"{first_name.lower()}.{last_name.lower()}{i + existing_patients}@demo.com"
                phone = f"6{random.randint(10000000, 99999999)}"
                patient = Patient(
                    full_name=f"{first_name} {last_name}",
                    email=email,
                    phone=phone,
                )
                db.add(patient)
                db.flush()

                for _ in range(random.randint(1, 3)):
                    db.add(
                        ClinicalRecord(
                            patient_id=patient.id,
                            chief_complaint=random.choice(complaints),
                            background=random.choice(backgrounds),
                            assessment="Evolución favorable. Sin signos de alarma.",
                            plan=random.choice(plans),
                            allergies=random.choice(allergies),
                            medications=random.choice(medications),
                        )
                    )
                db.commit()
                created += 1

            print(
                f"Seeded demo data: doctor={doctor_email} patients_created={created}"
            )
        else:
            print("Demo seed: no patients created")

        # Seed demo clinical templates
        print("Seeding demo clinical templates...")
        existing_templates = db.query(ClinicalTemplate).count()
        if existing_templates == 0:
            demo_templates = [
                ClinicalTemplate(
                    name="Hipertensión arterial",
                    description="Control y seguimiento de HTA",
                    chief_complaint="Hipertensión arterial",
                    background="Paciente con diagnóstico de HTA en tratamiento. No adherencia al tratamiento.",
                    assessment="HTA no controlada. Riesgo cardiovascular elevado.",
                    plan="Reforzar adherencia a medicación. Cambio de estilo de vida. Control de TA en 4 semanas.",
                    allergies="Ninguna conocida",
                    medications="Losartán 50 mg/día, AAS 100 mg/día",
                    created_at=datetime.utcnow(),
                    created_by_id=doctor.id,
                ),
                ClinicalTemplate(
                    name="Diabetes mellitus tipo 2",
                    description="Seguimiento de DM2",
                    chief_complaint="Diabetes mellitus tipo 2",
                    background="Paciente diabético con mal control glucémico. Sedentarismo.",
                    assessment="DM2 descompensada. Riesgo de complicaciones crónicas.",
                    plan="Ajuste de metformina. Dieta low-carb. Ejercicio 30 min/día. "
                    "Hemoglobina glicosilada en 3 meses.",
                    allergies="Ninguna conocida",
                    medications="Metformina 850 mg BID, Sitagliptina 100 mg/día",
                    created_at=datetime.utcnow(),
                    created_by_id=doctor.id,
                ),
                ClinicalTemplate(
                    name="Infección respiratoria aguda",
                    description="Cuadro gripal/resfriado común",
                    chief_complaint="Tos, fiebre y malestar general",
                    background="Cuadro de 3 días de evolución. Contacto con casos similares.",
                    assessment="Infección viral de vías aéreas superiores. Sin neumonía.",
                    plan="Tratamiento sintomático. Reposo. Hidratación. Reevaluar si persiste fiebre >5 días.",
                    allergies="Penicilina",
                    medications="Paracetamol 500 mg c/6h si dolor/fiebre",
                    created_at=datetime.utcnow(),
                    created_by_id=doctor.id,
                ),
                ClinicalTemplate(
                    name="Ansiedad/estrés",
                    description="Trastorno de ansiedad generalizada",
                    chief_complaint="Ansiedad y dificultad para dormir",
                    background="Paciente refiere estrés laboral. Irritabilidad. Palpitaciones.",
                    assessment="Trastorno de ansiedad generalizada. Sin depresión mayor.",
                    plan="Técnicas de relajación. Ejercicio regular. Considerar psicoterapia. "
                    "Reevaluar en 4 semanas.",
                    allergies="Ninguna conocida",
                    medications="Sin medicación actual. Valorar SSRIs si no mejora.",
                    created_at=datetime.utcnow(),
                    created_by_id=doctor.id,
                ),
                ClinicalTemplate(
                    name="Dolor lumbar crónico",
                    description="Lumbalgia mecánica crónica",
                    chief_complaint="Dolor lumbar crónico",
                    background="Dolor >6 meses. Empeora con sedestación prolongada. No irradiación a piernas.",
                    assessment="Lumbalgia mecánica crónica. Sin signos de alarma neurológicos.",
                    plan="Fisioterapia. Ejercicios de core. Evitar sedestación prolongada. NSAIDs puntuales.",
                    allergies="Ibuprofeno",
                    medications="Paracetamol 1 g c/8h si dolor, Metocarbamol 400 mg c/8h si contractura",
                    created_at=datetime.utcnow(),
                    created_by_id=doctor.id,
                ),
            ]
            for t in demo_templates:
                db.add(t)
            db.commit()
            print(f"Created {len(demo_templates)} demo templates")
        else:
            print(f"Templates already exist ({existing_templates}), skipping template seed")

    except Exception as e:
        print(f"Error during demo seed: {e}")
        db.rollback()
    finally:
        db.close()

    # Seed demo consultations and payments (separate DB session)
    # Re-query the doctor ID since the previous session is closed
    db2 = SessionLocal()
    try:
        doctor_email = os.getenv("DEFAULT_DOCTOR_EMAIL", "beatrizjc87@gmail.com")
        doctor = db2.query(User).filter(User.email == doctor_email).first()
        if doctor:
            _seed_demo_consultations(doctor.id)
    finally:
        db2.close()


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
    _seed_demo_data()
    _assign_plan_to_clinic()
    _backfill_tenancy()
    _seed_clinic_defaults()
    _seed_full_demo()
    _seed_commercial_demo()
    reminder_task = None
    if os.getenv("REMINDERS_ENABLED", "1") == "1":
        import asyncio

        from app.services.reminder_scheduler import loop as reminder_loop

        reminder_task = asyncio.create_task(reminder_loop())
    print("Telemed backend started successfully")
    yield
    # Shutdown
    if reminder_task:
        reminder_task.cancel()
    print("Telemed backend shutting down")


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
    title="Telemedicine Platform",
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


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


app.include_router(api_router, prefix="/api/v1")
