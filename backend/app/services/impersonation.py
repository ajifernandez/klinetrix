"""Impersonation service for superadmin account emulation."""
import secrets
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.impersonation import ImpersonationSession
from app.models.user import User
from app.models.clinic import Clinic
from app.models.membership import ClinicMembership
from app.core.user_context import AuthenticatedUser


def create_impersonation_session(
    db: Session,
    impersonator: User,
    target_user: User,
    reason: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    target_clinic_id: Optional[int] = None,
    mode: str = "impersonation",
    expires_at: Optional[datetime] = None,
) -> ImpersonationSession:
    """Create a new impersonation session and return a session token."""
    session_token = secrets.token_urlsafe(48)

    session = ImpersonationSession(
        impersonator_id=impersonator.id,
        impersonator_email=impersonator.email,
        target_user_id=target_user.id,
        target_user_email=target_user.email,
        target_clinic_id=(target_clinic_id if target_clinic_id is not None else target_user.clinic_id),
        session_token=session_token,
        mode=mode,
        expires_at=expires_at,
        is_active=True,
        reason=reason,
        ip_address=ip_address,
        user_agent=user_agent,
        started_at=datetime.utcnow(),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def stop_impersonation_session(db: Session, session_token: str) -> bool:
    """Stop an active impersonation session. Returns True if found and stopped."""
    session = (
        db.query(ImpersonationSession)
        .filter(
            ImpersonationSession.session_token == session_token,
            ImpersonationSession.is_active.is_(True),
        )
        .first()
    )
    if not session:
        return False
    session.is_active = False
    session.ended_at = datetime.utcnow()
    db.commit()
    return True


def get_active_session(
    db: Session, session_token: str, mode: Optional[str] = None
) -> Optional[ImpersonationSession]:
    """Get an active impersonation session by token."""
    query = db.query(ImpersonationSession).filter(
        ImpersonationSession.session_token == session_token,
        ImpersonationSession.is_active.is_(True),
    )
    if mode:
        query = query.filter(ImpersonationSession.mode == mode)
    return query.first()


def get_active_support_access(
    db: Session, session_token: str, user_id: int
) -> Optional[ImpersonationSession]:
    """Resolve an active support grant bound to the superadmin who created it."""
    session = (
        db.query(ImpersonationSession)
        .filter(
            ImpersonationSession.session_token == session_token,
            ImpersonationSession.mode == "support_access",
            ImpersonationSession.impersonator_id == user_id,
            ImpersonationSession.target_user_id == user_id,
            ImpersonationSession.is_active.is_(True),
        )
        .first()
    )
    if session and (not session.expires_at or session.expires_at <= datetime.utcnow()):
        session.is_active = False
        session.ended_at = datetime.utcnow()
        db.commit()
        return None
    return session


def stop_all_impersonations_for_user(db: Session, target_user_id: int) -> int:
    """Stop all active impersonations targeting a specific user. Returns count."""
    sessions = (
        db.query(ImpersonationSession)
        .filter(
            ImpersonationSession.target_user_id == target_user_id,
            ImpersonationSession.is_active.is_(True),
        )
        .all()
    )
    for session in sessions:
        session.is_active = False
        session.ended_at = datetime.utcnow()
    db.commit()
    return len(sessions)


def get_active_impersonations(
    db: Session,
    impersonator_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[ImpersonationSession]:
    """Get active impersonation sessions, optionally filtered by impersonator."""
    now = datetime.utcnow()
    query = db.query(ImpersonationSession).filter(
        ImpersonationSession.is_active.is_(True),
        (ImpersonationSession.expires_at.is_(None)) | (ImpersonationSession.expires_at > now),
    )
    if impersonator_id:
        query = query.filter(ImpersonationSession.impersonator_id == impersonator_id)
    return (
        query
        .order_by(ImpersonationSession.started_at.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )


def get_impersonation_history(
    db: Session,
    target_user_id: Optional[int] = None,
    impersonator_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[ImpersonationSession]:
    """Get impersonation history, optionally filtered by target or impersonator."""
    query = db.query(ImpersonationSession)
    if target_user_id:
        query = query.filter(ImpersonationSession.target_user_id == target_user_id)
    if impersonator_id:
        query = query.filter(ImpersonationSession.impersonator_id == impersonator_id)
    return (
        query
        .order_by(ImpersonationSession.started_at.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )


def find_clinic_admin(db: Session, clinic_id: int) -> Optional[User]:
    """Find a clinic-scoped admin context; fall back to any active member."""
    membership = (
        db.query(ClinicMembership)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.status == "active",
            User.is_active.is_(True),
            ClinicMembership.role.in_(["owner", "medical_admin"]),
        )
        .order_by(ClinicMembership.role != "owner", ClinicMembership.id)
        .first()
    )
    if not membership:
        membership = (
            db.query(ClinicMembership)
            .join(User, User.id == ClinicMembership.user_id)
            .filter(
                ClinicMembership.clinic_id == clinic_id,
                ClinicMembership.status == "active",
                User.is_active.is_(True),
            )
            .order_by(ClinicMembership.id)
            .first()
        )
    if not membership:
        return None
    return AuthenticatedUser(membership.user, membership, db.get(Clinic, clinic_id))


def list_clinics_for_impersonation(
    db: Session,
    search: Optional[str] = None,
) -> list[dict]:
    """List clinics with their admin info for impersonation selection."""
    query = db.query(Clinic).filter(Clinic.is_active.is_(True))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(Clinic.name.ilike(term))
    clinics = query.order_by(Clinic.name.asc()).all()

    result = []
    for clinic in clinics:
        admin = find_clinic_admin(db, clinic.id)
        result.append({
            "id": clinic.id,
            "name": clinic.name,
            "status": clinic.status,
            "plan_name": clinic.plan.name if clinic.plan else None,
            "admin_user": {
                "id": admin.id,
                "email": admin.email,
                "full_name": admin.full_name,
                "role": admin.role,
            } if admin else None,
            "user_count": db.query(ClinicMembership.id)
            .join(User, User.id == ClinicMembership.user_id)
            .filter(
                ClinicMembership.clinic_id == clinic.id,
                ClinicMembership.status == "active",
                User.is_active.is_(True),
            )
            .count(),
        })
    return result
