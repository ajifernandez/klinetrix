"""Platform (superadmin) API: add-on catalog, per-clinic add-ons, clinic onboarding and
revenue overview (what each clinic owes US for plan + seats + add-ons)."""
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.auth import generate_temporary_password
from app.api.billing import _require_superadmin
from app.core.clinic_config import (
    ALL_MODULES,
    ClinicType,
    clinic_type_for_specialties,
    module_overrides_for_modules,
    normalize_module_overrides,
    resolve_modules,
    validate_available_specialties,
)
from app.core.security import get_password_hash
from app.core.addon_catalog import BLOCKED_ADDON_CODES
from app.db.session import get_db
from app.models.addon import Addon, ClinicAddon, PlanChangeLog
from app.services.plan_history import log_change
from app.models.clinic import Clinic, ClinicWorkstationSession
from app.models.membership import ClinicInvitation, ClinicMembership
from app.models.plan import Invoice, Plan
from app.models.saas import ClinicBilling, ClinicDiscount, ClinicPlanOverride, InvoicePaymentAttempt
from app.schemas.plan import ClinicFiscalDataIn
from app.models.support import SupportTicket
from app.models.user import Patient, User
from app.services.billing import calculate_monthly_bill, clinic_seats
from app.services.audit import log_access

router = APIRouter()


# ─── Add-on catalog ────────────────────────────────────────────────────────

class AddonIn(BaseModel):
    code: str = Field(pattern=r"^[a-z0-9_]{2,60}$")
    name: str
    description: str | None = None
    monthly_price: float = Field(0, ge=0)
    pricing_model: str = Field("flat", pattern="^(flat|per_user|per_unit|metered)$")
    is_active: bool = True
    released: bool = True
    included_units: int = Field(0, ge=0)
    unit_price: float = Field(0, ge=0)
    unit_label: str | None = None


class AddonUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    monthly_price: float | None = Field(None, ge=0)
    pricing_model: str | None = Field(None, pattern="^(flat|per_user|per_unit|metered)$")
    is_active: bool | None = None
    released: bool | None = None
    included_units: int | None = Field(None, ge=0)
    unit_price: float | None = Field(None, ge=0)
    unit_label: str | None = None


def _addon_out(a: Addon, clinics_enabled: int | None = None) -> dict:
    return {
        "id": a.id, "code": a.code, "name": a.name, "description": a.description,
        "monthly_price": float(a.monthly_price), "pricing_model": a.pricing_model,
        "is_active": a.is_active, "released": a.released is not False, "clinics_enabled": clinics_enabled,
        "included_units": a.included_units or 0, "unit_price": float(a.unit_price or 0), "unit_label": a.unit_label,
    }


