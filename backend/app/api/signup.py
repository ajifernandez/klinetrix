"""Self-service sign-up on the FREE plan: a prospect creates a clinic + owner and lands inside with demo data."""
import logging
import os
import re
import secrets
import time
from datetime import datetime, timedelta
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.clinic_config import (
    CLINIC_PROFILES,
    ClinicType,
    clinic_type_for_specialties,
    resolve_modules,
    validate_available_specialties,
)
from app.core.security import create_access_token, create_refresh_token, get_password_hash
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.clinic_ops import ClinicService
from app.models.dental import ClinicLocation, DentalChair, DentalTreatmentCatalog
from app.models.consultation import Consultation, ConsultationStatus
from app.models.plan import Plan
from app.models.membership import ClinicMembership
from app.models.consent import PatientConsent
from app.models.nutrition import NutritionAssessment
from app.models.tanita import TanitaMeasurement
from app.features.identity.memberships import clinical_membership_filter
from app.features.clinical_management.application.therapy_seed import seed_therapy_example
from app.features.clinical_management.application.audiology_seed import seed_audiology_example
from app.features.clinical_management.application.diagnostic_seed import seed_diagnostic_example
from app.models.user import Patient, User
from app.services.plan_history import log_change
from app.services.workstation_sessions import reserve_workstation_session

router = APIRouter()

# ponytail: in-memory per-process counter; use Redis/DB if you run several backend replicas or get abused
_hits: dict[str, list[float]] = {}
MAX_PER_HOUR = 5


class SignupIn(BaseModel):
    clinic_name: str = Field(min_length=2, max_length=120)
    owner_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    preferred_language: Literal["es", "en"] = "es"
    clinic_type: ClinicType | None = None
    clinic_specialties: list[str] | None = Field(default=None, min_length=1)
    demo_data: bool = True
    website: str | None = None  # honeypot: real users never fill it
    turnstile_token: str | None = None  # Cloudflare Turnstile token (optional)

    @field_validator("clinic_specialties")
    @classmethod
    def validate_specialties(cls, specialties: list[str] | None) -> list[str] | None:
        if specialties is None:
            return None
        return validate_available_specialties(specialties)

    @field_validator("clinic_type")
    @classmethod
    def validate_legacy_type(cls, clinic_type: ClinicType | None) -> ClinicType | None:
        if clinic_type is not None:
            validate_available_specialties([clinic_type.value])
        return clinic_type


def _rate_limit(ip: str) -> None:
    now = time.time()
    hits = [t for t in _hits.get(ip, []) if now - t < 3600]
    if len(hits) >= MAX_PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="Demasiados registros desde esta red. Inténtalo más tarde.")
    _hits[ip] = hits + [now]


def _verify_turnstile(token: str | None) -> None:
    """Verify Cloudflare Turnstile; never accept an unverified signup when enabled."""
    settings = get_settings()
    if not settings.TURNSTILE_SECRET_KEY:
        if settings.TURNSTILE_REQUIRED:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="La verificación de seguridad no está disponible. Inténtalo más tarde.")
        return  # Turnstile not configured — fall back to honeypot + rate limiting
    if not token:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Completa la verificación de seguridad para continuar.")
    try:
        with httpx.Client(timeout=5) as client:
            resp = client.post(
                "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                data={"secret": settings.TURNSTILE_SECRET_KEY, "response": token},
            )
            resp.raise_for_status()
        result = resp.json()
        if result.get("success") is not True:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Verificación de seguridad fallida. Recarga la página e inténtalo de nuevo.")
    except HTTPException:
        raise
    except Exception as exc:
        logging.getLogger(__name__).warning("Turnstile verification unavailable: %s", type(exc).__name__)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="No se pudo validar la verificación de seguridad. Inténtalo de nuevo.") from exc


def _slug(db: Session, name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:30] or "clinica"
    slug = base
    while db.query(Clinic).filter(Clinic.slug == slug).first():
        slug = f"{base}-{secrets.token_hex(2)}"
    return slug


