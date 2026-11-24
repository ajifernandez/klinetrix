"""Database-backed workstation leases for concurrent clinic access."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.clinic import Clinic, ClinicWorkstationSession
from app.models.user import User

WORKSTATION_LEASE_MINUTES = 5
_DEVICE_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{16,128}$")


def _device_key(device_id: str) -> str:
    if not device_id or not _DEVICE_ID_PATTERN.fullmatch(device_id):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "WORKSTATION_ID_REQUIRED",
                "message": (
                    "No se pudo identificar este navegador. Recarga la página e inicia sesión de nuevo."
                ),
            },
        )
    secret = get_settings().SECRET_KEY.encode()
    return hmac.new(secret, device_id.encode(), hashlib.sha256).hexdigest()


def reserve_workstation_session(
    db: Session, user: User, device_id: str | None
) -> ClinicWorkstationSession | None:
    """Reserve or renew this browser profile's clinic workstation lease.

    Locking the clinic row serializes reservations for the same clinic in PostgreSQL,
    preventing concurrent logins from claiming the same final workstation.
    """
    if not user.clinic_id:
        return None

    clinic = (
        db.query(Clinic)
        .filter(Clinic.id == user.clinic_id)
        .with_for_update()
        .first()
    )
    if not clinic:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="La clínica ya no está disponible")

    now = datetime.utcnow()
    key = _device_key(device_id or "")
    db.query(ClinicWorkstationSession).filter(
        ClinicWorkstationSession.clinic_id == clinic.id,
        ClinicWorkstationSession.expires_at <= now,
    ).delete(synchronize_session=False)
    db.flush()

    limit = max(1, clinic.billable_workstations or 1)
    active_sessions = (
        db.query(ClinicWorkstationSession)
        .filter(
            ClinicWorkstationSession.clinic_id == clinic.id,
            ClinicWorkstationSession.expires_at > now,
        )
        .order_by(ClinicWorkstationSession.created_at.asc(), ClinicWorkstationSession.id.asc())
        .all()
    )
    for over_limit_session in active_sessions[limit:]:
        db.delete(over_limit_session)
    db.flush()

    session = (
        db.query(ClinicWorkstationSession)
        .filter(
            ClinicWorkstationSession.clinic_id == clinic.id,
            ClinicWorkstationSession.device_key == key,
        )
        .first()
    )
    if session:
        session.user_id = user.id
        session.last_seen_at = now
        session.expires_at = now + timedelta(minutes=WORKSTATION_LEASE_MINUTES)
        db.flush()
        return session

    active_count = (
        db.query(ClinicWorkstationSession)
        .filter(
            ClinicWorkstationSession.clinic_id == clinic.id,
            ClinicWorkstationSession.expires_at > now,
        )
        .count()
    )
    if active_count >= limit:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={
                "code": "WORKSTATION_LIMIT",
                "message": (
                    f"Todos los puestos están en uso ({active_count}/{limit}). "
                    "Cierra una sesión activa o espera a que caduque por inactividad."
                ),
            },
        )

    session = ClinicWorkstationSession(
        clinic_id=clinic.id,
        user_id=user.id,
        device_key=key,
        session_key=secrets.token_urlsafe(32),
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(minutes=WORKSTATION_LEASE_MINUTES),
    )
    db.add(session)
    db.flush()
    return session


def get_active_workstation_session(
    db: Session, clinic_id: int, user_id: int, session_key: str | None
) -> ClinicWorkstationSession | None:
    if not session_key:
        return None
    session = (
        db.query(ClinicWorkstationSession)
        .filter(
            ClinicWorkstationSession.session_key == session_key,
            ClinicWorkstationSession.clinic_id == clinic_id,
            ClinicWorkstationSession.user_id == user_id,
            ClinicWorkstationSession.expires_at > datetime.utcnow(),
        )
        .first()
    )
    if not session:
        return None

    limit = (
        db.query(Clinic.billable_workstations)
        .filter(Clinic.id == clinic_id)
        .scalar()
    )
    if limit is None:
        return None
    limit = max(1, limit)
    earlier_sessions = (
        db.query(ClinicWorkstationSession.id)
        .filter(
            ClinicWorkstationSession.clinic_id == clinic_id,
            ClinicWorkstationSession.expires_at > datetime.utcnow(),
            or_(
                ClinicWorkstationSession.created_at < session.created_at,
                and_(
                    ClinicWorkstationSession.created_at == session.created_at,
                    ClinicWorkstationSession.id < session.id,
                ),
            ),
        )
        .count()
    )
    return session if earlier_sessions < limit else None


def release_workstation_session(
    db: Session, clinic_id: int | None, user_id: int, session_key: str | None
) -> bool:
    if not clinic_id or not session_key:
        return False
    session = (
        db.query(ClinicWorkstationSession)
        .filter(
            ClinicWorkstationSession.session_key == session_key,
            ClinicWorkstationSession.clinic_id == clinic_id,
            ClinicWorkstationSession.user_id == user_id,
        )
        .first()
    )
    if not session:
        return False
    db.delete(session)
    return True