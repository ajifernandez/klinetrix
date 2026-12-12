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
from app.core.security import create_access_token, create_refresh_token, get_password_hash
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.clinic_ops import ClinicService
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

    for name, price, mins in (("Primera consulta", "60", 45), ("Consulta de revisión", "40", 30)):
        db.add(ClinicService(clinic_id=clinic.id, name=name, price=Decimal(price), tax_pct=0, duration_minutes=mins))
    doctor = User(email=f"dra.demo.{clinic.id}@demo.invalid", full_name="Dra. Laura Demo", role="specialist", is_medical_professional=True,
                  specialty="Medicina de familia", clinic_id=clinic.id, is_active=True, is_first_login=False,
                  hashed_password=get_password_hash(secrets.token_urlsafe(24)), commission_pct=Decimal("60"))
    db.add(doctor)
    db.flush()
    start = (datetime.utcnow() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    for i, (n, reason) in enumerate((("Ana Martín (ejemplo)", "Revisión anual"), ("Luis Gómez (ejemplo)", "Dolor lumbar"),
                                      ("Marta Ruiz (ejemplo)", "Control de tensión"), ("Pablo Serra (ejemplo)", "Primera visita"))):
        p = Patient(full_name=n, email=f"paciente{i}.{clinic.id}@example.com", phone=f"60000000{i}", clinic_id=clinic.id)
        db.add(p)
        db.flush()
        db.add(Consultation(patient_id=p.id, doctor_id=doctor.id, clinic_id=clinic.id, consultation_type="in_person",
                            specialty=doctor.specialty, reason_for_visit=reason, scheduled_at=start + timedelta(hours=i, minutes=30 * (i % 2)),
                            duration_minutes=30, status=ConsultationStatus.CONFIRMED.value, price=Decimal("40")))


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
