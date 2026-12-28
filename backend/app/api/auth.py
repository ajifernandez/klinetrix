import logging
import re
import secrets
import string
import time
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import func
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr, Field
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decrypt_data,
    encrypt_data,
    get_password_hash,
    verify_password,
)
from app.core.config import get_settings
from app.core.permissions import ROLES, enabled_addons, home_for, perms_for
from app.db.session import get_db
from app.features.identity.dependencies import (
    AuthenticatedUser,
    _token_data,
    _user_context,
    get_current_user,
    get_current_user_from_refresh,
    get_active_workstation_session,
    get_impersonation_info,
    oauth2_scheme,
)
from app.features.identity.memberships import active_memberships
from app.models.clinic import ClinicWorkstationSession
from app.models.clinic import Clinic
from app.models.membership import ClinicMembership
from app.models.oauth import OAuthIdentity
from app.models.user import User, Patient
from app.schemas.user import (
    MedicalProfessionalRegister,
    PasswordChange,
    PasswordReset,
    PasswordResetConfirm,
    TemporaryPasswordLogin,
    UserPreferences,
    UserPreferencesUpdate,
)
from app.schemas.user import User as UserSchema
from app.schemas.user import (
    UserLogin,
    UserLoginResponse,
    UserMe,
)
from app.services.email import get_email_service
from app.services.email_verification import (
    EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS,
    generate_email_verification_token,
    hash_email_verification_token,
    send_email_verification_email,
)
from app.services.audit import log_access
from app.services.google_oauth import (
    GoogleOAuthError,
    consume_login_ticket,
    create_google_authorization_url,
    create_login_ticket,
    consume_oauth_state,
    exchange_code_for_google_profile,
    google_oauth_enabled,
)
from app.services.redis_store import store
from app.services.workstation_sessions import (
    WORKSTATION_LEASE_MINUTES,
    release_workstation_session,
    reserve_workstation_session,
)

router = APIRouter()

_DUMMY_TEMPORARY_PASSWORD_HASH = get_password_hash("unused-temporary-password-hash")
settings = get_settings()
TEMPORARY_PASSWORD_LENGTH = 12
RESET_TOKEN_EXPIRE_HOURS = 1


class GoogleLoginStart(BaseModel):
    workstation_id: str | None = Field(default=None, max_length=128)


class GoogleTicketRequest(BaseModel):
    ticket: str = Field(min_length=32, max_length=128)


class EmailVerificationConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=128)


class EmailVerificationResend(BaseModel):
    email: EmailStr


def _oauth_return_path(state_data: dict) -> str:
    flow = state_data.get("flow")
    if state_data.get("purpose") == "link":
        candidate = state_data.get("return_to")
        if candidate in {"/account/security", "/portal/security"}:
            return candidate
    return "/portal" if flow == "patient" else "/login"


def _oauth_redirect(path: str, **params) -> RedirectResponse:
    parsed = urlsplit(path if path.startswith("/") and not path.startswith("//") else "/login")
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query.update({key: value for key, value in params.items() if value is not None})
    relative_url = urlunsplit(("", "", parsed.path, urlencode(query), ""))
    return RedirectResponse(f"{settings.PUBLIC_APP_URL}{relative_url}", status_code=303)


def _oauth_failure(state_data: dict | None, code: str) -> RedirectResponse:
    path = _oauth_return_path(state_data or {})
    return _oauth_redirect(path, oauth_error=code)


