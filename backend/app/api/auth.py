import logging
import secrets
import string
import time
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
)
from app.core.config import get_settings
from app.core.permissions import ROLES, enabled_addons, home_for, perms_for
from app.db.session import get_db
from app.models.clinic import ClinicWorkstationSession
from app.models.user import User
from app.schemas.user import (
    MedicalProfessionalRegister,
    PasswordChange,
    PasswordReset,
    PasswordResetConfirm,
    TemporaryPasswordLogin,
)
from app.schemas.user import User as UserSchema
from app.schemas.user import (
    UserLogin,
    UserLoginResponse,
    UserMe,
)
from app.services.email import get_email_service
from app.services.workstation_sessions import (
    WORKSTATION_LEASE_MINUTES,
    get_active_workstation_session,
    release_workstation_session,
    reserve_workstation_session,
)

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

settings = get_settings()
TEMPORARY_PASSWORD_LENGTH = 12
RESET_TOKEN_EXPIRE_HOURS = 1

# Rate limiting para login — usa RedisStore (shared across replicas) con fallback a memoria.
LOGIN_MAX_PER_HOUR = 10
_LOGIN_FAIL_KEY_PREFIX = "login_fail:"
_logger = logging.getLogger(__name__)


def _login_rate_limit(ip: str) -> None:
    """Bloquear si la IP ha fallado LOGIN_MAX_PER_HOUR intentos en la última hora."""
    from app.services.redis_store import store

    key = f"{_LOGIN_FAIL_KEY_PREFIX}{ip}"
    count = store.get_counter(key)
    if count >= LOGIN_MAX_PER_HOUR:
        _logger.warning("Login rate limit exceeded for IP %s (%d failures/h)", ip, count)
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiados intentos de inicio de sesión. Inténtalo más tarde.",
        )


def _record_login_failure(ip: str) -> None:
    """Registrar un intento fallido de login para rate limiting."""
    from app.services.redis_store import store

    key = f"{_LOGIN_FAIL_KEY_PREFIX}{ip}"
    count = store.increment_with_expiry(key, ttl=3600)
    if count >= LOGIN_MAX_PER_HOUR - 2:
        _logger.warning("Suspicious login attempts from IP %s (%d/%d failures)", ip, count, LOGIN_MAX_PER_HOUR)


def generate_temporary_password(length=12):
    """Generate a secure temporary password"""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    password = "".join(secrets.choice(alphabet) for _ in range(length))
    return password


def generate_reset_token():
    """Generate a secure reset token"""
    return secrets.token_urlsafe(32)


def _token_data(user: User, workstation_session=None) -> dict:
    data = {"sub": str(user.id)}
    if workstation_session:
        data["workstation_session"] = workstation_session.session_key
    return data


def get_current_user(
    request: Request, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
):
    """Get current authenticated user from access token.

    If the token contains impersonation metadata, the target user is returned
    (not the impersonator). The impersonation info is attached to the request
    state for downstream middleware to use.
    """
    from jose import JWTError, jwt

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: int = payload.get("sub")
        token_type = payload.get("type", "access")
        if user_id is None:
            raise credentials_exception
        if token_type != "access":
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception

    workstation_session_key = payload.get("workstation_session")
    if user.clinic_id and not get_active_workstation_session(
        db, user.clinic_id, user.id, workstation_session_key
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "WORKSTATION_SESSION_EXPIRED",
                "message": "La sesión de este puesto ha caducado. Inicia sesión de nuevo.",
            },
            headers={"WWW-Authenticate": "Bearer"},
        )
    request.state.workstation_session_key = workstation_session_key

    return user


def get_impersonation_info(token: str):
    """Extract impersonation metadata from a JWT token.

    Returns a dict with impersonated_by and impersonation_session keys if present,
    or an empty dict otherwise.
    """
    from jose import JWTError, jwt

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        impersonated_by = payload.get("impersonated_by")
        impersonation_session = payload.get("impersonation_session")
        if impersonated_by:
            return {
                "impersonated_by": int(impersonated_by),
                "impersonation_session": impersonation_session,
            }
    except (JWTError, ValueError, TypeError):
        pass
    return {}


