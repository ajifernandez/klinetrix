"""Impersonation API endpoints for superadmin account emulation.

Allows superadmins to impersonate any user for customer success and debugging.
All impersonation actions are logged in the audit trail for RGPD compliance.
"""
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.features.identity.dependencies import get_current_user
from app.db.session import get_db
from app.core.security import create_access_token
from app.models.user import User
from app.services.audit import log_access
from app.models.clinic import Clinic
from app.models.membership import ClinicMembership
from app.core.user_context import AuthenticatedUser
from app.services.workstation_sessions import (
    release_workstation_session,
    reserve_workstation_session,
)
from app.services.impersonation import (
    create_impersonation_session,
    find_clinic_admin,
    get_active_impersonations,
    get_active_support_access,
    get_impersonation_history,
    list_clinics_for_impersonation,
    stop_impersonation_session,
)

router = APIRouter()


class ImpersonateRequest(BaseModel):
    target_user_id: int = Field(..., description="ID of the user to impersonate")
    membership_id: int | None = Field(None, description="Optional membership context for multi-clinic users")
    reason: Optional[str] = Field(None, description="Optional reason for impersonation")


class ImpersonateClinicRequest(BaseModel):
    clinic_id: int = Field(..., description="ID of the clinic to impersonate")
    reason: Optional[str] = Field(None, description="Optional reason for impersonation")


class ClinicForImpersonationOut(BaseModel):
    id: int
    name: str
    status: str
    plan_name: Optional[str] = None
    admin_user: Optional[dict] = None
    user_count: int


class ImpersonationOut(BaseModel):
    access_token: str
    token_type: str
    impersonator_email: str
    target_user_id: int
    target_user_email: str
    target_user_role: Optional[str] = None
    target_clinic_id: Optional[int] = None
    session_id: int
    started_at: str
    mode: str = "impersonation"
    clinic_name: Optional[str] = None
    expires_at: Optional[str] = None


class ImpersonationSessionOut(BaseModel):
    id: int
    impersonator_email: str
    target_user_email: str
    target_clinic_id: Optional[int] = None
    reason: Optional[str] = None
    is_active: bool
    started_at: str
    ended_at: Optional[str] = None
    mode: str = "impersonation"
    expires_at: Optional[str] = None


# ─── Impersonate a user ─────────────────────────────────────────────────────