def _link_google_identity(
    db: Session,
    profile: dict,
    *,
    user_id: int | None = None,
    patient_email_hash: str | None = None,
    request: Request | None = None,
) -> OAuthIdentity:
    subject_owner_query = db.query(OAuthIdentity).filter_by(
        provider="google", subject=profile["subject"]
    )
    if user_id is not None:
        subject_owner_query = subject_owner_query.filter(OAuthIdentity.user_id == user_id)
    else:
        subject_owner_query = subject_owner_query.filter(
            OAuthIdentity.patient_email_hash == patient_email_hash
        )
    same_subject = subject_owner_query.first()
    if same_subject:
        same_subject.provider_email = profile["email"]
        db.commit()
        return same_subject

    other_identity_type = db.query(OAuthIdentity).filter(
        OAuthIdentity.provider == "google",
        OAuthIdentity.subject == profile["subject"],
        OAuthIdentity.user_id.is_not(None) if user_id is not None else OAuthIdentity.patient_email_hash.is_not(None),
    ).first()
    if other_identity_type:
        raise GoogleOAuthError("google_identity_already_linked")

    owner_query = db.query(OAuthIdentity).filter(OAuthIdentity.provider == "google")
    if user_id is not None:
        owner_query = owner_query.filter(OAuthIdentity.user_id == user_id)
    else:
        owner_query = owner_query.filter(OAuthIdentity.patient_email_hash == patient_email_hash)
    if owner_query.first():
        raise GoogleOAuthError("google_identity_already_linked")

    identity = OAuthIdentity(
        provider="google",
        subject=profile["subject"],
        provider_email=profile["email"],
        user_id=user_id,
        patient_email_hash=patient_email_hash,
        linked_at=datetime.utcnow(),
    )
    db.add(identity)
    db.flush()
    if user_id is not None:
        user = db.query(User).filter(User.id == user_id).first()
        log_access(
            db,
            action="oauth_identity_linked",
            resource_type="oauth_identity",
            resource_id=identity.id,
            user_id=user_id,
            user_email=user.email if user else None,
            clinic_id=user.clinic_id if user else None,
            details="provider=google",
            request=request,
        )
    else:
        from app.api.portal import _eligible_patients

        for patient in _eligible_patients(db, patient_email_hash):
            log_access(
                db,
                action="oauth_identity_linked",
                resource_type="oauth_identity",
                resource_id=identity.id,
                patient_id=patient.id,
                clinic_id=patient.clinic_id,
                details="provider=google",
                request=request,
            )
    return identity


def _google_link_ticket_profile(profile: dict) -> dict:
    return {
        "subject": profile["subject"],
        "email_ciphertext": encrypt_data(profile["email"]),
    }


def _google_profile_from_ticket(ticket_data: dict) -> dict:
    try:
        return {
            "subject": ticket_data["profile"]["subject"],
            "email": decrypt_data(ticket_data["profile"]["email_ciphertext"]),
        }
    except (KeyError, TypeError, ValueError) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="oauth_ticket_invalid") from error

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

    if not user.email_verified:
        _record_login_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not verified. Request a verification link.",
        )

    context_user = _user_context(db, user, allow_fallback=True)
    workstation_session = reserve_workstation_session(
        db, context_user, request.headers.get("x-workstation-id")
    )

    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data=_token_data(context_user, workstation_session), expires_delta=access_token_expires
    )
    refresh_token = create_refresh_token(data=_token_data(context_user, workstation_session))

    dashboard_url = home_for(context_user)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": context_user,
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

    def reject_login() -> None:
        _record_login_failure(ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or temporary password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    has_temporary_password = bool(user and user.temporary_password)
    candidate_hash = (
        user.temporary_password
        if has_temporary_password
        else _DUMMY_TEMPORARY_PASSWORD_HASH
    )
    password_matches = verify_password(credentials.temporary_password, candidate_hash)
    if (
        not user
        or not user.is_active
        or not user.email_verified
        or not has_temporary_password
        or not user.temporary_password_expires
        or datetime.utcnow() > user.temporary_password_expires
        or not password_matches
    ):
        reject_login()

    context_user = _user_context(db, user, allow_fallback=True)
    workstation_session = reserve_workstation_session(
        db, context_user, request.headers.get("x-workstation-id")
    )
    db.commit()
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data=_token_data(context_user, workstation_session), expires_delta=access_token_expires
    )
    refresh_token = create_refresh_token(data=_token_data(context_user, workstation_session))

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": context_user,
        "requires_password_change": True,
        "dashboard_url": home_for(context_user),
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


def hash_reset_token(token: str) -> str:
    import hashlib

    return hashlib.sha256(token.encode()).hexdigest()