@router.get("/addons")
def list_addons(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    counts = dict(
        db.query(ClinicAddon.addon_code, func.count(ClinicAddon.id))
        .filter(
            ClinicAddon.enabled.is_(True),
            ClinicAddon.addon_code.notin_(BLOCKED_ADDON_CODES),
        ).group_by(ClinicAddon.addon_code).all()
    )
    return [
        _addon_out(a, counts.get(a.code, 0))
        for a in db.query(Addon).filter(Addon.code.notin_(BLOCKED_ADDON_CODES)).order_by(Addon.name).all()
    ]


@router.post("/addons", status_code=201)
def create_addon(payload: AddonIn, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    if payload.code in BLOCKED_ADDON_CODES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="This add-on is no longer offered")
    if db.query(Addon).filter(Addon.code == payload.code).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Addon code already exists")
    a = Addon(**payload.model_dump())
    db.add(a)
    db.commit()
    db.refresh(a)
    return _addon_out(a, 0)


@router.patch("/addons/{code}")
def update_addon(code: str, payload: AddonUpdate, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    if code in BLOCKED_ADDON_CODES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Addon not found")
    a = db.query(Addon).filter(Addon.code == code).first()
    if not a:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Addon not found")
    changes = payload.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(a, k, v)
    db.commit()
    db.refresh(a)
    return _addon_out(a)


# ─── Per-clinic add-ons ────────────────────────────────────────────────────

class ClinicAddonIn(BaseModel):
    enabled: bool = True
    custom_price: float | None = Field(None, ge=0)
    expires_at: datetime | None = None
    notes: str | None = None
    config: dict | None = None
    quantity: int = Field(1, ge=1, le=1000)


def _clinic_or_404(db: Session, clinic_id: int) -> Clinic:
    c = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not c:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Clinic not found")
    return c


# ─── Global user directory and clinic staff support ─────────────────────────

PLATFORM_MANAGED_ROLES = {"specialist", "medical_admin", "admin", "administration", "reception"}


class PlatformMembershipUpdate(BaseModel):
    role: str | None = None
    status: str | None = None


class PlatformPasswordResetRequest(BaseModel):
    support_ticket_id: int = Field(gt=0)


def _platform_user_out(user: User, memberships: list[ClinicMembership]) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "is_active": bool(user.is_active),
        "is_superuser": bool(user.is_superuser),
        "is_first_login": bool(user.is_first_login),
        "created_at": user.created_at,
        "last_login": user.last_login,
        "memberships": [
            {
                "membership_id": membership.id,
                "clinic_id": membership.clinic_id,
                "clinic_name": membership.clinic.name,
                "clinic_status": membership.clinic.status,
                "role": membership.role,
                "status": membership.status,
                "is_medical_professional": bool(membership.is_medical_professional),
            }
            for membership in memberships
        ],
    }


@router.get("/users")
def list_platform_users(
    q: str | None = None,
    clinic_id: int | None = None,
    role: str | None = None,
    account_status: str = "all",
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    _: User = Depends(_require_superadmin),
):
    """Search global accounts and return their clinic memberships, without credential fields."""
    if limit < 1 or limit > 200 or offset < 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid pagination parameters")
    if q and len(q) > 100:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Search query is too long")
    if account_status not in {"all", "active", "disabled"}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid account status")
    if role and role != "all" and role not in PLATFORM_MANAGED_ROLES | {"owner", "superuser"}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid role")

    query = (
        db.query(User)
        .outerjoin(ClinicMembership, ClinicMembership.user_id == User.id)
        .outerjoin(Clinic, Clinic.id == ClinicMembership.clinic_id)
    )
    if q and q.strip():
        term = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(User.email).like(term),
                func.lower(func.coalesce(User.full_name, "")).like(term),
                func.lower(func.coalesce(Clinic.name, "")).like(term),
            )
        )
    if clinic_id is not None:
        query = query.filter(ClinicMembership.clinic_id == clinic_id)
    if role and role != "all":
        query = query.filter(ClinicMembership.role == role) if role != "superuser" else query.filter(User.is_superuser.is_(True))
    if account_status == "active":
        query = query.filter(User.is_active.is_(True))
    elif account_status == "disabled":
        query = query.filter(User.is_active.is_(False))

    total = query.with_entities(User.id).distinct().count()
    user_ids = [
        row[0]
        for row in query.with_entities(User.id, User.created_at)
        .distinct()
        .order_by(User.created_at.desc(), User.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    ]
    users = db.query(User).filter(User.id.in_(user_ids)).all() if user_ids else []
    users_by_id = {user.id: user for user in users}
    memberships = (
        db.query(ClinicMembership)
        .options(joinedload(ClinicMembership.clinic))
        .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
        .filter(ClinicMembership.user_id.in_(user_ids))
        .order_by(Clinic.name, ClinicMembership.id)
        .all()
        if user_ids else []
    )
    memberships_by_user: dict[int, list[ClinicMembership]] = {}
    for membership in memberships:
        memberships_by_user.setdefault(membership.user_id, []).append(membership)

    return {
        "items": [
            _platform_user_out(users_by_id[user_id], memberships_by_user.get(user_id, []))
            for user_id in user_ids
            if user_id in users_by_id
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/users/{user_id}")
def get_platform_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(_require_superadmin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    memberships = (
        db.query(ClinicMembership)
        .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
        .filter(ClinicMembership.user_id == user_id)
        .order_by(Clinic.name, ClinicMembership.id)
        .all()
    )
    return _platform_user_out(user, memberships)


@router.get("/clinics/{clinic_id}/members")
def list_platform_clinic_members(
    clinic_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(_require_superadmin),
):
    _clinic_or_404(db, clinic_id)
    memberships = (
        db.query(ClinicMembership)
        .options(joinedload(ClinicMembership.clinic), joinedload(ClinicMembership.user))
        .join(User, User.id == ClinicMembership.user_id)
        .filter(ClinicMembership.clinic_id == clinic_id)
        .order_by(ClinicMembership.role, User.full_name, User.email)
        .all()
    )
    now = datetime.utcnow()
    invitations = db.query(ClinicInvitation).filter(ClinicInvitation.clinic_id == clinic_id).order_by(
        ClinicInvitation.created_at.desc()
    ).all()
    return {
        "members": [
            {
                **_platform_user_out(membership.user, [membership]),
                "membership_id": membership.id,
                "membership_role": membership.role,
                "membership_status": membership.status,
                "is_medical_professional": bool(membership.is_medical_professional),
            }
            for membership in memberships
        ],
        "invitations": [
            {
                "id": invitation.id,
                "email": invitation.email,
                "role": invitation.role,
                "status": "expired" if invitation.status == "pending" and invitation.expires_at <= now else invitation.status,
                "created_at": invitation.created_at,
                "expires_at": invitation.expires_at,
            }
            for invitation in invitations
        ],
    }


@router.patch("/clinics/{clinic_id}/members/{membership_id}")
def update_platform_clinic_member(
    clinic_id: int,
    membership_id: int,
    payload: PlatformMembershipUpdate,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(_require_superadmin),
):
    _clinic_or_404(db, clinic_id)
    membership = db.query(ClinicMembership).filter(
        ClinicMembership.id == membership_id,
        ClinicMembership.clinic_id == clinic_id,
    ).first()
    if not membership:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Membership not found")
    if membership.role == "owner" or membership.user.is_superuser:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Owner and platform accounts cannot be changed here")

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="At least one change is required")
    if "role" in changes:
        if changes["role"] not in PLATFORM_MANAGED_ROLES:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Role is not allowed")
        membership.role = changes["role"]
        membership.is_medical_professional = changes["role"] in {"specialist", "medical_admin", "admin"}
    if "status" in changes:
        if changes["status"] not in {"active", "inactive"}:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Status is not allowed")
        membership.status = changes["status"]
    if "role" in changes or ("status" in changes and membership.status != "active"):
        db.query(ClinicWorkstationSession).filter(
            ClinicWorkstationSession.clinic_id == clinic_id,
            ClinicWorkstationSession.user_id == membership.user_id,
        ).delete(synchronize_session=False)
    membership.updated_at = datetime.utcnow()
    db.commit()
    log_access(
        db,
        "SUPERADMIN_CLINIC_MEMBERSHIP_UPDATED",
        "ClinicMembership",
        membership.id,
        user_id=admin.id,
        user_email=admin.email,
        clinic_id=clinic_id,
        request=request,
        details=f"Cambios de acceso/rol: {changes}",
    )
    db.refresh(membership)
    return {
        "membership_id": membership.id,
        "user_id": membership.user_id,
        "clinic_id": membership.clinic_id,
        "role": membership.role,
        "status": membership.status,
        "is_medical_professional": bool(membership.is_medical_professional),
    }


@router.post("/users/{user_id}/password-reset", status_code=status.HTTP_202_ACCEPTED)
def request_platform_user_password_reset(
    user_id: int,
    payload: PlatformPasswordResetRequest,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    admin: User = Depends(_require_superadmin),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.is_superuser:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Platform accounts use the standard password recovery flow")
    if not user.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Cannot send a reset link to a disabled account")
    ticket = db.query(SupportTicket).filter(
        SupportTicket.id == payload.support_ticket_id,
        SupportTicket.status.in_(["open", "in_progress", "waiting_customer"]),
    ).first()
    if not ticket:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Open support ticket not found")
    if not db.query(ClinicMembership.id).filter(
        ClinicMembership.user_id == user.id,
        ClinicMembership.clinic_id == ticket.clinic_id,
        ClinicMembership.status == "active",
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="The ticket is not associated with a clinic membership of this user")

    from app.api.auth import RESET_TOKEN_EXPIRE_HOURS, _send_reset_email, generate_reset_token, hash_reset_token

    raw_token = generate_reset_token()
    user.password_reset_token = hash_reset_token(raw_token)
    user.password_reset_expires = datetime.utcnow() + timedelta(hours=RESET_TOKEN_EXPIRE_HOURS)
    user.updated_at = datetime.utcnow()
    db.query(ClinicWorkstationSession).filter(ClinicWorkstationSession.user_id == user.id).delete(
        synchronize_session=False
    )
    db.commit()
    log_access(
        db,
        "SUPERADMIN_PASSWORD_RESET_REQUESTED",
        "User",
        user.id,
        user_id=admin.id,
        user_email=admin.email,
        request=request,
        clinic_id=ticket.clinic_id,
        details=f"Restablecimiento solicitado desde ticket de soporte #{ticket.id}",
    )
    background.add_task(_send_reset_email, user.id, user.email, user.full_name, raw_token)
    return {"message": "Se ha solicitado el envío de un enlace de restablecimiento al usuario."}


@router.get("/clinics/{clinic_id}/addons")
def clinic_addons(clinic_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    _clinic_or_404(db, clinic_id)
    mine = {r.addon_code: r for r in db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic_id).all()}
    out = []
    for a in db.query(Addon).filter(Addon.code.notin_(BLOCKED_ADDON_CODES)).order_by(Addon.name).all():
        r = mine.get(a.code)
        out.append({
            **_addon_out(a),
            "enabled": bool(r and r.enabled),
            "custom_price": float(r.custom_price) if r and r.custom_price is not None else None,
            "quantity": (r.quantity or 1) if r else 1,
            "expires_at": r.expires_at.isoformat() if r and r.expires_at else None,
            "notes": r.notes if r else None,
            "config": json.loads(r.config) if r and r.config else {},
            "activated_at": r.activated_at.isoformat() if r and r.activated_at else None,
        })
    return out


@router.put("/clinics/{clinic_id}/addons/{code}")
def set_clinic_addon(
    clinic_id: int, code: str, payload: ClinicAddonIn,
    db: Session = Depends(get_db), _: User = Depends(_require_superadmin),
):
    admin = _
    _clinic_or_404(db, clinic_id)
    addon = db.query(Addon).filter(Addon.code == code).first()
    if code in BLOCKED_ADDON_CODES or not addon:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Addon not found")
    if payload.enabled and (not addon.is_active or addon.released is False):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Este add-on no está disponible para activación")
    r = db.query(ClinicAddon).filter(ClinicAddon.clinic_id == clinic_id, ClinicAddon.addon_code == code).first()
    if not r:
        r = ClinicAddon(clinic_id=clinic_id, addon_code=code)
        db.add(r)
    r.enabled = payload.enabled
    r.custom_price = payload.custom_price
    r.quantity = payload.quantity
    r.expires_at = payload.expires_at
    r.notes = payload.notes
    if payload.config is not None:
        r.config = json.dumps(payload.config)
    if payload.enabled and not r.activated_at:
        r.activated_at = datetime.utcnow()
    db.commit()
    log_change(db, clinic_id, admin, "addon_enabled" if payload.enabled else "addon_disabled",
               f"{code} · precio pactado: {payload.custom_price if payload.custom_price is not None else 'catálogo'} · unidades: {payload.quantity}")
    return {"detail": f"Add-on '{code}' {'enabled' if payload.enabled else 'disabled'} for clinic {clinic_id}"}


# ─── Clinic onboarding ─────────────────────────────────────────────────────

class ClinicCreate(BaseModel):
    name: str = Field(min_length=2)
    slug: str | None = Field(None, pattern=r"^[a-z0-9-]{2,40}$")
    plan_id: int | None = None
    trial_days: int = Field(0, ge=0, le=90)
    owner_email: EmailStr
    owner_name: str
    clinic_type: ClinicType = ClinicType.GENERAL_MEDICINE
    clinic_specialties: list[str] | None = Field(default=None, min_length=1)
    enabled_modules: list[str] | None = None
    module_overrides: dict[str, list[str]] | None = None

    @field_validator("clinic_type")
    @classmethod
    def validate_clinic_type(cls, clinic_type: ClinicType) -> ClinicType:
        validate_available_specialties([clinic_type.value])
        return clinic_type

    @field_validator("clinic_specialties")
    @classmethod
    def validate_specialties(cls, specialties: list[str] | None) -> list[str] | None:
        if specialties is not None:
            return validate_available_specialties(specialties)
        return None

    @field_validator("enabled_modules")
    @classmethod
    def validate_enabled_modules(cls, modules: list[str] | None) -> list[str] | None:
        if modules is not None and (
            len(modules) != len(set(modules)) or not set(modules).issubset(ALL_MODULES)
        ):
            raise ValueError("La lista contiene módulos duplicados o desconocidos.")
        return modules

    @field_validator("module_overrides")
    @classmethod
    def validate_module_overrides(cls, overrides: dict | None) -> dict | None:
        return normalize_module_overrides(overrides) if overrides is not None else None


class ClinicPatch(BaseModel):
    name: str | None = None
    slug: str | None = Field(None, pattern=r"^[a-z0-9-]{2,40}$")
    plan_id: int | None = None
    billable_workstations: int | None = Field(None, ge=1, le=500)
    clinic_type: ClinicType | None = None
    clinic_specialties: list[str] | None = None
    enabled_modules: list[str] | None = None
    module_overrides: dict[str, list[str]] | None = None

    @field_validator("clinic_type")
    @classmethod
    def validate_clinic_type(cls, clinic_type: ClinicType | None) -> ClinicType | None:
        if clinic_type is not None:
            validate_available_specialties([clinic_type.value])
        return clinic_type

    @field_validator("clinic_specialties")
    @classmethod
    def validate_specialties(cls, specialties: list[str] | None) -> list[str] | None:
        if specialties is not None:
            return validate_available_specialties(specialties)
        return None

    @field_validator("enabled_modules")
    @classmethod
    def validate_enabled_modules(cls, modules: list[str] | None) -> list[str] | None:
        if modules is not None and (
            len(modules) != len(set(modules)) or not set(modules).issubset(ALL_MODULES)
        ):
            raise ValueError("La lista contiene módulos duplicados o desconocidos.")
        return modules

    @field_validator("module_overrides")
    @classmethod
    def validate_module_overrides(cls, overrides: dict | None) -> dict | None:
        return normalize_module_overrides(overrides) if overrides is not None else None


@router.post("/clinics", status_code=201)
def create_clinic(payload: ClinicCreate, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    admin = _
    """Create clinic + its owner account (temporary password returned once)."""
    if db.query(User).filter(User.email == payload.owner_email).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Owner email already registered")
    slug = payload.slug or re.sub(r"[^a-z0-9]+", "-", payload.name.lower()).strip("-")[:40]
    if db.query(Clinic).filter(Clinic.slug == slug).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Slug already in use")
    if payload.plan_id and not db.query(Plan).filter(Plan.id == payload.plan_id).first():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Plan not found")
    plan = db.query(Plan).filter(Plan.id == payload.plan_id).first() if payload.plan_id else None

    legacy_type = payload.clinic_type
    specialties = payload.clinic_specialties
    if specialties is None:
        specialties = [] if legacy_type == ClinicType.POLYCLINIC else [legacy_type.value]
    clinic_type = clinic_type_for_specialties(specialties, legacy_type)
    overrides = normalize_module_overrides(payload.module_overrides or {})
    modules = payload.enabled_modules
    if modules is None:
        modules = resolve_modules(specialties, overrides, clinic_type)
    else:
        overrides = module_overrides_for_modules(specialties, modules, clinic_type)

    clinic = Clinic(
        name=payload.name, slug=slug, plan_id=payload.plan_id,
        clinic_type=clinic_type,
        clinic_specialties=specialties,
        module_overrides=overrides,
        enabled_modules=modules,
        billable_workstations=max(1, plan.included_workstations or 1) if plan else 1,
        status="trial" if payload.trial_days else "active",
        trial_ends_at=datetime.utcnow() + timedelta(days=payload.trial_days) if payload.trial_days else None,
    )
    db.add(clinic)
    db.flush()
    temp = generate_temporary_password()
    hashed = get_password_hash(temp)
    owner = User(
        email=payload.owner_email, full_name=payload.owner_name, role="owner", clinic_id=clinic.id,
        hashed_password=hashed, temporary_password=hashed,
        temporary_password_expires=datetime.utcnow() + timedelta(days=7), is_first_login=True,
    )
    db.add(owner)
    db.commit()
    log_change(db, clinic.id, admin, "clinic_created", f"plan_id={payload.plan_id} · prueba {payload.trial_days} días")
    return {"clinic_id": clinic.id, "slug": slug, "owner_id": owner.id, "owner_email": owner.email,
            "temporary_password": temp}


@router.patch("/clinics/{clinic_id}")
def patch_clinic(clinic_id: int, payload: ClinicPatch, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    c = _clinic_or_404(db, clinic_id)
    data = payload.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"] and db.query(Clinic).filter(
        Clinic.slug == data["slug"], Clinic.id != clinic_id
    ).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Slug already in use")
    if "billable_workstations" in data and data["billable_workstations"] is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="billable_workstations must be between 1 and 500")
    old_workstations = c.billable_workstations
    old_clinic_type = c.clinic_type
    old_specialties = list(c.clinic_specialties or [])
    old_modules = list(c.enabled_modules or [])
    if "clinic_type" in data and data["clinic_type"] is None:
        data.pop("clinic_type", None)
    if data.get("clinic_specialties") is None:
        data.pop("clinic_specialties", None)
    if data.get("module_overrides") is None:
        data.pop("module_overrides", None)
    requested_type = data.get("clinic_type", old_clinic_type)
    if isinstance(requested_type, ClinicType):
        requested_type = requested_type.value
    if "clinic_specialties" in data:
        specialties = data["clinic_specialties"]
    elif "clinic_type" in data and requested_type != old_clinic_type:
        specialties = [] if requested_type == ClinicType.POLYCLINIC.value else [requested_type]
    else:
        specialties = old_specialties
    clinic_type = clinic_type_for_specialties(specialties, requested_type)
    profile_changed = (
        clinic_type != old_clinic_type or specialties != old_specialties
    )
    data.pop("clinic_type", None)
    if profile_changed or any(
        key in data for key in ("clinic_specialties", "module_overrides", "enabled_modules")
    ):
        overrides = normalize_module_overrides(
            data.pop("module_overrides", c.module_overrides or {})
        )
        modules = data.pop("enabled_modules", None)
        if modules is None:
            modules = resolve_modules(specialties, overrides, clinic_type)
        else:
            overrides = module_overrides_for_modules(specialties, modules, clinic_type)
        data.update(
            clinic_type=clinic_type,
            clinic_specialties=specialties,
            module_overrides=overrides,
            enabled_modules=modules,
        )
    for k, v in data.items():
        setattr(c, k, v)
    db.commit()
    if "billable_workstations" in data and data["billable_workstations"] != old_workstations:
        log_change(db, clinic_id, _, "workstations_changed",
                   f"Puestos simultáneos contratados: {old_workstations} → {data['billable_workstations']}")
    if (
        c.clinic_type != old_clinic_type
        or list(c.clinic_specialties or []) != old_specialties
        or list(c.enabled_modules or []) != old_modules
    ):
        log_change(
            db, clinic_id, _, "clinic_config_changed",
            f"Tipo: {old_clinic_type} → {c.clinic_type}; "
            f"disciplinas: {old_specialties} → {c.clinic_specialties}; módulos actualizados",
        )
    return {"detail": "updated"}


# ─── Revenue overview ──────────────────────────────────────────────────────

@router.get("/overview")
def overview(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """What every clinic owes us this month (plan + seats + add-ons) and invoiced history."""
    from app.services.saas_billing import billing_access_mode

    month = datetime.utcnow().strftime("%Y-%m")
    rows, addon_rev = [], {}
    for c in db.query(Clinic).order_by(Clinic.name).all():
        bill = calculate_monthly_bill(c.id, month, db)
        billable = c.is_active and c.status != "suspended" and c.plan is not None
        rows.append({
            "clinic_id": c.id, "name": c.name, "status": c.status,
            "is_active": c.is_active,
            "access_mode": billing_access_mode(c), "read_only_until": c.read_only_until,
            "plan": c.plan.name if c.plan else None, "seats": bill["seats"], "doctors": bill["doctors"], "admins": bill["admins"],
            "workstations": bill["workstations"], "excess_workstations": bill["excess_workstations"],
            "plan_price": bill["plan_base_price"],
            "excess": bill["excess_charges"], "addons": bill["addons_charges"],
            "billable": billable,
            "invoice_lines": bill["lines"] if billable else [],
            "total": bill["total_amount"] if billable else 0.0,
            "addon_list": [l["concept"].removeprefix("Add-on: ") for l in bill["lines"] if l["concept"].startswith("Add-on:")],
        })
        if billable:
            for l in bill["lines"]:
                if l["concept"].startswith("Add-on:"):
                    k = l["concept"].removeprefix("Add-on: ")
                    addon_rev[k] = addon_rev.get(k, 0) + l["amount"]

    history = []
    for m, tot, paid in (
        db.query(
            Invoice.month, func.sum(Invoice.total_amount),
            func.sum(case((Invoice.status == "paid", Invoice.total_amount), else_=0)),
        ).group_by(Invoice.month).order_by(Invoice.month.desc()).limit(12).all()
    ):
        history.append({"month": m, "invoiced": float(tot or 0), "paid": float(paid or 0)})
    history.reverse()

    unpaid = (
        db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
        .filter(Invoice.status.in_(["sent", "overdue", "lost"])).scalar()
    )
    return {
        "month": month,
        "mrr": round(sum(r["total"] for r in rows), 2),
        "clinics": len(rows),
        "active_clinics": sum(1 for r in rows if r["is_active"] and r["status"] != "suspended"),
        "seats": sum(r["seats"] for r in rows if r["is_active"]),
        "addons_mrr": round(sum(r["addons"] for r in rows if r["total"]), 2),
        "unpaid": float(unpaid or 0),
        "rows": rows,
        "addon_revenue": [{"addon": k, "amount": round(v, 2)} for k, v in sorted(addon_rev.items())],
        "history": history,
    }


# ─── Our invoices to the clinics (Plytix-style) ────────────────────────────

class IssuerIn(BaseModel):
    company_name: str | None = None
    vat_name: str | None = None
    address: str | None = None
    city: str | None = None
    zip_code: str | None = None
    country: str | None = None
    email: str | None = None
    phone: str | None = None
    bank_details: str | None = None
    series_prefix: str | None = Field(None, pattern=r"^[A-Z0-9]{1,6}$")
    vat_rate: float | None = Field(None, ge=0, le=100)
    grace_days: int | None = Field(None, ge=0, le=90)


def _issuer_out(i) -> dict:
    return {k: (float(v) if k == "vat_rate" else v) for k, v in {
        "company_name": i.company_name, "vat_name": i.vat_name, "address": i.address, "city": i.city,
        "zip_code": i.zip_code, "country": i.country, "email": i.email, "phone": i.phone,
        "bank_details": i.bank_details, "series_prefix": i.series_prefix, "vat_rate": i.vat_rate, "grace_days": i.grace_days,
    }.items()}


@router.get("/issuer")
def get_issuer_ep(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import get_issuer

    return _issuer_out(get_issuer(db))


@router.put("/issuer")
def set_issuer(payload: IssuerIn, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import get_issuer

    i = get_issuer(db)
    for k, v in payload.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(i, k, v)
    db.commit()
    return _issuer_out(i)


@router.post("/billing/run")
def run_billing_ep(month: str, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """Generate + register + charge cards + flag overdue (same job the daily scheduler runs)."""
    from app.services.saas_billing import run_billing

    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="month must be YYYY-MM")
    return run_billing(db, month)


def _inv(db: Session, invoice_id: int) -> Invoice:
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    return inv


@router.post("/invoices/{invoice_id}/register")
def register_ep(invoice_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import register_invoice

    inv = register_invoice(db, _inv(db, invoice_id))
    return {"name": inv.name, "total": float(inv.total_amount), "status": inv.status}


@router.post("/invoices/{invoice_id}/charge")
def charge_ep(invoice_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import MAX_AUTO_ATTEMPTS, charge_invoice, mark_lost, reactivate_if_clear

    inv = _inv(db, invoice_id)
    if inv.status == "paid" or inv.kind == "credit_note":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Nothing to charge")
    att = charge_invoice(db, inv, manual=True)
    if att.success:
        reactivate_if_clear(db, inv.clinic_id)
    elif inv.payment_attempts >= MAX_AUTO_ATTEMPTS:
        mark_lost(db, inv)
    return {"success": att.success, "message": att.gateway_status, "status": inv.status}


class CreditIn(BaseModel):
    amount: float | None = Field(None, gt=0)
    reason: str = ""


@router.post("/invoices/{invoice_id}/credit-note")
def credit_ep(invoice_id: int, payload: CreditIn, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    from app.services.saas_billing import credit_note

    try:
        n = credit_note(db, _inv(db, invoice_id), payload.amount, payload.reason)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(e))
    return {"name": n.name, "total": float(n.total_amount)}


@router.get("/invoices/{invoice_id}/pdf")
def pdf_ep(invoice_id: int, db: Session = Depends(get_db), user: User = Depends(_require_superadmin)):
    from app.services.saas_pdf import saas_invoice_pdf

    inv = _inv(db, invoice_id)
    if not inv.number:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invoice not registered yet")
    return Response(saas_invoice_pdf(inv, user.preferred_language), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={inv.name}.pdf"})


@router.get("/invoices/{invoice_id}/attempts")
def attempts_ep(invoice_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    rows = db.query(InvoicePaymentAttempt).filter(InvoicePaymentAttempt.invoice_id == invoice_id).order_by(InvoicePaymentAttempt.id.desc()).all()
    return [{"id": r.id, "manual": r.manual, "success": r.success, "amount": float(r.amount or 0),
             "status": r.gateway_status, "card_last4": r.card_last4, "at": r.created_at.isoformat()} for r in rows]


@router.get("/clinics/{clinic_id}/history")
def clinic_history(clinic_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    rows = db.query(PlanChangeLog).filter(PlanChangeLog.clinic_id == clinic_id).order_by(PlanChangeLog.id.desc()).limit(200).all()
    return [{"id": r.id, "action": r.action, "detail": r.detail, "by": r.user_email, "at": r.created_at.isoformat()} for r in rows]


@router.get("/clinics/{clinic_id}/preview")
def preview_bill(clinic_id: int, month: str | None = None, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """What the invoice would be right now (no document is created)."""
    from app.services.saas_billing import get_billing, get_issuer

    clinic = _clinic_or_404(db, clinic_id)
    month = month or datetime.utcnow().strftime("%Y-%m")
    bill = calculate_monthly_bill(clinic_id, month, db)
    rate = Decimal(0) if get_billing(db, clinic_id).vat_excluded else Decimal(str(get_issuer(db).vat_rate))
    net = Decimal(str(bill["total_amount"]))
    vat = (net * rate / 100).quantize(Decimal("0.01"))
    return {"clinic": clinic.name, "month": month, "lines": bill["lines"], "net": float(net), "vat_rate": float(rate),
            "vat": float(vat), "total": float(net + vat), "doctors": bill["doctors"], "admins": bill["admins"],
            "workstations": bill["workstations"], "excess_workstations": bill["excess_workstations"]}


# ─── Special deals per clinic (custom plan terms, discounts, goodwill credits) ─────────────

class OverrideIn(BaseModel):
    monthly_price: float | None = Field(None, ge=0)
    doctors_limit: int | None = Field(None, ge=0)
    included_workstations: int | None = Field(None, ge=1, le=500)
    included_users: int | None = Field(None, ge=0)
    excess_doctor_price: float | None = Field(None, ge=0)
    excess_workstation_price: float | None = Field(None, ge=0)
    excess_user_price: float | None = Field(None, ge=0)
    notes: str | None = None


def _override_out(o) -> dict:
    f = lambda v: None if v is None else float(v)  # noqa: E731
    return {"monthly_price": f(o.monthly_price), "doctors_limit": o.doctors_limit,
            "included_workstations": o.included_workstations, "included_users": o.included_users,
            "excess_doctor_price": f(o.excess_doctor_price),
            "excess_workstation_price": f(o.excess_workstation_price),
            "excess_user_price": f(o.excess_user_price), "notes": o.notes} if o else None


@router.get("/clinics/{clinic_id}/deal")
def get_deal(clinic_id: int, db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    _clinic_or_404(db, clinic_id)
    o = db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic_id).first()
    ds = db.query(ClinicDiscount).filter(ClinicDiscount.clinic_id == clinic_id).order_by(ClinicDiscount.id.desc()).all()
    return {
        "override": _override_out(o),
        "discounts": [{"id": d.id, "line_type": d.line_type or "discount", "kind": d.kind, "value": float(d.value), "applies_to": d.applies_to, "reason": d.reason,
                       "remaining_uses": d.remaining_uses, "valid_from": d.valid_from.isoformat() if d.valid_from else None,
                       "valid_to": d.valid_to.isoformat() if d.valid_to else None, "is_active": d.is_active,
                       "by": d.created_by_email, "created_at": d.created_at.isoformat()} for d in ds],
    }


@router.put("/clinics/{clinic_id}/override")
def set_override(clinic_id: int, payload: OverrideIn, db: Session = Depends(get_db), admin: User = Depends(_require_superadmin)):
    """Custom plan terms for this clinic only. Send all nulls to go back to the standard plan."""
    _clinic_or_404(db, clinic_id)
    o = db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic_id).first()
    data = payload.model_dump()
    custom = {k: v for k, v in data.items() if k != "notes" and v is not None}
    if not custom:
        if o:
            db.delete(o)
            db.commit()
        log_change(db, clinic_id, admin, "deal_removed", "Condiciones estándar del plan")
        return {"override": None}
    if not o:
        o = ClinicPlanOverride(clinic_id=clinic_id)
        db.add(o)
    for k, v in data.items():
        setattr(o, k, v)
    db.commit()
    log_change(db, clinic_id, admin, "deal_set", ", ".join(f"{k}={v}" for k, v in custom.items()) + (f" · {payload.notes}" if payload.notes else ""))
    return {"override": _override_out(o)}


class DiscountIn(BaseModel):
    line_type: str = Field("discount", pattern="^(discount|charge)$")
    kind: str = Field("percent", pattern="^(percent|fixed)$")
    value: float = Field(gt=0)
    applies_to: str = Field("all", pattern="^(all|plan|addons)$")
    reason: str = Field(min_length=3, max_length=200)
    invoices: int | None = Field(1, ge=1, le=120, description="How many invoices it applies to; null = until valid_to / removed")
    valid_to: datetime | None = None


class ClinicAddonConfigurationIn(BaseModel):
    code: str = Field(pattern=r"^[a-z0-9_]{2,60}$")
    enabled: bool
    custom_price: float | None = Field(None, ge=0)
    quantity: int = Field(1, ge=1, le=1000)
    expires_at: datetime | None = None
    notes: str | None = None
    config: dict | None = None


class ClinicConfigurationIn(BaseModel):
    plan_id: int | None = None
    billable_workstations: int | None = Field(None, ge=1, le=500)
    fiscal_data: ClinicFiscalDataIn | None = None
    addons: list[ClinicAddonConfigurationIn] = Field(default_factory=list)
    override: OverrideIn | None = None
    discounts_to_add: list[DiscountIn] = Field(default_factory=list)
    remove_discount_ids: list[int] = Field(default_factory=list)


@router.post("/clinics/{clinic_id}/discounts", status_code=201)
def add_discount(clinic_id: int, p: DiscountIn, db: Session = Depends(get_db), admin: User = Depends(_require_superadmin)):
    """E.g. 100% for 1 invoice after a serious incident, 20% for 12 months as a launch offer, 50 EUR off once."""
    _clinic_or_404(db, clinic_id)
    if p.kind == "percent" and p.value > 100:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El porcentaje no puede superar 100")
    if p.line_type == "charge" and p.kind != "fixed":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Un cargo extra es siempre un importe fijo")
    d = ClinicDiscount(clinic_id=clinic_id, line_type=p.line_type, kind=p.kind, value=p.value, applies_to=p.applies_to, reason=p.reason,
                       remaining_uses=p.invoices, valid_to=p.valid_to, created_by_email=admin.email)
    db.add(d)
    db.commit()
    log_change(db, clinic_id, admin, "charge_added" if p.line_type == "charge" else "discount_added",
               f"{p.value}{'%' if p.kind == 'percent' else ' €'} sobre {p.applies_to} · {p.invoices or 'sin límite de'} factura(s) · {p.reason}")
    return {"id": d.id}


@router.delete("/clinics/{clinic_id}/discounts/{discount_id}")
def remove_discount(clinic_id: int, discount_id: int, db: Session = Depends(get_db), admin: User = Depends(_require_superadmin)):
    d = db.query(ClinicDiscount).filter(ClinicDiscount.id == discount_id, ClinicDiscount.clinic_id == clinic_id).first()
    if not d:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Discount not found")
    d.is_active = False
    db.commit()
    log_change(db, clinic_id, admin, "discount_removed", d.reason)
    return {"detail": "deactivated"}


@router.put("/clinics/{clinic_id}/configuration")
def update_clinic_configuration(
    clinic_id: int,
    payload: ClinicConfigurationIn,
    db: Session = Depends(get_db),
    admin: User = Depends(_require_superadmin),
):
    """Apply the clinic detail's reviewed draft in a single transaction."""
    clinic = _clinic_or_404(db, clinic_id)
    changes = payload.model_dump(exclude_unset=True)
    fiscal_data = payload.fiscal_data.model_dump(exclude_unset=True) if payload.fiscal_data else {}
    plan = None

    if "plan_id" in changes and payload.plan_id is not None:
        plan = db.query(Plan).filter(Plan.id == payload.plan_id).first()
        if not plan:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Plan not found")

    addon_codes = [item.code for item in payload.addons]
    if len(addon_codes) != len(set(addon_codes)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No se puede incluir el mismo add-on más de una vez")
    if set(addon_codes).intersection(BLOCKED_ADDON_CODES):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="One or more add-ons were not found")
    addons_by_code = {}
    if addon_codes:
        addons_by_code = {
            addon.code: addon for addon in db.query(Addon).filter(Addon.code.in_(addon_codes)).all()
        }
        unknown_addons = set(addon_codes) - set(addons_by_code)
        if unknown_addons:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=f"Add-ons no encontrados: {', '.join(sorted(unknown_addons))}")
        unavailable = [
            item.code for item in payload.addons
            if item.enabled and (
                not addons_by_code[item.code].is_active
                or addons_by_code[item.code].released is False
            )
        ]
        if unavailable:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail=f"No se pueden activar add-ons retirados o no publicados: {', '.join(sorted(unavailable))}",
            )

    discount_ids = set(payload.remove_discount_ids)
    if discount_ids:
        discounts_to_remove = db.query(ClinicDiscount).filter(
            ClinicDiscount.clinic_id == clinic_id,
            ClinicDiscount.id.in_(discount_ids),
        ).all()
        if {discount.id for discount in discounts_to_remove} != discount_ids:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Una o más líneas de factura no existen para esta clínica")
    else:
        discounts_to_remove = []

    if plan and not (plan.is_free or plan.monthly_price == 0):
        fiscal_values = {
            field: fiscal_data.get(field, getattr(clinic, field, None))
            for field in ("legal_name", "tax_id", "address")
        }
        missing = [
            label for field, label in (
                ("legal_name", "razón social"),
                ("tax_id", "NIF/CIF"),
                ("address", "dirección fiscal"),
            ) if not fiscal_values[field]
        ]
        billing = db.query(ClinicBilling).filter(ClinicBilling.clinic_id == clinic_id).first()
        effective_billing = billing or ClinicBilling(clinic_id=clinic_id)
        if "email" in fiscal_data:
            effective_billing.email = fiscal_data["email"]
        from app.services.saas_billing import resolve_billing_contact

        billing_email, _ = resolve_billing_contact(db, clinic_id, effective_billing)
        if not billing_email:
            missing.append("correo corporativo o email del owner")
        if missing:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"No se puede asignar un plan de pago sin datos fiscales completos. Faltan: {', '.join(missing)}.",
            )

    audit_events: list[tuple[str, str]] = []

    try:
        if "plan_id" in changes and clinic.plan_id != payload.plan_id:
            previous = db.query(Plan).filter(Plan.id == clinic.plan_id).first() if clinic.plan_id else None
            clinic.plan_id = payload.plan_id
            next_name = plan.name if plan else "Sin plan"
            audit_events.append(("plan_assigned", f"{previous.name if previous else '—'} → {next_name}"))

        if "billable_workstations" in changes and clinic.billable_workstations != payload.billable_workstations:
            previous_workstations = clinic.billable_workstations
            clinic.billable_workstations = payload.billable_workstations
            audit_events.append(("workstations_updated", f"{previous_workstations} → {payload.billable_workstations}"))

        if fiscal_data:
            billing = db.query(ClinicBilling).filter(ClinicBilling.clinic_id == clinic_id).first()
            if not billing:
                billing = ClinicBilling(clinic_id=clinic_id)
                db.add(billing)
            billing_fields = {
                "legal_name": "company_name",
                "tax_id": "vat_name",
                "address": "address",
                "email": "email",
            }
            for field, value in fiscal_data.items():
                setattr(clinic, field, value)
                billing_field = billing_fields.get(field)
                if billing_field:
                    setattr(billing, billing_field, value)
            audit_events.append(("fiscal_data_updated", f"Fields: {', '.join(sorted(fiscal_data))}"))

        for addon_draft in payload.addons:
            addon = db.query(ClinicAddon).filter(
                ClinicAddon.clinic_id == clinic_id,
                ClinicAddon.addon_code == addon_draft.code,
            ).first()
            if not addon:
                addon = ClinicAddon(clinic_id=clinic_id, addon_code=addon_draft.code)
                db.add(addon)
                db.flush()
            before = (addon.enabled, addon.custom_price, addon.quantity, addon.expires_at, addon.notes)
            addon.enabled = addon_draft.enabled
            addon.custom_price = addon_draft.custom_price
            addon.quantity = addon_draft.quantity
            addon.expires_at = addon_draft.expires_at
            addon.notes = addon_draft.notes
            if addon_draft.config is not None:
                addon.config = json.dumps(addon_draft.config)
            if addon.enabled and not addon.activated_at:
                addon.activated_at = datetime.utcnow()
            after = (addon.enabled, addon.custom_price, addon.quantity, addon.expires_at, addon.notes)
            if before != after:
                action = "addon_enabled" if addon.enabled else "addon_disabled"
                audit_events.append((action, f"{addon_draft.code} · configuración actualizada"))

        if payload.override is not None:
            override = db.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic_id).first()
            override_data = payload.override.model_dump()
            custom = {key: value for key, value in override_data.items() if key != "notes" and value is not None}
            if not custom:
                if override:
                    db.delete(override)
                    audit_events.append(("deal_removed", "Condiciones estándar del plan"))
            else:
                if not override:
                    override = ClinicPlanOverride(clinic_id=clinic_id)
                    db.add(override)
                for key, value in override_data.items():
                    setattr(override, key, value)
                audit_events.append(("deal_set", ", ".join(f"{key}={value}" for key, value in custom.items())))

        for discount in discounts_to_remove:
            if discount.is_active:
                discount.is_active = False
                audit_events.append(("discount_removed", discount.reason))

        for draft in payload.discounts_to_add:
            if draft.kind == "percent" and draft.value > 100:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El porcentaje no puede superar 100")
            if draft.line_type == "charge" and draft.kind != "fixed":
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Un cargo extra es siempre un importe fijo")
            db.add(ClinicDiscount(
                clinic_id=clinic_id,
                line_type=draft.line_type,
                kind=draft.kind,
                value=draft.value,
                applies_to=draft.applies_to,
                reason=draft.reason,
                remaining_uses=draft.invoices,
                valid_to=draft.valid_to,
                created_by_email=admin.email,
            ))
            audit_events.append(("charge_added" if draft.line_type == "charge" else "discount_added", draft.reason))

        for action, detail in audit_events:
            db.add(PlanChangeLog(
                clinic_id=clinic_id,
                user_id=admin.id,
                user_email=admin.email,
                action=action,
                detail=detail,
            ))
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"detail": "Configuración de clínica guardada", "changes": len(audit_events)}


@router.post("/clinics/{clinic_id}/seed-demo")
def seed_demo_data(clinic_id: int, db: Session = Depends(get_db), admin: User = Depends(_require_superadmin)):
    """Load the current commercial sample patients into a clinic. Idempotent; creates no users."""
    from app.services.commercial_seed import seed_commercial_demo

    clinic = _clinic_or_404(db, clinic_id)
    res = seed_commercial_demo(db, clinic)
    if not res.get("skipped"):
        log_change(db, clinic_id, admin, "demo_loaded", f"{res.get('patients')} pacientes, {res.get('consultations')} citas")
    return res


# ─── SaaS Analytics Dashboard (P2-18) ──────────────────────────────────────

@router.get("/analytics")
def saas_analytics(db: Session = Depends(get_db), _: User = Depends(_require_superadmin)):
    """Aggregated SaaS business metrics for the superadmin dashboard.

    Returns:
    - plan_distribution: clinics count per plan
    - status_distribution: clinics count per status (active, trial, suspended)
    - trial_conversion: how many trials converted to active vs expired/suspended
    - signup_cohort: clinics created per month (last 12 months)
    - top_clinics: top 10 clinics by monthly revenue
    - top_addons: most used add-ons with revenue
    - churn_metrics: lost invoices count and amount for last 3 months
    - mrr_trend: month-over-month MRR change
    """
    now = datetime.utcnow()
    current_month = now.strftime("%Y-%m")

    # --- Plan distribution ---
    plan_dist = []
    for plan in db.query(Plan).filter(Plan.is_active.is_(True)).order_by(Plan.monthly_price.desc()).all():
        count = (
            db.query(Clinic)
            .filter(Clinic.plan_id == plan.id, Clinic.is_active.is_(True))
            .count()
        )
        if count > 0:
            plan_dist.append({
                "plan_id": plan.id,
                "plan_name": plan.name,
                "monthly_price": float(plan.monthly_price),
                "clinics": count,
            })

    # --- Status distribution ---
    status_dist = []
    for status_val in ["active", "trial", "suspended"]:
        count = db.query(Clinic).filter(Clinic.status == status_val, Clinic.is_active.is_(True)).count()
        if count > 0:
            status_dist.append({"status": status_val, "clinics": count})

    # --- Trial conversion ---
    # Clinics that were in trial and are now active (converted)
    converted_trials = db.query(Clinic).filter(
        Clinic.status == "active",
        Clinic.trial_ends_at.isnot(None),
        Clinic.trial_ends_at < now,
    ).count()
    # Clinics still in trial
    active_trials = db.query(Clinic).filter(Clinic.status == "trial").count()
    # Clinics whose trial expired and got suspended
    expired_trials = db.query(Clinic).filter(
        Clinic.status == "suspended",
        Clinic.suspension_reason.like("%trial%"),
    ).count()
    total_trials = converted_trials + expired_trials
    trial_conversion_rate = round(converted_trials / total_trials * 100, 1) if total_trials > 0 else 0.0

    trial_conversion = {
        "converted": converted_trials,
        "active_trials": active_trials,
        "expired": expired_trials,
        "total_completed": total_trials,
        "conversion_rate": trial_conversion_rate,
    }

    # --- Signup cohort (last 12 months) ---
    signup_cohort = []
    for i in range(11, -1, -1):
        target_date = now - timedelta(days=30 * i)
        month_str = target_date.strftime("%Y-%m")
        month_start = target_date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if i < 11:
            next_month = (month_start + timedelta(days=32)).replace(day=1)
        else:
            next_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0) + timedelta(days=32)
        next_month = next_month.replace(day=1)

        count = (
            db.query(Clinic)
            .filter(
                Clinic.is_active.is_(True),
                Clinic.created_at >= month_start,
                Clinic.created_at < next_month,
            )
            .count()
        )
        signup_cohort.append({"month": month_str, "clinics": count})
    signup_cohort.reverse()

    # --- Top clinics by revenue ---
    top_clinics = []
    for c in db.query(Clinic).filter(Clinic.is_active.is_(True)).order_by(Clinic.name).all():
        if c.status == "suspended" or c.plan is None:
            continue
        bill = calculate_monthly_bill(c.id, current_month, db)
        total = bill["total_amount"]
        if total > 0:
            top_clinics.append({
                "clinic_id": c.id,
                "name": c.name,
                "plan": c.plan.name,
                "status": c.status,
                "monthly_revenue": round(total, 2),
            })
    top_clinics.sort(key=lambda x: x["monthly_revenue"], reverse=True)
    top_clinics = top_clinics[:10]

    # --- Top add-ons ---
    addon_stats = {}
    for ca in db.query(ClinicAddon).filter(ClinicAddon.enabled.is_(True)).all():
        addon = db.query(Addon).filter(Addon.code == ca.addon_code).first()
        if not addon:
            continue
        code = ca.addon_code
        if code not in addon_stats:
            price = float(ca.custom_price or addon.monthly_price or 0)
            addon_stats[code] = {
                "code": code,
                "name": addon.name,
                "clinics": 0,
                "revenue": 0.0,
            }
        addon_stats[code]["clinics"] += 1
        addon_stats[code]["revenue"] += price
    top_addons = sorted(addon_stats.values(), key=lambda x: x["revenue"], reverse=True)
    for a in top_addons:
        a["revenue"] = round(a["revenue"], 2)

    # --- Churn metrics (last 3 months) ---
    churn_metrics = []
    for i in range(2, -1, -1):
        target = now.replace(day=1) - timedelta(days=30 * i)
        month_str = target.strftime("%Y-%m")
        lost_invoices = (
            db.query(Invoice)
            .filter(Invoice.month == month_str, Invoice.status == "lost")
            .all()
        )
        lost_amount = sum(float(inv.total_amount or 0) for inv in lost_invoices)
        churn_metrics.append({
            "month": month_str,
            "lost_count": len(lost_invoices),
            "lost_amount": round(lost_amount, 2),
        })
    churn_metrics.reverse()

    # --- MRR trend (last 6 months) ---
    mrr_trend = []
    for i in range(5, -1, -1):
        target = now.replace(day=1) - timedelta(days=30 * i)
        month_str = target.strftime("%Y-%m")
        # Sum of active (non-suspended) clinics' bills for that month
        total_mrr = 0.0
        for c in db.query(Clinic).filter(Clinic.is_active.is_(True)).all():
            if c.status == "suspended" or c.plan is None:
                continue
            # Only count if the clinic existed in that month
            if c.created_at > target.replace(day=28):
                continue
            bill = calculate_monthly_bill(c.id, month_str, db)
            total_mrr += bill["total_amount"]
        mrr_trend.append({"month": month_str, "mrr": round(total_mrr, 2)})
    mrr_trend.reverse()

    # --- Overall summary ---
    total_clinics = db.query(Clinic).filter(Clinic.is_active.is_(True)).count()
    total_users = (
        db.query(ClinicMembership.id)
        .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            Clinic.is_active.is_(True),
            ClinicMembership.status == "active",
            User.is_active.is_(True),
        )
        .count()
    )
    # Total patients across all active clinics
    patient_subq = (
        db.query(Patient.clinic_id, func.count(Patient.id).label("cnt"))
        .filter(Patient.clinic_id.in_(db.query(Clinic.id).filter(Clinic.is_active.is_(True))))
        .group_by(Patient.clinic_id)
        .subquery()
    )
    total_patients = db.query(func.coalesce(func.sum(patient_subq.c.cnt), 0)).scalar()

    # Current MRR from overview-style calculation
    current_mrr = 0.0
    for c in db.query(Clinic).filter(Clinic.is_active.is_(True)).all():
        if c.status == "suspended" or c.plan is None:
            continue
        bill = calculate_monthly_bill(c.id, current_month, db)
        current_mrr += bill["total_amount"]

    return {
        "summary": {
            "total_clinics": total_clinics,
            "total_users": total_users,
            "total_patients": total_patients,
            "current_mrr": round(current_mrr, 2),
        },
        "plan_distribution": plan_dist,
        "status_distribution": status_dist,
        "trial_conversion": trial_conversion,
        "signup_cohort": signup_cohort,
        "top_clinics": top_clinics,
        "top_addons": top_addons,
        "churn_metrics": churn_metrics,
        "mrr_trend": mrr_trend,
    }


# ─── Dev-only reset (superadmin, typed confirmation) ────────────────────────

DEV_RESET_PHRASE = "BORRAR TODO"
_DEV_RESET_KEEP = {"plans", "addons", "alembic_version"}


def _dev_reset_enabled() -> bool:
    from app.core.config import get_settings

    return get_settings().ENV == "development"


class DevResetRequest(BaseModel):
    confirm: str


@router.get("/dev-reset")
def dev_reset_status(_: User = Depends(_require_superadmin)):
    return {"enabled": _dev_reset_enabled(), "phrase": DEV_RESET_PHRASE}


@router.post("/dev-reset")
def dev_reset(body: DevResetRequest, db: Session = Depends(get_db), me: User = Depends(_require_superadmin)):
    """Wipe all data except plans/add-ons and the calling superadmin. Development only, irreversible."""
    from app.db.session import Base

    if not _dev_reset_enabled():
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="dev-reset only works with ENV=development")
    if body.confirm.strip() != DEV_RESET_PHRASE:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"Escribe exactamente: {DEV_RESET_PHRASE}")

    keep_id = me.id
    me.clinic_id = None  # so clinics can be deleted; the superadmin does not belong to a clinic
    db.flush()
    cleared = 0
    try:
        for table in reversed(Base.metadata.sorted_tables):  # children before parents
            if table.name in _DEV_RESET_KEEP:
                continue
            stmt = table.delete()
            if table.name == "users":
                stmt = stmt.where(table.c.id != keep_id)
            db.execute(stmt)
            cleared += 1
        db.commit()
    except Exception:
        db.rollback()  # all-or-nothing
        raise HTTPException(status.HTTP_409_CONFLICT, detail="No se pudo resetear; no se ha borrado nada")
    return {"status": "ok", "tables_cleared": cleared, "kept": sorted(_DEV_RESET_KEEP) + ["superadmin actual"]}
