"""Clinic membership management and single-use staff invitations."""
import hashlib
import logging
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.features.identity.dependencies import get_current_user
from app.core.config import get_settings
from app.core.permissions import require_perm
from app.core.security import get_password_hash
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.clinic import ClinicWorkstationSession
from app.models.membership import ClinicInvitation, ClinicMembership
from app.models.user import User
from app.services.audit import log_access
from app.services.email import get_email_service

router = APIRouter()
logger = logging.getLogger(__name__)
INVITATION_TTL_DAYS = 7
INVITABLE_ROLES = {"specialist", "medical_admin", "administration", "reception"}


class InvitationCreate(BaseModel):
    email: EmailStr
    role: str


class InvitationAccept(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    password: str | None = Field(default=None, min_length=12, max_length=128)


class MembershipUpdate(BaseModel):
    role: str | None = None
    status: str | None = None
    is_medical_professional: bool | None = None


def _require_clinic_manager(user):
    if not user.clinic_id or user.role not in {"owner", "medical_admin"}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="No tienes permiso para gestionar el equipo")


def _membership_payload(membership: ClinicMembership) -> dict:
    return {
        "id": membership.id,
        "user_id": membership.user_id,
        "clinic_id": membership.clinic_id,
        "email": membership.user.email,
        "full_name": membership.user.full_name,
        "role": membership.role,
        "status": membership.status,
        "commission_pct": float(membership.commission_pct) if membership.commission_pct is not None else None,
        "created_at": membership.created_at.isoformat() if membership.created_at else None,
    }


def _invitation_link(token: str) -> str:
    base_url = get_settings().PUBLIC_APP_URL.rstrip("/")
    return f"{base_url}/invitations/accept?token={token}"


def _send_invitation_email(
    invitation: ClinicInvitation,
    clinic: Clinic,
    inviter,
    invite_url: str,
) -> bool:
    try:
        result = get_email_service().send_clinic_invitation(
            invitation.email,
            clinic.name,
            inviter.full_name or inviter.email,
            invitation.role,
            invite_url,
            language=getattr(inviter, "preferred_language", "es"),
        )
        return not (isinstance(result, dict) and result.get("success") is False)
    except Exception as exc:
        response = getattr(exc, "response", None)
        provider_status = getattr(exc, "provider_status", None) or getattr(
            response, "status_code", None
        )
        provider_code = getattr(exc, "provider_code", None)
        logger.warning(
            "Clinic invitation email delivery failed: invitation_id=%s clinic_id=%s "
            "error_type=%s provider_status=%s provider_code=%s",
            invitation.id,
            invitation.clinic_id,
            type(exc).__name__,
            provider_status,
            provider_code,
        )
        return False


def _rotate_invitation_token(db: Session, invitation: ClinicInvitation) -> str:
    raw_token = secrets.token_urlsafe(48)
    invitation.token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    invitation.expires_at = datetime.utcnow() + timedelta(days=INVITATION_TTL_DAYS)
    db.commit()
    return raw_token


@router.get("/clinic/memberships")
def list_clinic_memberships(
    user=Depends(require_perm("staff.manage")),
    db: Session = Depends(get_db),
):
    _require_clinic_manager(user)
    memberships = (
        db.query(ClinicMembership)
        .filter(ClinicMembership.clinic_id == user.clinic_id)
        .order_by(ClinicMembership.role.asc(), ClinicMembership.id.asc())
        .all()
    )
    invitations = (
        db.query(ClinicInvitation)
        .filter(ClinicInvitation.clinic_id == user.clinic_id, ClinicInvitation.status == "pending")
        .order_by(ClinicInvitation.created_at.desc())
        .all()
    )
    return {
        "members": [_membership_payload(item) for item in memberships],
        "invitations": [
            {
                "id": item.id,
                "email": item.email,
                "role": item.role,
                "expires_at": item.expires_at.isoformat(),
                "status": item.status,
            }
            for item in invitations
        ],
    }