def _send_verification_welcome_email(user_id: int, email: str, name: str, clinic_name: str, language: str) -> None:
    try:
        service = get_email_service()
        if hasattr(service, "send_welcome_email"):
            service.send_welcome_email(email, name, clinic_name, language=language)
    except Exception:
        _logger.exception("Welcome email failed for verified user %s", user_id)


EMAIL_VERIFICATION_REQUESTS_PER_IP_HOUR = 10
EMAIL_VERIFICATION_REQUESTS_PER_EMAIL_HOUR = 3
EMAIL_VERIFICATION_RESPONSE = {
    "message": "If the account exists and needs verification, instructions have been sent."
}


@router.post("/verify-email")
def verify_email(
    verification: EmailVerificationConfirm,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    token_hash = hash_email_verification_token(verification.token)
    now = datetime.utcnow()
    user = db.query(User).filter(
        User.email_verification_token == token_hash,
        User.email_verified.is_(False),
        User.email_verification_expires > now,
    ).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification link")

    user_id, email, name, language = user.id, user.email, user.full_name, user.preferred_language
    clinic_name = user.clinic.name if user.clinic else ""
    updated = db.query(User).filter(
        User.id == user_id,
        User.email_verification_token == token_hash,
        User.email_verified.is_(False),
        User.email_verification_expires > now,
    ).update(
        {
            User.email_verified: True,
            User.email_verification_token: None,
            User.email_verification_expires: None,
        },
        synchronize_session=False,
    )
    if updated != 1:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification link")
    db.commit()
    background.add_task(_send_verification_welcome_email, user_id, email, name, clinic_name, language)
    return {"message": "Email verified successfully"}


@router.post("/verify-email/resend")
def resend_email_verification(
    request: EmailVerificationResend,
    http: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    ip = http.client.host if http.client else "unknown"
    if store.increment_with_expiry(f"emailverify_ip:{ip}", ttl=3600) > EMAIL_VERIFICATION_REQUESTS_PER_IP_HOUR:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests. Try again later.")

    email = str(request.email).strip().lower()
    if store.increment_with_expiry(f"emailverify_email:{email}", ttl=3600) > EMAIL_VERIFICATION_REQUESTS_PER_EMAIL_HOUR:
        return EMAIL_VERIFICATION_RESPONSE

    user = db.query(User).filter(func.lower(User.email) == email, User.email_verified.is_(False)).first()
    if not user:
        return EMAIL_VERIFICATION_RESPONSE

    token = generate_email_verification_token()
    user.email_verification_token = hash_email_verification_token(token)
    user.email_verification_expires = datetime.utcnow() + timedelta(hours=EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS)
    db.commit()
    background.add_task(
        send_email_verification_email,
        user.id,
        user.email,
        user.full_name,
        token,
        user.preferred_language,
    )
    return EMAIL_VERIFICATION_RESPONSE


RESET_REQUESTS_PER_IP_HOUR = 10
RESET_REQUESTS_PER_EMAIL_HOUR = 3
def _send_reset_email(user_id: int, email: str, name: str, token: str, language: str = "es") -> None:
    try:
        svc = get_email_service()
        if hasattr(svc, "send_password_reset_email"):
            svc.send_password_reset_email(email, name, token, language=language)
        else:
            _logger.warning("Email service cannot send password reset emails; reset for user %s not delivered", user_id)
    except Exception:
        _logger.exception("Password reset email failed for user %s", user_id)


RESET_RESPONSE = {"message": "If the email exists, reset instructions have been sent"}


@router.post("/reset-password")
def reset_password(request: PasswordReset, http: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    """Request password reset. Same response whether or not the email exists."""
    from app.services.redis_store import store

    ip = http.client.host if http.client else "unknown"
    if store.increment_with_expiry(f"pwreset_ip:{ip}", ttl=3600) > RESET_REQUESTS_PER_IP_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests. Try again later.")
    email = request.email.strip().lower()
    # Per-email cap answers identically (no 429) so it cannot be used to probe accounts.
    if store.increment_with_expiry(f"pwreset_email:{email}", ttl=3600) > RESET_REQUESTS_PER_EMAIL_HOUR:
        return RESET_RESPONSE

    user = db.query(User).filter(User.email == request.email).first()
    if not user:
        return RESET_RESPONSE

    reset_token = generate_reset_token()
    user.password_reset_token = hash_reset_token(reset_token)  # only the hash is stored; the raw token goes by email
    user.password_reset_expires = datetime.utcnow() + timedelta(hours=RESET_TOKEN_EXPIRE_HOURS)
    user.updated_at = datetime.utcnow()
    db.commit()

    # Sent after the response so an existing account is not distinguishable by latency.
    background.add_task(
        _send_reset_email,
        user.id,
        user.email,
        user.full_name,
        reset_token,
        user.preferred_language,
    )

    return RESET_RESPONSE


@router.post("/reset-password-confirm")
def reset_password_confirm(
    reset_data: PasswordResetConfirm, db: Session = Depends(get_db)
):
    """Confirm password reset with token"""
    user = db.query(User).filter(User.password_reset_token == hash_reset_token(reset_data.token)).first()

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

    clinic_roles = {"owner", "medical_admin", "administration", "reception", "specialist"}
    if registration_data.role not in clinic_roles:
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
            user.email, user.full_name, temp_password, language=user.preferred_language
        )
    else:
        _logger.warning("Email service cannot send temporary passwords; password for user %s not delivered", user.id)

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


@router.get("/clinics")
def get_my_clinics(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    memberships = active_memberships(db, current_user.id)
    return [
        {
            "membership_id": membership.id,
            "clinic_id": membership.clinic_id,
            "clinic_name": membership.clinic.name,
            "role": membership.role,
            "is_current": membership.id == current_user.membership_id,
        }
        for membership in memberships
    ]


@router.post("/active-clinic")
def change_active_clinic(
    payload: dict,
    request: Request,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change tenant by exchanging the JWT for a verified membership context."""
    try:
        target_membership_id = int(payload.get("membership_id"))
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="membership_id is required")

    target_membership = (
        db.query(ClinicMembership)
        .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
        .filter(
            ClinicMembership.id == target_membership_id,
            ClinicMembership.user_id == current_user.id,
            ClinicMembership.status == "active",
            Clinic.is_active.is_(True),
            Clinic.status != "suspended",
        )
        .first()
    )
    if not target_membership:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="No tienes una membresía activa en esa clínica")

    target_clinic = target_membership.clinic
    workstation_session = reserve_workstation_session(
        db, AuthenticatedUser(current_user._identity, target_membership, target_clinic),
        request.headers.get("x-workstation-id"),
    )
    old_session_key = getattr(request.state, "workstation_session_key", None)
    if current_user.clinic_id and current_user.clinic_id != target_clinic.id:
        release_workstation_session(db, current_user.clinic_id, current_user.id, old_session_key)
    db.commit()

    context_user = AuthenticatedUser(current_user._identity, target_membership, target_clinic)
    access_token = create_access_token(
        data=_token_data(context_user, workstation_session),
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    refresh_token = create_refresh_token(data=_token_data(context_user, workstation_session))
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "membership_id": target_membership.id,
        "clinic_id": target_clinic.id,
        "clinic_name": target_clinic.name,
        "dashboard_url": home_for(context_user),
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
        "membership_id": current_user.membership_id,
        "memberships": [] if current_user.support_access else [
            {
                "membership_id": membership.id,
                "clinic_id": membership.clinic_id,
                "clinic_name": membership.clinic.name,
                "role": membership.role,
                "is_current": membership.id == current_user.membership_id,
            }
            for membership in active_memberships(db, current_user.id)
        ],
        "support_access": current_user.support_access,
        "clinic": {
            "id": clinic.id,
            "name": clinic.name,
            "logo_url": clinic.logo_url,
            "primary_color": clinic.primary_color,
            "status": clinic.status,
            "plan_name": clinic.plan.name if clinic.plan else None,
            "access_mode": access_mode or _clinic_access_mode(clinic),
            "read_only_until": clinic.read_only_until,
            "clinic_type": clinic.clinic_type or "general_medicine",
            "clinic_specialties": clinic.clinic_specialties or [],
            "enabled_modules": clinic.enabled_modules or [],
        } if clinic else None,
    }


@router.patch("/me/preferences", response_model=UserPreferences)
def update_current_user_preferences(
    preferences: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.preferred_language = preferences.preferred_language
    current_user.updated_at = datetime.utcnow()
    db.commit()
    return {"preferred_language": current_user.preferred_language}


@router.get("/google/config")
def google_login_config():
    return {"enabled": google_oauth_enabled()}


@router.post("/google/login/start")
def start_google_login(body: GoogleLoginStart):
    if body.workstation_id and not re.fullmatch(r"[A-Za-z0-9._:-]{16,128}", body.workstation_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid workstation ID")
    try:
        authorization_url, oauth_state = create_google_authorization_url(
            flow="staff",
            purpose="login",
            workstation_id=body.workstation_id,
            return_to="/login",
        )
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.code)
    return {"authorization_url": authorization_url, "state": oauth_state}


@router.post("/google/link/start")
def start_google_link(current_user=Depends(get_current_user)):
    try:
        authorization_url, oauth_state = create_google_authorization_url(
            flow="staff",
            purpose="link",
            user_id=current_user.id,
            return_to="/account/security",
        )
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.code)
    return {"authorization_url": authorization_url, "state": oauth_state}


@router.get("/google/identity")
def google_identity(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    identity = db.query(OAuthIdentity).filter_by(
        provider="google", user_id=current_user.id
    ).first()
    return {
        "linked": identity is not None,
        "provider": identity.provider if identity else None,
        "email": identity.provider_email if identity else None,
        "linked_at": identity.linked_at.isoformat() if identity else None,
    }


@router.delete("/google/identity")
def unlink_google_identity(request: Request, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    identity = db.query(OAuthIdentity).filter_by(
        provider="google", user_id=current_user.id
    ).first()
    if identity:
        identity_id = identity.id
        db.delete(identity)
        db.flush()
        log_access(
            db,
            action="oauth_identity_unlinked",
            resource_type="oauth_identity",
            resource_id=identity_id,
            user_id=current_user.id,
            user_email=current_user.email,
            clinic_id=current_user.clinic_id,
            details="provider=google",
            request=request,
        )
    return {"linked": False}


@router.get("/google/callback")
async def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    if not state:
        return _oauth_redirect("/login", oauth_error="invalid_state")
    try:
        state_data = consume_oauth_state(state)
    except GoogleOAuthError as oauth_error:
        return _oauth_redirect("/login", oauth_error=oauth_error.code)
    if not state_data:
        return _oauth_redirect("/login", oauth_error="invalid_state")
    if error or not code:
        return _oauth_failure(state_data, "cancelled" if error == "access_denied" else "provider_error")

    try:
        profile = await exchange_code_for_google_profile(code, state_data["code_verifier"])
    except (GoogleOAuthError, KeyError):
        return _oauth_failure(state_data, "provider_error")

    flow = state_data.get("flow")
    purpose = state_data.get("purpose")
    if purpose == "link" and flow == "staff":
        user = db.query(User).filter(
            User.id == state_data.get("user_id"), User.is_active.is_(True)
        ).first()
        if not user:
            return _oauth_failure(state_data, "account_unavailable")
        try:
            _user_context(db, user, allow_fallback=True)
        except GoogleOAuthError as oauth_error:
            return _oauth_failure(state_data, oauth_error.code)
        try:
            ticket = create_login_ticket({
                "flow": "staff_link",
                "user_id": user.id,
                "profile": _google_link_ticket_profile(profile),
                "return_to": _oauth_return_path(state_data),
            })
        except GoogleOAuthError as oauth_error:
            return _oauth_failure(state_data, oauth_error.code)
        return _oauth_redirect("/oauth/callback", flow="staff_link", ticket=ticket, state=state)

    if purpose == "link" and flow == "patient":
        email_hash = state_data.get("patient_email_hash")
        from app.api.portal import _eligible_patients

        patients = _eligible_patients(db, email_hash) if isinstance(email_hash, str) else []
        if not patients:
            return _oauth_failure(state_data, "account_unavailable")
        try:
            ticket = create_login_ticket({
                "flow": "patient_link",
                "patient_email_hash": email_hash,
                "profile": _google_link_ticket_profile(profile),
                "return_to": _oauth_return_path(state_data),
            })
        except GoogleOAuthError as oauth_error:
            return _oauth_failure(state_data, oauth_error.code)
        return _oauth_redirect("/oauth/callback", flow="patient_link", ticket=ticket, state=state)

    if purpose != "login":
        return _oauth_failure(state_data, "invalid_state")

    identity_query = db.query(OAuthIdentity).filter_by(
        provider="google", subject=profile["subject"]
    )
    if flow == "staff":
        identity_query = identity_query.filter(OAuthIdentity.user_id.is_not(None))
    elif flow == "patient":
        identity_query = identity_query.filter(OAuthIdentity.patient_email_hash.is_not(None))
    else:
        return _oauth_failure(state_data, "invalid_state")
    identity = identity_query.first()
    if not identity:
        return _oauth_failure(state_data, "not_linked")

    if flow == "staff" and identity.user_id:
        user = db.query(User).filter(
            User.id == identity.user_id, User.is_active.is_(True)
        ).first()
        if not user:
            return _oauth_failure(state_data, "account_unavailable")
        try:
            ticket = create_login_ticket({
                "flow": "staff_login",
                "identity_id": identity.id,
                "user_id": user.id,
                "workstation_id": state_data.get("workstation_id"),
            })
        except GoogleOAuthError as oauth_error:
            return _oauth_failure(state_data, oauth_error.code)
        return _oauth_redirect("/oauth/callback", flow="staff_login", ticket=ticket, state=state)

    if flow == "patient" and identity.patient_email_hash:
        from app.api.portal import _eligible_patients

        if not _eligible_patients(db, identity.patient_email_hash):
            return _oauth_failure(state_data, "account_unavailable")
        try:
            ticket = create_login_ticket({
                "flow": "patient_login",
                "identity_id": identity.id,
                "patient_email_hash": identity.patient_email_hash,
            })
        except GoogleOAuthError as oauth_error:
            return _oauth_failure(state_data, oauth_error.code)
        return _oauth_redirect("/oauth/callback", flow="patient_login", ticket=ticket, state=state)

    return _oauth_failure(state_data, "not_linked")


@router.post("/google/exchange")
def exchange_google_staff_ticket(body: GoogleTicketRequest, db: Session = Depends(get_db)):
    try:
        ticket_data = consume_login_ticket(body.ticket, "staff_login")
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.code)
    if not ticket_data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="oauth_ticket_invalid")
    identity = db.query(OAuthIdentity).filter_by(
        id=ticket_data.get("identity_id"), provider="google", user_id=ticket_data.get("user_id")
    ).first()
    user = db.query(User).filter(
        User.id == ticket_data.get("user_id"), User.is_active.is_(True)
    ).first()
    if not identity or not user or not user.email_verified:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="oauth_account_unavailable")

    context_user = _user_context(db, user, allow_fallback=True)
    workstation_session = reserve_workstation_session(
        db, context_user, ticket_data.get("workstation_id")
    )
    identity.last_used_at = datetime.utcnow()
    user.last_login = datetime.utcnow()
    db.commit()
    access_token = create_access_token(
        data=_token_data(context_user, workstation_session),
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    refresh_token = create_refresh_token(data=_token_data(context_user, workstation_session))
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "email": user.email,
        "dashboard_url": home_for(context_user),
        "requires_password_change": user.is_first_login,
    }


@router.post("/google/link/complete")
def complete_google_link(
    body: GoogleTicketRequest,
    request: Request,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        ticket_data = consume_login_ticket(body.ticket, "staff_link")
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.code)
    if not ticket_data or ticket_data.get("user_id") != current_user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="oauth_ticket_invalid")
    user = db.query(User).filter(User.id == current_user.id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="oauth_account_unavailable")
    try:
        _link_google_identity(db, _google_profile_from_ticket(ticket_data), user_id=user.id, request=request)
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=error.code)
    return {"linked": True, "return_to": "/account/security"}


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
