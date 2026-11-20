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
from app.models.insurance import Insurance  # noqa: F401
from app.models.prescription import Prescription, PrescriptionItem  # noqa: F401
from app.models.impersonation import ImpersonationSession  # noqa: F401
from app.models.user import User, Patient
from app.models.history import ClinicalRecord
from app.models.template import ClinicalTemplate
from app.models.consultation import Consultation, ConsultationStatus, Payment, PaymentStatus


settings = get_settings()


def _create_tables():
    """Create database tables if they don't exist."""
    if settings.AUTO_CREATE_TABLES:
        Base.metadata.create_all(bind=engine)


def _seed_it_admin():
    """Create or update IT admin user from environment variables."""
    it_email = os.getenv("IT_ADMIN_EMAIL")
    it_password = os.getenv("IT_ADMIN_PASSWORD")
    it_full_name = os.getenv("IT_ADMIN_FULL_NAME", "IT Admin")

    if not (it_email and it_password):
        return

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == it_email).first()
        if not existing:
            db.add(
                User(
                    email=it_email,
                    hashed_password=get_password_hash(it_password),
                    is_active=True,
                    is_superuser=True,
                    is_medical_professional=False,
                    role="it_admin",
                    full_name=it_full_name,
                    is_first_login=False,
                )
            )
            db.commit()
        else:
            existing.role = "it_admin"
            existing.is_superuser = True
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

        default_plans = [
            Plan(
                name="Starter",
                description="Plan básico para clínicas pequeñas",
                monthly_price=Decimal("99.00"),
                currency="EUR",
                consultations_limit=50,
                doctors_limit=3,
                rooms_limit=2,
                storage_limit_gb=5,
                excess_consultation_price=Decimal("2.00"),
                excess_doctor_price=Decimal("15.00"),
                excess_room_price=Decimal("10.00"),
            ),
            Plan(
                name="Professional",
                description="Plan para clínicas en crecimiento",
                monthly_price=Decimal("199.00"),
                currency="EUR",
                consultations_limit=200,
                doctors_limit=10,
                rooms_limit=5,
                storage_limit_gb=20,
                excess_consultation_price=Decimal("1.50"),
                excess_doctor_price=Decimal("12.00"),
                excess_room_price=Decimal("8.00"),
            ),
            Plan(
                name="Enterprise",
                description="Plan para grandes clínicas y grupos médicos",
                monthly_price=Decimal("499.00"),
                currency="EUR",
                consultations_limit=1000,
                doctors_limit=50,
                rooms_limit=20,
                storage_limit_gb=100,
                excess_consultation_price=Decimal("1.00"),
                excess_doctor_price=Decimal("10.00"),
                excess_room_price=Decimal("5.00"),
            ),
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
        consultation_types = ["video", "phone", "in-person"]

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
                clinic_id=doctor.clinic_id,
                consultation_type=random.choice(consultation_types),
                specialty=random.choice(specialties),
                reason_for_visit=random.choice(reasons),
                scheduled_at=scheduled,
                duration_minutes=random.choice([15, 30, 45]),
                status=status,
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
                    clinic_id=doctor.clinic_id,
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
    _create_tables()
    _seed_it_admin()
    _seed_default_plan()
    _seed_demo_data()
    _assign_plan_to_clinic()
    print("Telemed backend started successfully")
    yield
    # Shutdown
    print("Telemed backend shutting down")


app = FastAPI(
    title="Telemedicine Platform",
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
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