def get_current_user_from_refresh(token: str, db: Session):
    """Validate a refresh token and return the user with its workstation lease key."""
    from jose import JWTError, jwt

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: int = payload.get("sub")
        token_type = payload.get("type", "access")
        if user_id is None or token_type != "refresh":
            return None
    except JWTError:
        return None

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        return None
    return user, payload.get("workstation_session")


@router.post("/login", response_model=UserLoginResponse)
def login(user_credentials: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Login with email and password.

    Rate limited: LOGIN_MAX_PER_HOUR failed attempts per IP per hour.
    """
    ip = request.client.host if request.client else "unknown"
    _login_rate_limit(ip)

    user = db.query(User).filter(User.email == user_credentials.email).first()

    if not user or not verify_password(user_credentials.password, user.hashed_password):
        _record_login_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        _record_login_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user"
        )

    workstation_session = reserve_workstation_session(
        db, user, request.headers.get("x-workstation-id")
    )

    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data=_token_data(user, workstation_session), expires_delta=access_token_expires
    )
    refresh_token = create_refresh_token(data=_token_data(user, workstation_session))

    dashboard_url = home_for(user)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user,
        "requires_password_change": user.is_first_login,
        "dashboard_url": dashboard_url,
    }


@router.post("/login-temporary", response_model=UserLoginResponse)
def login_with_temporary_password(
    credentials: TemporaryPasswordLogin, request: Request, db: Session = Depends(get_db)
):
    """Login with temporary password (first login).

    Rate limited: same limit as /login.
    """
    ip = request.client.host if request.client else "unknown"
    _login_rate_limit(ip)

    user = db.query(User).filter(User.email == credentials.email).first()

    if not user:
        _record_login_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Email not found"
        )

    # Check temporary password
    if not user.temporary_password or not user.temporary_password_expires:
        _record_login_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No temporary password set"
        )

    if datetime.utcnow() > user.temporary_password_expires:
        _record_login_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Temporary password expired"
        )

    if not verify_password(credentials.temporary_password, user.temporary_password):
        _record_login_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid temporary password",
        )

    workstation_session = reserve_workstation_session(
        db, user, request.headers.get("x-workstation-id")
    )
    db.commit()
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data=_token_data(user, workstation_session), expires_delta=access_token_expires
    )
    refresh_token = create_refresh_token(data=_token_data(user, workstation_session))

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": user,
        "requires_password_change": True,
    }


@router.post("/change-password")
def change_password(
    password_data: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change password (for first login or regular password change)"""
    # Verify current password (unless it's first login with temporary password)
    if not current_user.is_first_login:
        if not verify_password(
            password_data.current_password, current_user.hashed_password
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect",
            )

    # Hash new password
    new_hashed_password = get_password_hash(password_data.new_password)

    # Update user
    current_user.hashed_password = new_hashed_password
    current_user.is_first_login = False
    current_user.temporary_password = None
    current_user.temporary_password_expires = None
    current_user.updated_at = datetime.utcnow()

    db.commit()

    return {"message": "Password changed successfully"}


@router.post("/reset-password")
def reset_password(request: PasswordReset, db: Session = Depends(get_db)):
    """Request password reset"""
    user = db.query(User).filter(User.email == request.email).first()

    if not user:
        # Don't reveal that email doesn't exist
        return {"message": "If email exists, reset instructions have been sent"}

    # Generate reset token
    reset_token = generate_reset_token()
    expires = datetime.utcnow() + timedelta(hours=RESET_TOKEN_EXPIRE_HOURS)

    user.password_reset_token = reset_token
    user.password_reset_expires = expires
    user.updated_at = datetime.utcnow()

    db.commit()

    # Send email with reset link
    email_service = get_email_service()
    if hasattr(email_service, "send_password_reset_email"):
        email_service.send_password_reset_email(user.email, user.full_name, reset_token)
    else:
        # Development mode - log the reset token
        print(f"Password reset token for {user.email}: {reset_token}")

    return {"message": "Password reset instructions sent"}


@router.post("/reset-password-confirm")
def reset_password_confirm(
    reset_data: PasswordResetConfirm, db: Session = Depends(get_db)
):
    """Confirm password reset with token"""
    user = db.query(User).filter(User.password_reset_token == reset_data.token).first()

    if not user or not user.password_reset_expires:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset token"
        )

    if datetime.utcnow() > user.password_reset_expires:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token expired"
        )

    # Update password
    user.hashed_password = get_password_hash(reset_data.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    user.is_first_login = False  # Reset first login flag
    user.updated_at = datetime.utcnow()

    db.commit()

    return {"message": "Password reset successfully"}


@router.post("/register-medical-professional")
def register_medical_professional(
    registration_data: MedicalProfessionalRegister,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Register a new medical professional (private registration)"""
    if not current_user.is_superuser:
        role = getattr(current_user, "role", None)
        if role not in {"owner", "medical_admin"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized",
            )

    # TODO: Validate registration_token

    # Check if user already exists
    existing_user = db.query(User).filter(User.email == registration_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered"
        )

    if registration_data.role not in ROLES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")
    if registration_data.role == "owner" and not (
        current_user.is_superuser or current_user.role == "owner"
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only an owner can create owners")

    from app.services.billing import free_plan_cap_error

    cap = free_plan_cap_error(db, current_user.clinic_id, registration_data.role, registration_data.role == "specialist")
    if cap:
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=cap)

    # Check if license number already exists
    if registration_data.license_number:
        existing_license = (
            db.query(User)
            .filter(User.license_number == registration_data.license_number)
            .first()
        )
        if existing_license:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="License number already registered",
            )

    # Generate temporary password
    temp_password = generate_temporary_password()
    temp_password_hash = get_password_hash(temp_password)
    temp_password_expires = datetime.utcnow() + timedelta(hours=24)

    # Create user
    user = User(
        email=registration_data.email,
        full_name=registration_data.full_name,
        license_number=registration_data.license_number or None,
        specialty=registration_data.specialty,
        role=registration_data.role,
        clinic_id=current_user.clinic_id,
        is_medical_professional=registration_data.role == "specialist",
        hashed_password=temp_password_hash,  # Will be replaced on first login
        temporary_password=temp_password_hash,
        temporary_password_expires=temp_password_expires,
        is_first_login=True,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    # Send email with temporary password
    email_service = get_email_service()
    if hasattr(email_service, "send_temporary_password_email"):
        email_service.send_temporary_password_email(
            user.email, user.full_name, temp_password
        )
    else:
        # Development mode - print the temporary password
        print(f"Temporary password for {user.email}: {temp_password}")

    # TODO: Send welcome email after password change
    return {
        "message": "Medical professional registered successfully",
        "user_id": user.id,
        "temporary_password": temp_password,  # shown once to the creating admin
    }


@router.post("/refresh")
def refresh_access_token(request: UserLogin, db: Session = Depends(get_db)):
    """Refresh access token using a refresh token."""
    # We reuse the UserLogin schema but treat password as the refresh token
    refresh_token_str = request.password
    refreshed = get_current_user_from_refresh(refresh_token_str, db)
    if not refreshed:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    user, workstation_session_key = refreshed
    workstation_session = None
    if user.clinic_id:
        workstation_session = get_active_workstation_session(
            db, user.clinic_id, user.id, workstation_session_key
        )
        if not workstation_session:
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                detail="La sesión de puesto ha caducado. Inicia sesión de nuevo.",
            )
        workstation_session.last_seen_at = datetime.utcnow()
        workstation_session.expires_at = datetime.utcnow() + timedelta(minutes=WORKSTATION_LEASE_MINUTES)
        db.commit()

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data=_token_data(user, workstation_session), expires_delta=access_token_expires
    )
    new_refresh_token = create_refresh_token(data=_token_data(user, workstation_session))

    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserMe)
def get_current_user_info(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Current user + permissions + clinic branding + enabled add-ons."""
    clinic = current_user.clinic
    billing = None
    access_mode = None
    if clinic and "settings.manage" in perms_for(current_user):
        # only the owner sees (and is nagged about) the platform billing state
        from app.services.gateway import is_live
        from app.services.saas_billing import billing_access_mode, get_billing

        b = get_billing(db, clinic.id)
        access_mode = billing_access_mode(clinic)
        billing = {
            "has_card": bool(b.payment_method_id), "card_last4": b.card_last4, "status": clinic.status,
            "trial_ends_at": clinic.trial_ends_at.isoformat() if clinic.trial_ends_at else None,
            "access_mode": access_mode,
            "read_only_until": clinic.read_only_until.isoformat() if clinic.read_only_until else None,
            "gateway_live": is_live(),
            "is_free": bool(clinic.plan and clinic.plan.is_free),
            "suspension_reason": clinic.suspension_reason if clinic.status == "suspended" else None,
        }
    return {
        "billing": billing,
        **UserSchema.model_validate(current_user).model_dump(),
        "permissions": sorted(perms_for(current_user)),
        "addons": enabled_addons(db, current_user.clinic_id),
        "home": home_for(current_user),
        "clinic": {
            "id": clinic.id,
            "name": clinic.name,
            "logo_url": clinic.logo_url,
            "primary_color": clinic.primary_color,
            "status": clinic.status,
            "plan_name": clinic.plan.name if clinic.plan else None,
            "access_mode": access_mode or _clinic_access_mode(clinic),
            "read_only_until": clinic.read_only_until,
        } if clinic else None,
    }


def _clinic_access_mode(clinic) -> str:
    from app.services.saas_billing import billing_access_mode

    return billing_access_mode(clinic)


def _require_workstation_manager(user: User) -> None:
    if not user.clinic_id or user.role not in {"owner", "medical_admin"}:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para gestionar los puestos",
        )


@router.post("/workstations/heartbeat")
def workstation_heartbeat(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session_key = getattr(request.state, "workstation_session_key", None)
    if not current_user.clinic_id or not session_key:
        return {"active": False}
    session = get_active_workstation_session(
        db, current_user.clinic_id, current_user.id, session_key
    )
    if not session:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="La sesión de puesto ha caducado")
    now = datetime.utcnow()
    session.last_seen_at = now
    session.expires_at = now + timedelta(minutes=WORKSTATION_LEASE_MINUTES)
    db.commit()
    return {"active": True, "expires_at": session.expires_at.isoformat()}


@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    released = release_workstation_session(
        db,
        current_user.clinic_id,
        current_user.id,
        getattr(request.state, "workstation_session_key", None),
    )
    db.commit()
    return {"released": released}


@router.get("/workstations")
def list_workstation_sessions(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_workstation_manager(current_user)
    clinic = current_user.clinic
    now = datetime.utcnow()
    sessions = (
        db.query(ClinicWorkstationSession)
        .filter(
            ClinicWorkstationSession.clinic_id == current_user.clinic_id,
            ClinicWorkstationSession.expires_at > now,
        )
        .order_by(ClinicWorkstationSession.created_at.asc(), ClinicWorkstationSession.id.asc())
        .all()
    )
    current_key = getattr(request.state, "workstation_session_key", None)
    limit = max(1, clinic.billable_workstations or 1)
    return {
        "limit": limit,
        "active_count": len(sessions),
        "sessions": [
            {
                "id": session.id,
                "user_name": session.user.full_name,
                "user_email": session.user.email,
                "last_seen_at": session.last_seen_at.isoformat(),
                "expires_at": session.expires_at.isoformat(),
                "is_current": session.session_key == current_key,
                "over_limit": index >= limit,
            }
            for index, session in enumerate(sessions)
        ],
    }


@router.delete("/workstations/{workstation_id}")
def revoke_workstation_session(
    workstation_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_workstation_manager(current_user)
    session = (
        db.query(ClinicWorkstationSession)
        .filter(
            ClinicWorkstationSession.id == workstation_id,
            ClinicWorkstationSession.clinic_id == current_user.clinic_id,
            ClinicWorkstationSession.expires_at > datetime.utcnow(),
        )
        .first()
    )
    if not session:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Sesión de puesto no encontrada")

    from app.services.audit import log_access

    db.delete(session)
    log_access(
        db,
        action="REVOKE_WORKSTATION_SESSION",
        resource_type="ClinicWorkstationSession",
        resource_id=workstation_id,
        user_id=current_user.id,
        user_email=current_user.email,
        clinic_id=current_user.clinic_id,
        request=request,
        details=f"Puesto de {session.user.email} cerrado por un administrador de la clínica",
    )
    return {"revoked": True}