@router.post("/clinic/memberships/invitations", status_code=status.HTTP_201_CREATED)
def create_clinic_invitation(
    payload: InvitationCreate,
    request: Request,
    user=Depends(require_perm("staff.manage")),
    db: Session = Depends(get_db),
):
    _require_clinic_manager(user)
    email = str(payload.email).strip().lower()
    role = payload.role.strip().lower()
    if role not in INVITABLE_ROLES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Rol no permitido para invitaciones")
    if role == "medical_admin" and user.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Solo el propietario puede invitar administradores médicos")

    from app.services.billing import free_plan_cap_error

    cap = free_plan_cap_error(db, user.clinic_id, role, role in {"specialist", "medical_admin"})
    if cap:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, detail=cap)

    existing_user = db.query(User).filter(func.lower(User.email) == email).first()
    if existing_user and existing_user.is_superuser:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="No se puede asociar una cuenta de superadmin a una clínica")
    if existing_user:
        existing_membership = db.query(ClinicMembership).filter(
            ClinicMembership.user_id == existing_user.id,
            ClinicMembership.clinic_id == user.clinic_id,
            ClinicMembership.status == "active",
        ).first()
        if existing_membership:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Ese usuario ya pertenece a esta clínica")

    for pending in db.query(ClinicInvitation).filter(
        ClinicInvitation.clinic_id == user.clinic_id,
        func.lower(ClinicInvitation.email) == email,
        ClinicInvitation.status == "pending",
    ).all():
        pending.status = "revoked"

    raw_token = secrets.token_urlsafe(48)
    clinic = db.get(Clinic, user.clinic_id)
    invitation = ClinicInvitation(
        clinic_id=user.clinic_id,
        email=email,
        role=role,
        token_hash=hashlib.sha256(raw_token.encode()).hexdigest(),
        invited_by_user_id=user.id,
        expires_at=datetime.utcnow() + timedelta(days=INVITATION_TTL_DAYS),
    )
    db.add(invitation)
    db.flush()
    db.commit()
    invite_url = _invitation_link(raw_token)
    email_sent = _send_invitation_email(invitation, clinic, user, invite_url)
    log_access(
        db, "CLINIC_MEMBER_INVITED", "ClinicInvitation", invitation.id,
        user_id=user.id, user_email=user.email, clinic_id=user.clinic_id,
        request=request,
        details=f"Invitación creada para {email} con rol {role}; email_sent={email_sent}",
    )
    return {
        "id": invitation.id,
        "email": email,
        "role": role,
        "expires_at": invitation.expires_at.isoformat(),
        "email_sent": email_sent,
        "invite_url": invite_url,
    }


@router.post("/clinic/memberships/invitations/{invitation_id}/resend")
def resend_clinic_invitation(
    invitation_id: int,
    request: Request,
    user=Depends(require_perm("staff.manage")),
    db: Session = Depends(get_db),
):
    _require_clinic_manager(user)
    invitation = db.query(ClinicInvitation).filter(
        ClinicInvitation.id == invitation_id,
        ClinicInvitation.clinic_id == user.clinic_id,
        ClinicInvitation.status == "pending",
    ).first()
    if not invitation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Invitación no encontrada")

    token = _rotate_invitation_token(db, invitation)
    invite_url = _invitation_link(token)
    clinic = db.get(Clinic, user.clinic_id)
    email_sent = _send_invitation_email(invitation, clinic, user, invite_url)
    log_access(
        db,
        "CLINIC_INVITATION_RESENT",
        "ClinicInvitation",
        invitation.id,
        user_id=user.id,
        user_email=user.email,
        clinic_id=user.clinic_id,
        request=request,
        details=f"Reenvío solicitado; email_sent={email_sent}",
    )
    return {
        "id": invitation.id,
        "email": invitation.email,
        "expires_at": invitation.expires_at.isoformat(),
        "email_sent": email_sent,
        "invite_url": invite_url,
    }


@router.post("/clinic/memberships/invitations/{invitation_id}/link")
def create_clinic_invitation_link(
    invitation_id: int,
    request: Request,
    user=Depends(require_perm("staff.manage")),
    db: Session = Depends(get_db),
):
    _require_clinic_manager(user)
    invitation = db.query(ClinicInvitation).filter(
        ClinicInvitation.id == invitation_id,
        ClinicInvitation.clinic_id == user.clinic_id,
        ClinicInvitation.status == "pending",
    ).first()
    if not invitation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Invitación no encontrada")

    token = _rotate_invitation_token(db, invitation)
    invite_url = _invitation_link(token)
    log_access(
        db,
        "CLINIC_INVITATION_LINK_GENERATED",
        "ClinicInvitation",
        invitation.id,
        user_id=user.id,
        user_email=user.email,
        clinic_id=user.clinic_id,
        request=request,
        details="Se generó un enlace de invitación nuevo; el anterior quedó invalidado",
    )
    return {
        "id": invitation.id,
        "email": invitation.email,
        "expires_at": invitation.expires_at.isoformat(),
        "invite_url": invite_url,
    }


@router.delete("/clinic/memberships/invitations/{invitation_id}")
def revoke_clinic_invitation(
    invitation_id: int,
    request: Request,
    user=Depends(require_perm("staff.manage")),
    db: Session = Depends(get_db),
):
    _require_clinic_manager(user)
    invitation = db.query(ClinicInvitation).filter(
        ClinicInvitation.id == invitation_id,
        ClinicInvitation.clinic_id == user.clinic_id,
        ClinicInvitation.status == "pending",
    ).first()
    if not invitation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Invitación no encontrada")
    invitation.status = "revoked"
    db.commit()
    log_access(db, "CLINIC_INVITATION_REVOKED", "ClinicInvitation", invitation.id,
               user_id=user.id, user_email=user.email, clinic_id=user.clinic_id, request=request)
    return {"revoked": True}


