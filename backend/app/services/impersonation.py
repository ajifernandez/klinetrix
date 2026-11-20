"""Impersonation service for superadmin account emulation."""
import secrets
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.impersonation import ImpersonationSession
from app.models.user import User
from app.models.clinic import Clinic


def create_impersonation_session(
    db: Session,
    impersonator: User,
    target_user: User,
    reason: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> ImpersonationSession:
    """Create a new impersonation session and return a session token."""
    session_token = secrets.token_urlsafe(48)

    session = ImpersonationSession(
        impersonator_id=impersonator.id,
        impersonator_email=impersonator.email,
        target_user_id=target_user.id,
        target_user_email=target_user.email,
        target_clinic_id=target_user.clinic_id,
        session_token=session_token,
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


def get_active_session(db: Session, session_token: str) -> Optional[ImpersonationSession]:
    """Get an active impersonation session by token."""
    return (
        db.query(ImpersonationSession)
        .filter(
            ImpersonationSession.session_token == session_token,
            ImpersonationSession.is_active.is_(True),
        )
        .first()
    )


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
    query = db.query(ImpersonationSession).filter(
        ImpersonationSession.is_active.is_(True)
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
    """Find the owner or medical_admin for a clinic. Falls back to the first active user."""
    # Prefer owner, then medical_admin
    admin = (
        db.query(User)
        .filter(
            User.clinic_id == clinic_id,
            User.is_active.is_(True),
            User.role.in_(["owner", "medical_admin"]),
        )
        .order_by(User.role == "owner")
        .first()
    )
    if admin:
        return admin
    # Fallback: first active user in the clinic
    return (
        db.query(User)
        .filter(User.clinic_id == clinic_id, User.is_active.is_(True))
        .first()
    )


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
            "user_count": db.query(User).filter(
                User.clinic_id == clinic.id, User.is_active.is_(True)
            ).count(),
        })
    return result