@router.post("/impersonate", response_model=ImpersonationOut)
def impersonate_user(
    payload: ImpersonateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start impersonating another user. Superadmin only."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only superadmins can impersonate users",
        )

    target_user = db.query(User).filter(User.id == payload.target_user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Target user not found")

    if not target_user.is_active:
        raise HTTPException(status_code=400, detail="Cannot impersonate an inactive user")

    target_membership = None
    if payload.membership_id is not None:
        target_membership = db.query(ClinicMembership).filter(
            ClinicMembership.id == payload.membership_id,
            ClinicMembership.user_id == target_user.id,
            ClinicMembership.status == "active",
        ).first()
        if not target_membership:
            raise HTTPException(status_code=404, detail="Active target membership not found")
    elif target_user.clinic_id is not None:
        target_membership = db.query(ClinicMembership).filter(
            ClinicMembership.user_id == target_user.id,
            ClinicMembership.clinic_id == target_user.clinic_id,
            ClinicMembership.status == "active",
        ).first()
    target_user_context = AuthenticatedUser(
        target_user,
        target_membership,
        db.get(Clinic, target_membership.clinic_id) if target_membership else None,
    )

    workstation_session = reserve_workstation_session(
        db, target_user_context, request.headers.get("x-workstation-id")
    )

    # Create impersonation session
    session = create_impersonation_session(
        db=db,
        impersonator=current_user,
        target_user=target_user_context,
        reason=payload.reason,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )

    # Log the impersonation start
    log_access(
        db,
        "START_IMPERSONATION",
        "User",
        target_user.id,
        user_id=current_user.id,
        user_email=current_user.email,
        clinic_id=target_user_context.clinic_id,
        ip_address=request.client.host if request.client else None,
        details=f"Impersonating {target_user.email}. Reason: {payload.reason or 'N/A'}",
    )

    # Create an access token for the target user with impersonation metadata
    token_data = {
        "sub": str(target_user.id),
        "impersonated_by": str(current_user.id),
        "impersonation_session": session.session_token,
    }
    if target_membership:
        token_data.update({"membership_id": target_membership.id, "clinic_id": target_membership.clinic_id})
    if workstation_session:
        token_data["workstation_session"] = workstation_session.session_key
    access_token = create_access_token(data=token_data)

    return ImpersonationOut(
        access_token=access_token,
        token_type="bearer",
        impersonator_email=current_user.email,
        target_user_id=target_user.id,
        target_user_email=target_user.email,
        target_user_role=target_user_context.role,
        target_clinic_id=target_user_context.clinic_id,
        session_id=session.id,
        started_at=session.started_at.isoformat(),
    )


# ─── Impersonate a clinic (as its admin) ────────────────────────────────────

@router.post("/impersonate-clinic", response_model=ImpersonationOut)
def impersonate_clinic(
    payload: ImpersonateClinicRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Grant the superadmin temporary owner-level support access to a clinic."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only superadmins can impersonate users",
        )

    clinic = db.query(Clinic).filter(Clinic.id == payload.clinic_id).first()
    if not clinic:
        raise HTTPException(status_code=404, detail="Clinic not found")

    if not clinic.is_active:
        raise HTTPException(status_code=400, detail="Cannot impersonate a suspended clinic")

    support_identity = db.query(User).filter(User.id == current_user.id).first()
    support_context = AuthenticatedUser(
        support_identity,
        clinic=clinic,
        role_override="owner",
        clinic_id_override=clinic.id,
    )
    workstation_session = reserve_workstation_session(
        db, support_context, request.headers.get("x-workstation-id")
    )

    # Create a revocable support-access session without changing clinic membership.
    session = create_impersonation_session(
        db=db,
        impersonator=current_user,
        target_user=current_user,
        target_clinic_id=clinic.id,
        mode="support_access",
        expires_at=datetime.utcnow() + timedelta(hours=8),
        reason=payload.reason or f"Support access to clinic: {clinic.name}",
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    db.info["support_access_session_id"] = session.id
    request.state.support_access_session_id = session.id

    log_access(
        db,
        "START_SUPPORT_ACCESS",
        "Clinic",
        clinic.id,
        user_id=current_user.id,
        user_email=current_user.email,
        clinic_id=clinic.id,
        ip_address=request.client.host if request.client else None,
        details=(
            f"Support access started by {current_user.email} for '{clinic.name}' "
            f"with owner-level permissions. Reason: {payload.reason or 'N/A'}"
        ),
    )

    token_data = {
        "sub": str(current_user.id),
        "clinic_id": clinic.id,
        "support_access_session": session.session_token,
    }
    if workstation_session:
        token_data["workstation_session"] = workstation_session.session_key
    access_token = create_access_token(data=token_data, expires_delta=timedelta(hours=8))

    return ImpersonationOut(
        access_token=access_token,
        token_type="bearer",
        impersonator_email=current_user.email,
        target_user_id=current_user.id,
        target_user_email=current_user.email,
        target_user_role="owner",
        target_clinic_id=clinic.id,
        session_id=session.id,
        started_at=session.started_at.isoformat(),
        mode="support_access",
        clinic_name=clinic.name,
        expires_at=session.expires_at.isoformat(),
    )


# ─── List clinics for impersonation ─────────────────────────────────────────

@router.get("/clinics", response_model=list[ClinicForImpersonationOut])
def list_clinics_for_impersonation_endpoint(
    q: Optional[str] = Query(None, description="Search by clinic name"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List active clinics with their admin info. Superadmin only."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only superadmins can list clinics for impersonation",
        )

    clinics = list_clinics_for_impersonation(db, search=q)
    return clinics


# ─── Stop impersonation ─────────────────────────────────────────────────────

@router.post("/stop-impersonation", status_code=status.HTTP_200_OK)
def stop_impersonation(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke the current clinic support-access or user-impersonation session."""
    # Check if the current user is being impersonated
    # We need to get the impersonation session from the token
    import jwt
    from app.core.config import get_settings

    settings = get_settings()

    # Get the token from the request
    token = request.headers.get("authorization", "")
    if not token.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid token format")
    token = token[7:]

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        support_access_token = payload.get("support_access_session")
        if support_access_token:
            support_session = get_active_support_access(db, support_access_token, current_user.id)
            if not support_session:
                raise HTTPException(status_code=400, detail="Support access session not found or already stopped")
            clinic_id = support_session.target_clinic_id
            support_session_id = support_session.id
            stopped = stop_impersonation_session(db, support_access_token)
            if not stopped:
                raise HTTPException(status_code=400, detail="Support access session not found or already stopped")
            release_workstation_session(
                db,
                clinic_id,
                current_user.id,
                payload.get("workstation_session"),
            )
            db.commit()
            db.info["support_access_session_id"] = support_session_id
            request.state.support_access_session_id = support_session_id
            log_access(
                db,
                "STOP_SUPPORT_ACCESS",
                "Clinic",
                clinic_id,
                user_id=current_user.id,
                user_email=current_user.email,
                clinic_id=clinic_id,
                ip_address=request.client.host if request.client else None,
                details=f"Support access ended by {current_user.email} for clinic {clinic_id}",
            )
            return {"message": "Support access stopped", "mode": "support_access"}

        impersonation_session_token = payload.get("impersonation_session")

        if not impersonation_session_token:
            raise HTTPException(status_code=400, detail="Not currently impersonating")

        stopped = stop_impersonation_session(db, impersonation_session_token)
        if not stopped:
            raise HTTPException(status_code=400, detail="Impersonation session not found or already stopped")

        release_workstation_session(
            db,
            current_user.clinic_id,
            current_user.id,
            payload.get("workstation_session"),
        )
        db.commit()

        # Log the impersonation stop
        impersonator_id = payload.get("impersonated_by")
        log_access(
            db,
            "STOP_IMPERSONATION",
            "User",
            current_user.id,
            user_id=int(impersonator_id) if impersonator_id else None,
            clinic_id=current_user.clinic_id,
            ip_address=request.client.host if request.client else None,
            details=f"Impersonation stopped for {current_user.email}",
        )

        return {"message": "Impersonation stopped", "target_user_email": current_user.email}

    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


# ─── List active impersonations (superadmin) ────────────────────────────────

@router.get("/active-sessions", response_model=list[ImpersonationSessionOut])
def list_active_impersonations(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List active impersonation sessions. Superadmin only."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only superadmins can view impersonation sessions",
        )

    sessions = get_active_impersonations(db, limit=limit, offset=offset)
    return [
        ImpersonationSessionOut(
            id=s.id,
            impersonator_email=s.impersonator_email,
            target_user_email=s.target_user_email,
            target_clinic_id=s.target_clinic_id,
            reason=s.reason,
            is_active=s.is_active,
            started_at=s.started_at.isoformat(),
            ended_at=s.ended_at.isoformat() if s.ended_at else None,
            mode=s.mode,
            expires_at=s.expires_at.isoformat() if s.expires_at else None,
        )
        for s in sessions
    ]


# ─── Impersonation history (superadmin) ─────────────────────────────────────

@router.get("/history", response_model=list[ImpersonationSessionOut])
def list_impersonation_history(
    target_user_id: Optional[int] = Query(None, description="Filter by target user"),
    impersonator_id: Optional[int] = Query(None, description="Filter by impersonator"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get impersonation history. Superadmin only."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only superadmins can view impersonation history",
        )

    sessions = get_impersonation_history(
        db,
        target_user_id=target_user_id,
        impersonator_id=impersonator_id,
        limit=limit,
        offset=offset,
    )
    return [
        ImpersonationSessionOut(
            id=s.id,
            impersonator_email=s.impersonator_email,
            target_user_email=s.target_user_email,
            target_clinic_id=s.target_clinic_id,
            reason=s.reason,
            is_active=s.is_active,
            started_at=s.started_at.isoformat(),
            ended_at=s.ended_at.isoformat() if s.ended_at else None,
            mode=s.mode,
            expires_at=s.expires_at.isoformat() if s.expires_at else None,
        )
        for s in sessions
    ]


# ─── List users in a clinic (for impersonation target selection) ────────────

@router.get("/users")
def list_users_for_impersonation(
    clinic_id: Optional[int] = Query(None, description="Filter by clinic"),
    q: Optional[str] = Query(None, description="Search by name or email"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List users available for impersonation. Superadmin only."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only superadmins can list users for impersonation",
        )

    query = db.query(User).options(joinedload(User.memberships)).filter(User.is_active.is_(True))

    if clinic_id:
        query = query.join(ClinicMembership, ClinicMembership.user_id == User.id).filter(
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.status == "active",
        )

    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            (User.email.ilike(term)) | (User.full_name.ilike(term))
        )

    users = query.order_by(User.full_name.asc()).limit(200).all()

    result = []
    for user in users:
        memberships = [
            item for item in user.memberships
            if item.status == "active" and (clinic_id is None or item.clinic_id == clinic_id)
        ]
        if clinic_id is None and not memberships and user.is_superuser:
            memberships = [None]
        for membership in memberships:
            result.append({
                "id": user.id,
                "membership_id": membership.id if membership else None,
                "email": user.email,
                "full_name": user.full_name,
                "role": membership.role if membership else user.role,
                "clinic_id": membership.clinic_id if membership else None,
                "clinic_name": membership.clinic.name if membership else None,
                "is_active": user.is_active,
                "is_medical_professional": (
                    membership.is_medical_professional or membership.role in {"specialist", "medical_admin"}
                    if membership else False
                ),
            })
    return result