@router.patch("/clinic/memberships/{membership_id}")
def update_clinic_membership(
    membership_id: int,
    payload: MembershipUpdate,
    request: Request,
    user=Depends(require_perm("staff.manage")),
    db: Session = Depends(get_db),
):
    _require_clinic_manager(user)
    membership = db.query(ClinicMembership).filter(
        ClinicMembership.id == membership_id,
        ClinicMembership.clinic_id == user.clinic_id,
    ).first()
    if not membership:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Miembro no encontrado")
    if membership.user_id == user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="No puedes cambiar tu propia membresía")

    changes = payload.model_dump(exclude_unset=True)
    if membership.role == "owner" and user.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Solo el propietario puede gestionar otra cuenta propietaria")
    if "role" in changes:
        role = changes["role"]
        if role not in INVITABLE_ROLES and role != "owner":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Rol no permitido")
        if role == "owner" and user.role != "owner":
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Solo el propietario puede asignar ese rol")
        if role == "medical_admin" and user.role != "owner":
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Solo el propietario puede asignar ese rol")
    if "status" in changes and changes["status"] not in {"active", "inactive"}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Estado no permitido")
    if changes.get("is_medical_professional") is True and not membership.is_medical_professional:
        from app.services.billing import free_plan_cap_error

        cap = free_plan_cap_error(db, user.clinic_id, membership.role, True)
        if cap:
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, detail=cap)

    removing_owner = membership.role == "owner" and (
        changes.get("role", "owner") != "owner" or changes.get("status", membership.status) != "active"
    )
    if removing_owner:
        other_owners = db.query(ClinicMembership.id).filter(
            ClinicMembership.clinic_id == user.clinic_id,
            ClinicMembership.role == "owner",
            ClinicMembership.status == "active",
            ClinicMembership.id != membership.id,
        ).count()
        if not other_owners:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="La clínica debe conservar al menos un propietario activo")

    for key, value in changes.items():
        setattr(membership, key, value)
    membership.updated_at = datetime.utcnow()
    if membership.status != "active":
        db.query(ClinicWorkstationSession).filter(
            ClinicWorkstationSession.clinic_id == membership.clinic_id,
            ClinicWorkstationSession.user_id == membership.user_id,
        ).delete(synchronize_session=False)
    db.commit()
    log_access(db, "CLINIC_MEMBERSHIP_UPDATED", "ClinicMembership", membership.id,
               user_id=user.id, user_email=user.email, clinic_id=user.clinic_id,
               request=request, details=str(changes))
    return _membership_payload(membership)


@router.post("/clinic/invitations/accept")
def accept_clinic_invitation(payload: InvitationAccept, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(payload.token.encode()).hexdigest()
    invitation = db.query(ClinicInvitation).filter(
        ClinicInvitation.token_hash == token_hash,
        ClinicInvitation.status == "pending",
    ).with_for_update().first()
    now = datetime.utcnow()
    if not invitation or invitation.expires_at <= now:
        if invitation:
            invitation.status = "expired"
            db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="La invitación no existe o ha caducado")

    clinic = db.query(Clinic).filter(Clinic.id == invitation.clinic_id).with_for_update().first()
    if not clinic or not clinic.is_active or clinic.status == "suspended":
        raise HTTPException(status.HTTP_410_GONE, detail="La clínica no está disponible para nuevas incorporaciones")
    if clinic.read_only_until and clinic.read_only_until > now:
        raise HTTPException(status.HTTP_423_LOCKED, detail="La clínica está en modo de solo lectura")

    user = db.query(User).filter(func.lower(User.email) == invitation.email.lower()).with_for_update().first()
    if user and user.is_superuser:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="No se puede asociar una cuenta de superadmin a una clínica")
    if user and not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="La cuenta está desactivada")
    created_user = False
    if not user:
        if not payload.full_name or not payload.password:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Nombre y contraseña son obligatorios para crear la cuenta")
        user = User(
            email=invitation.email,
            full_name=payload.full_name,
            hashed_password=get_password_hash(payload.password),
            role=invitation.role,
            clinic_id=invitation.clinic_id,
            is_medical_professional=invitation.role == "specialist",
            is_first_login=False,
        )
        db.add(user)
        db.flush()
        created_user = True

    from app.services.billing import free_plan_cap_error

    cap = free_plan_cap_error(
        db, invitation.clinic_id, invitation.role, invitation.role in {"specialist", "medical_admin"}
    )
    if cap:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, detail=cap)

    membership = db.query(ClinicMembership).filter(
        ClinicMembership.user_id == user.id,
        ClinicMembership.clinic_id == invitation.clinic_id,
    ).with_for_update().first()
    if membership and membership.status == "active" and not created_user:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="La cuenta ya pertenece a esta clínica")
    if membership:
        membership.role = invitation.role
        membership.status = "active"
        membership.is_medical_professional = invitation.role in {"specialist", "medical_admin"} or membership.is_medical_professional
        membership.invited_by_user_id = invitation.invited_by_user_id
        membership.updated_at = now
    else:
        membership = ClinicMembership(
            user_id=user.id,
            clinic_id=invitation.clinic_id,
            role=invitation.role,
            status="active",
            is_medical_professional=invitation.role in {"specialist", "medical_admin"},
            invited_by_user_id=invitation.invited_by_user_id,
        )
        db.add(membership)

    invitation.status = "accepted"
    invitation.accepted_user_id = user.id
    invitation.accepted_at = now
    db.commit()
    return {"accepted": True, "email": user.email, "clinic_id": invitation.clinic_id, "message": "Invitación aceptada. Ya puedes iniciar sesión."}