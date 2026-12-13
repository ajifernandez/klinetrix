"""Self-service sign-up on the FREE plan: a prospect creates a clinic + owner and lands inside with demo data."""
import logging
import os
import re
import secrets
import time
from datetime import datetime, timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.clinic_config import ClinicType, default_modules_for
from app.core.security import create_access_token, create_refresh_token, get_password_hash
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.clinic_ops import ClinicService
from app.models.dental import ClinicLocation, DentalChair, DentalTreatmentCatalog
from app.models.consultation import Consultation, ConsultationStatus
from app.models.plan import Plan
from app.models.membership import ClinicMembership
from app.features.identity.memberships import clinical_membership_filter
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
    clinic_type: ClinicType = ClinicType.GENERAL_MEDICINE
    demo_data: bool = True
    website: str | None = None  # honeypot: real users never fill it
    turnstile_token: str | None = None  # Cloudflare Turnstile token (optional)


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
        "polyclinic": (
            "Alex Demo", "Medicina general",
            (("Primera consulta", "60", 45), ("Consulta de revisión", "40", 30)),
            (("Ana Martín (ejemplo)", "Consulta de medicina general"), ("Luis Gómez (ejemplo)", "Revisión odontológica"),
             ("Marta Ruiz (ejemplo)", "Sesión de fisioterapia"), ("Pablo Serra (ejemplo)", "Primera visita")),
        ),
    }
    professional_name, specialty, services, appointments = examples[clinic.clinic_type or "general_medicine"]
    for name, price, mins in services:
        db.add(ClinicService(clinic_id=clinic.id, name=name, price=Decimal(price), tax_pct=0, duration_minutes=mins))
    location = None
    chairs = []
    modules = clinic.enabled_modules or []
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
    if clinic.clinic_type == "dental":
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
    doctor = User(email=f"profesional.demo.{clinic.id}@demo.invalid", full_name=professional_name, role="specialist", is_medical_professional=True,
                  specialty=specialty, clinic_id=clinic.id, is_active=True, is_first_login=False,
                  hashed_password=get_password_hash(secrets.token_urlsafe(24)), commission_pct=Decimal("60"))
    db.add(doctor)
    db.flush()
    start = (datetime.utcnow() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    for i, (n, reason) in enumerate(appointments):
        p = Patient(full_name=n, email=f"paciente{i}.{clinic.id}@example.com", phone=f"60000000{i}", clinic_id=clinic.id)
        db.add(p)
        db.flush()
        db.add(Consultation(patient_id=p.id, doctor_id=doctor.id, clinic_id=clinic.id, consultation_type="in_person",
                            specialty=doctor.specialty, reason_for_visit=reason, scheduled_at=start + timedelta(hours=i, minutes=30 * (i % 2)),
                            duration_minutes=30, status=ConsultationStatus.CONFIRMED.value, price=Decimal("40"),
                            location_id=location.id if location else None,
                            chair_id=chairs[i % len(chairs)].id if chairs else None))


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
    clinic = Clinic(
        name=body.clinic_name,
        slug=_slug(db, body.clinic_name),
        clinic_type=body.clinic_type.value,
        enabled_modules=default_modules_for(body.clinic_type),
        plan_id=professional.id,
        billable_workstations=max(1, professional.included_workstations or 1),
        status="trial",
        trial_ends_at=datetime.utcnow() + timedelta(days=TRIAL_DAYS),
    )
    db.add(clinic)
    db.flush()
    owner = User(email=body.email, full_name=body.owner_name, role="owner", clinic_id=clinic.id, is_active=True,
                 is_first_login=False, hashed_password=get_password_hash(body.password))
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

        get_email_service().send_welcome_email(owner.email, owner.full_name, clinic.name)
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