TRIAL_DAYS = 14


def seed_demo(db: Session, clinic: Clinic) -> None:
    """Example data so the prospect can see the agenda, billing and patient screens working."""
    from decimal import Decimal

    examples = {
        "general_medicine": (
            "Dra. Laura Demo", "Medicina de familia",
            (("Primera consulta", "60", 45), ("Consulta de revisión", "40", 30)),
            (("Ana Martín (ejemplo)", "Revisión anual"), ("Luis Gómez (ejemplo)", "Dolor lumbar"),
             ("Marta Ruiz (ejemplo)", "Control de tensión"), ("Pablo Serra (ejemplo)", "Primera visita")),
        ),
        "dental": (
            "Dr. Alex Demo", "Odontología General",
            (("Primera visita odontológica", "55", 45), ("Limpieza dental", "70", 45), ("Revisión dental", "35", 30)),
            (("Ana Martín (ejemplo)", "Revisión bucodental"), ("Luis Gómez (ejemplo)", "Limpieza dental"),
             ("Marta Ruiz (ejemplo)", "Valoración de caries"), ("Pablo Serra (ejemplo)", "Primera visita odontológica")),
        ),
        "physiotherapy": (
            "Alex Demo", "Fisioterapia",
            (("Sesión de fisioterapia", "50", 45), ("Valoración funcional", "65", 60)),
            (("Ana Martín (ejemplo)", "Dolor lumbar"), ("Luis Gómez (ejemplo)", "Rehabilitación de hombro"),
             ("Marta Ruiz (ejemplo)", "Readaptación funcional"), ("Pablo Serra (ejemplo)", "Valoración inicial")),
        ),
        "aesthetic": (
            "Dra. Alex Demo", "Medicina estética",
            (("Valoración estética", "50", 30), ("Tratamiento facial", "120", 60)),
            (("Ana Martín (ejemplo)", "Valoración facial"), ("Luis Gómez (ejemplo)", "Seguimiento de tratamiento"),
             ("Marta Ruiz (ejemplo)", "Consulta dermatológica"), ("Pablo Serra (ejemplo)", "Primera valoración")),
        ),
        "psychology": (
            "Alex Demo", "Psicología",
            (("Primera sesión", "65", 60), ("Sesión de seguimiento", "55", 50)),
            (("Ana Martín (ejemplo)", "Primera sesión"), ("Luis Gómez (ejemplo)", "Seguimiento terapéutico"),
             ("Marta Ruiz (ejemplo)", "Sesión de psicología"), ("Pablo Serra (ejemplo)", "Valoración inicial")),
        ),
        "podiatry": (
            "Alex Demo", "Podología",
            (("Quiropodia", "38", 30), ("Estudio biomecánico", "75", 60)),
            (("Ana Martín (ejemplo)", "Quiropodia"), ("Luis Gómez (ejemplo)", "Estudio biomecánico"),
             ("Marta Ruiz (ejemplo)", "Valoración de pisada"), ("Pablo Serra (ejemplo)", "Primera visita")),
        ),
        "ophthalmology": (
            "Dra. Alex Demo", "Oftalmología",
            (("Consulta oftalmológica", "70", 40), ("Revisión visual", "45", 30)),
            (("Ana Martín (ejemplo)", "Revisión visual"), ("Luis Gómez (ejemplo)", "Valoración oftalmológica"),
             ("Marta Ruiz (ejemplo)", "Control de visión"), ("Pablo Serra (ejemplo)", "Primera visita")),
        ),
        "nutrition": (
            "Dra. Paula Demo", "Nutrición y dietética",
            (("Valoración nutricional", "65", 60), ("Seguimiento nutricional", "45", 30)),
            (("Ana Martín (ejemplo)", "Valoración nutricional inicial"), ("Luis Gómez (ejemplo)", "Seguimiento de hábitos"),
             ("Marta Ruiz (ejemplo)", "Revisión nutricional"), ("Pablo Serra (ejemplo)", "Seguimiento de objetivos")),
        ),
        "speech_therapy": (
            "Dra. Laura Demo", "Logopedia",
            (("Valoración logopédica", "60", 45), ("Sesión de logopedia", "45", 45)),
            (("Ana Martín (ejemplo)", "Valoración de comunicación"), ("Luis Gómez (ejemplo)", "Sesión de seguimiento"),
             ("Marta Ruiz (ejemplo)", "Revisión de objetivos"), ("Pablo Serra (ejemplo)", "Primera sesión")),
        ),
        "occupational_therapy": (
            "Alex Demo", "Terapia ocupacional",
            (("Valoración funcional", "65", 60), ("Sesión de terapia ocupacional", "50", 45)),
            (("Ana Martín (ejemplo)", "Valoración funcional"), ("Luis Gómez (ejemplo)", "Sesión de seguimiento"),
             ("Marta Ruiz (ejemplo)", "Revisión de objetivos"), ("Pablo Serra (ejemplo)", "Primera sesión")),
        ),
        "chiropractic": (
            "Dr. Alex Demo", "Quiropráctica",
            (("Valoración quiropráctica", "65", 45), ("Sesión de seguimiento", "50", 30)),
            (("Ana Martín (ejemplo)", "Valoración inicial"), ("Luis Gómez (ejemplo)", "Seguimiento de sesión"),
             ("Marta Ruiz (ejemplo)", "Revisión de objetivos"), ("Pablo Serra (ejemplo)", "Primera sesión")),
        ),
        "audiology": (
            "Dra. Ana Demo", "Audiología",
            (("Valoración auditiva", "65", 45), ("Revisión auditiva", "45", 30)),
            (("Ana Martín (ejemplo)", "Valoración auditiva"), ("Luis Gómez (ejemplo)", "Revisión de resultados"),
             ("Marta Ruiz (ejemplo)", "Seguimiento auditivo"), ("Pablo Serra (ejemplo)", "Primera evaluación")),
        ),
        "ambulatory_diagnostics": (
            "Dra. Laura Demo", "Diagnóstico ambulatorio",
            (("Prueba ambulatoria", "75", 45), ("Revisión de resultados", "40", 30)),
            (("Ana Martín (ejemplo)", "Prueba ambulatoria"), ("Luis Gómez (ejemplo)", "Revisión de resultados"),
             ("Marta Ruiz (ejemplo)", "Valoración de prueba"), ("Pablo Serra (ejemplo)", "Primera prueba")),
        ),
        "polyclinic": (
            "Alex Demo", "Medicina general",
            (("Primera consulta", "60", 45), ("Consulta de revisión", "40", 30)),
            (("Ana Martín (ejemplo)", "Consulta de medicina general"), ("Luis Gómez (ejemplo)", "Revisión odontológica"),
             ("Marta Ruiz (ejemplo)", "Sesión de fisioterapia"), ("Pablo Serra (ejemplo)", "Primera visita")),
        ),
    }
    selected_profiles = list(clinic.clinic_specialties or [])
    if not selected_profiles:
        selected_profiles = [clinic.clinic_type or "general_medicine"]
    profile_examples = [
        (code, examples[code]) for code in selected_profiles if code in examples
    ] or [("general_medicine", examples["general_medicine"])]
    modules = clinic.enabled_modules or resolve_modules(
        clinic.clinic_specialties, clinic.module_overrides, clinic.clinic_type
    )
    services_by_name = {}
    for _, (_, _, services, _) in profile_examples:
        for name, price, mins in services:
            services_by_name.setdefault(name, (price, mins))
    for name, (price, mins) in services_by_name.items():
        db.add(ClinicService(
            clinic_id=clinic.id, name=name, price=Decimal(price), tax_pct=0,
            duration_minutes=mins,
        ))
    location = None
    chairs = []
    if "multi_site" in modules or "agenda_by_chair" in modules:
        location = ClinicLocation(clinic_id=clinic.id, name="Sede de ejemplo", address="Dirección de muestra")
        db.add(location)
        db.flush()
    if "agenda_by_chair" in modules and location:
        for chair_name in ("Sillón 1", "Sillón 2"):
            chair = DentalChair(clinic_id=clinic.id, location_id=location.id, name=chair_name)
            db.add(chair)
            chairs.append(chair)
        db.flush()
    if "dental" in selected_profiles:
        for code, name, price, duration in (
            ("OD-001", "Primera visita odontológica", "55", 45),
            ("OD-002", "Limpieza dental", "70", 45),
            ("OD-003", "Revisión dental", "35", 30),
            ("OD-004", "Obturación", "95", 45),
            ("OD-005", "Endodoncia", "260", 90),
            ("OD-006", "Extracción dental", "120", 60),
            ("OD-007", "Implante dental", "850", 90),
            ("OD-008", "Corona dental", "420", 90),
            ("OD-009", "Puente dental", "900", 120),
        ):
            db.add(DentalTreatmentCatalog(
                clinic_id=clinic.id,
                code=code,
                name=name,
                specialty="Odontología General",
                price=Decimal(price),
                tax_pct=0,
                duration_minutes=duration,
            ))
    doctors = {}
    for code, (professional_name, specialty, _, _) in profile_examples:
        suffix = f".{code}" if len(profile_examples) > 1 else ""
        doctor = User(
            email=f"profesional.demo.{clinic.id}{suffix}@demo.invalid",
            full_name=professional_name,
            role="specialist",
            is_medical_professional=True,
            specialty=specialty,
            clinic_id=clinic.id,
            is_active=True,
            is_first_login=False,
            hashed_password=get_password_hash(secrets.token_urlsafe(24)),
            commission_pct=Decimal("60"),
        )
        db.add(doctor)
        db.flush()
        doctors[code] = doctor
    start = (datetime.utcnow() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    appointment_index = 0
    for code, (_, _, _, appointments) in profile_examples:
        for index, (name, reason) in enumerate(appointments):
            suffix = f".{code}" if len(profile_examples) > 1 else ""
            patient = Patient(
                full_name=name,
                email=f"paciente{appointment_index}.{clinic.id}{suffix}@example.com",
                phone=f"60000000{appointment_index:02d}",
                clinic_id=clinic.id,
            )
            db.add(patient)
            db.flush()
            doctor = doctors[code]
            scheduled_at = start + timedelta(
                days=appointment_index // 8,
                hours=appointment_index % 8,
                minutes=30 * (appointment_index % 2),
            )
            profile_modules = set(CLINIC_PROFILES[code]["default_modules"])
            db.add(Consultation(
                patient_id=patient.id,
                doctor_id=doctor.id,
                clinic_id=clinic.id,
                consultation_type="in_person",
                specialty=doctor.specialty,
                reason_for_visit=reason,
                scheduled_at=scheduled_at,
                duration_minutes=30,
                status=ConsultationStatus.CONFIRMED.value,
                price=Decimal("40"),
                location_id=location.id if location else None,
                chair_id=(
                    chairs[appointment_index % len(chairs)].id
                    if chairs and "agenda_by_chair" in profile_modules
                    else None
                ),
            ))
            if code == "nutrition" and {
                "nutrition_followup", "tanita_measurements"
            }.issubset(modules):
                db.add(PatientConsent(
                    patient_id=patient.id,
                    clinic_id=clinic.id,
                    consent_type="data_processing",
                    version="1.0",
                    is_active=True,
                    consented_at=datetime.utcnow(),
                    notes="Consentimiento de demostración para paciente ficticio",
                ))
                previous_measurement = TanitaMeasurement(
                    clinic_id=clinic.id,
                    patient_id=patient.id,
                    measured_at=scheduled_at - timedelta(days=90),
                    source="manual",
                    metrics={
                        "weight": round(82.0 + index * 1.2, 1),
                        "body_fat_pct": round(27.5 + index * 0.6, 1),
                        "muscle_mass": round(31.0 + index * 0.2, 1),
                        "bmi": round(28.0 + index * 0.4, 1),
                    },
                    segmental_metrics={},
                    created_by_id=doctor.id,
                )
                db.add(previous_measurement)
                db.flush()
                current_measurement = TanitaMeasurement(
                    clinic_id=clinic.id,
                    patient_id=patient.id,
                    measured_at=scheduled_at - timedelta(days=14),
                    source="manual",
                    metrics={
                        "weight": round(80.5 + index * 1.1, 1),
                        "body_fat_pct": round(26.4 + index * 0.5, 1),
                        "muscle_mass": round(31.2 + index * 0.2, 1),
                        "bmi": round(27.5 + index * 0.4, 1),
                    },
                    segmental_metrics={},
                    created_by_id=doctor.id,
                )
                db.add(current_measurement)
                db.flush()
                for assessment_type, measurement, days_ago in (
                    ("initial", previous_measurement, 90),
                    ("follow_up", current_measurement, 14),
                ):
                    db.add(NutritionAssessment(
                        clinic_id=clinic.id,
                        patient_id=patient.id,
                        tanita_measurement_id=measurement.id,
                        assessment_type=assessment_type,
                        recorded_at=scheduled_at - timedelta(days=days_ago),
                        dietary_pattern="Ejemplo ficticio de patrón y horarios de alimentación.",
                        goals=["Registrar hábitos entre consultas", "Revisar evolución en el seguimiento"],
                        professional_notes="Dato de demostración; requiere valoración profesional.",
                        created_by_id=doctor.id,
                    ))
            if code in {"speech_therapy", "occupational_therapy", "chiropractic"} and "therapy_management" in modules:
                seed_therapy_example(
                    db,
                    clinic.id,
                    patient,
                    doctor,
                    code,
                    scheduled_at - timedelta(days=60),
                    scheduled_at - timedelta(days=14),
                    reason,
                )
            if code == "audiology" and "audiology_assessments" in modules:
                for days_ago, offset in ((90, 2.0), (14, 0.0)):
                    seed_audiology_example(
                        db,
                        clinic.id,
                        patient,
                        doctor,
                        scheduled_at - timedelta(days=days_ago),
                        offset_db=offset,
                    )
            if code == "ambulatory_diagnostics" and "diagnostic_workflow" in modules:
                seed_diagnostic_example(
                    db,
                    clinic.id,
                    patient,
                    doctor,
                    scheduled_at - timedelta(days=30),
                    scheduled_at - timedelta(days=14),
                    index=appointment_index,
                )
            appointment_index += 1


@router.post("/signup", status_code=201)
def signup(body: SignupIn, request: Request, db: Session = Depends(get_db)):
    """Self-service sign-up: creates a clinic on a 14-day trial with the Professional plan.
    
    No card is required at signup. When the trial expires, run_billing() will:
    - Activate the clinic if a card is on file
    - Suspend after TRIAL_GRACE_DAYS (7) if no card is added
    """
    if os.getenv("SELF_SIGNUP", "1") != "1":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if body.website:  # bot
        return {"detail": "ok"}
    ip = request.client.host if request.client else "unknown"
    _rate_limit(ip)
    _verify_turnstile(body.turnstile_token)
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Ya existe una cuenta con ese email. Inicia sesión.")
    # Find the Professional plan for the trial (not Free)
    professional = db.query(Plan).filter(Plan.name.ilike("professional"), Plan.is_active.is_(True)).first()
    if not professional:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Registro no disponible ahora mismo")
    legacy_type = body.clinic_type or ClinicType.GENERAL_MEDICINE
    specialties = body.clinic_specialties
    if specialties is None:
        specialties = [] if legacy_type == ClinicType.POLYCLINIC else [legacy_type.value]
    clinic_type = clinic_type_for_specialties(specialties, legacy_type)
    modules = resolve_modules(specialties, {}, clinic_type)
    clinic = Clinic(
        name=body.clinic_name,
        slug=_slug(db, body.clinic_name),
        clinic_type=clinic_type,
        clinic_specialties=specialties,
        module_overrides={"enabled": [], "disabled": []},
        enabled_modules=modules,
        plan_id=professional.id,
        billable_workstations=max(1, professional.included_workstations or 1),
        status="trial",
        trial_ends_at=datetime.utcnow() + timedelta(days=TRIAL_DAYS),
    )
    db.add(clinic)
    db.flush()
    owner = User(email=body.email, full_name=body.owner_name, role="owner", clinic_id=clinic.id, is_active=True,
                 is_first_login=False, preferred_language=body.preferred_language,
                 hashed_password=get_password_hash(body.password))
    db.add(owner)
    db.flush()
    membership = db.query(ClinicMembership).filter(
        ClinicMembership.user_id == owner.id,
        ClinicMembership.clinic_id == clinic.id,
        ClinicMembership.status == "active",
    ).first()
    if body.demo_data:
        seed_demo(db, clinic)
    from app.core.user_context import AuthenticatedUser

    context_user = AuthenticatedUser(owner, membership, clinic)
    workstation_session = reserve_workstation_session(db, context_user, request.headers.get("x-workstation-id"))
    db.commit()
    log_change(db, clinic.id, owner, "clinic_created", f"Alta autoservicio · trial {TRIAL_DAYS} días · plan {professional.name}")
    try:  # the clinic is already created: a mail failure must not fail the signup
        from app.services.email import get_email_service

        get_email_service().send_welcome_email(
            owner.email, owner.full_name, clinic.name, language=owner.preferred_language
        )
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).warning("Welcome email failed for clinic %s", clinic.id, exc_info=True)
    token_data = {"sub": str(owner.id)}
    if membership:
        token_data.update({"membership_id": membership.id, "clinic_id": clinic.id})
    if workstation_session:
        token_data["workstation_session"] = workstation_session.session_key
    return {
        "access_token": create_access_token(token_data),
        "refresh_token": create_refresh_token(token_data),
        "token_type": "bearer", "dashboard_url": "/admin",
    }


@router.get("/c/{slug}")
def public_clinic_page(slug: str, db: Session = Depends(get_db)):
    """Public landing of a clinic: brand, services & prices, team, contact. Booking button only with the add-on."""
    from app.core.permissions import clinic_has_addon

    c = db.query(Clinic).filter(Clinic.slug == slug, Clinic.is_active.is_(True), Clinic.status != "suspended").first()
    if not c:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    services = db.query(ClinicService).filter(ClinicService.clinic_id == c.id, ClinicService.is_active.is_(True)).order_by(ClinicService.name).all()
    team = (
        db.query(User)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(
            ClinicMembership.clinic_id == c.id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
        )
        .order_by(User.full_name)
        .all()
    )
    return {
        "name": c.name, "legal_name": c.legal_name, "logo_url": c.logo_url, "address": c.address, "phone": c.phone, "email": c.email,
        "hours": f"{c.agenda_start_hour or 8}:00 – {c.agenda_end_hour or 21}:00",
        "services": [{"name": s.name, "price": float(s.price), "duration": s.duration_minutes,
                      "first_visit_discount_pct": float(s.first_visit_discount_pct or 0)} for s in services],
        "team": [{"name": u.full_name, "specialty": u.specialty} for u in team],
        "booking": clinic_has_addon(db, c.id, "online_booking"), "portal": clinic_has_addon(db, c.id, "patient_portal"), "slug": c.slug,
    }
