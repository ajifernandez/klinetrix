"""Authentication dependencies and context resolution owned by identity."""
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.user_context import AuthenticatedUser
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.user import User
from app.services.impersonation import get_active_support_access
from app.features.identity.memberships import active_memberships, resolve_active_membership
from app.services.workstation_sessions import get_active_workstation_session

settings = get_settings()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def _token_data(user, workstation_session=None) -> dict:
    data = {"sub": str(user.id)}
    membership = getattr(user, "membership", None)
    if membership:
        data["membership_id"] = membership.id
        data["clinic_id"] = membership.clinic_id
    if workstation_session:
        data["workstation_session"] = workstation_session.session_key
    return data


def _user_context(
    db: Session,
    user: User,
    payload: dict | None = None,
    allow_fallback: bool = False,
) -> AuthenticatedUser:
    payload = payload or {}
    has_membership_claim = "membership_id" in payload or "clinic_id" in payload
    membership_id = payload.get("membership_id")
    clinic_id = payload.get("clinic_id")
    if has_membership_claim:
        try:
            membership_id = int(membership_id) if membership_id is not None else None
            clinic_id = int(clinic_id) if clinic_id is not None else None
        except (TypeError, ValueError):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid clinic context")
        membership = resolve_active_membership(db, user, membership_id, clinic_id)
    else:
        memberships = active_memberships(db, user.id)
        membership = next((item for item in memberships if item.clinic_id == user.clinic_id), None)
        if membership is None and (allow_fallback or user.clinic_id is None) and memberships:
            membership = memberships[0]
    if has_membership_claim and membership is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid or inactive clinic membership")
    if membership is None and user.clinic_id is not None and not user.is_superuser:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="No active clinic membership")
    clinic = db.get(Clinic, membership.clinic_id) if membership else None
    return AuthenticatedUser(user, membership, clinic)


def get_current_user(
    request: Request, token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
):
    """Get current authenticated user from access token.

    If the token contains impersonation metadata, the target user is returned
    (not the impersonator). The impersonation info is attached to the request
    state for downstream middleware to use.
    """
    import jwt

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
    except jwt.InvalidTokenError:
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise credentials_exception

    support_access_token = payload.get("support_access_session")
    if support_access_token:
        if not user.is_superuser:
            raise credentials_exception
        support_session = get_active_support_access(db, support_access_token, user.id)
        clinic = db.get(Clinic, support_session.target_clinic_id) if support_session else None
        if not support_session or not clinic:
            raise credentials_exception
        context_user = AuthenticatedUser(
            user,
            clinic=clinic,
            role_override="owner",
            clinic_id_override=clinic.id,
            support_access_session_id=support_session.id,
        )
        db.info["support_access_session_id"] = support_session.id
        request.state.support_access_session_id = support_session.id
    else:
        context_user = _user_context(db, user, payload)
    workstation_session_key = payload.get("workstation_session")
    if context_user.clinic_id and not get_active_workstation_session(
        db, context_user.clinic_id, user.id, workstation_session_key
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
    request.state.membership_id = context_user.membership_id
    request.state.clinic_id = context_user.clinic_id

    return context_user


def get_impersonation_info(token: str):
    """Extract impersonation metadata from a JWT token.

    Returns a dict with impersonated_by and impersonation_session keys if present,
    or an empty dict otherwise.
    """
    import jwt

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        impersonated_by = payload.get("impersonated_by")
        impersonation_session = payload.get("impersonation_session")
        if impersonated_by:
            return {
                "impersonated_by": int(impersonated_by),
                "impersonation_session": impersonation_session,
            }
    except (jwt.InvalidTokenError, ValueError, TypeError):
        pass
    return {}


def get_current_user_from_refresh(token: str, db: Session):
    """Validate a refresh token and return the user with its workstation lease key."""
    import jwt

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: int = payload.get("sub")
        token_type = payload.get("type", "access")
        if user_id is None or token_type != "refresh":
            return None
    except jwt.InvalidTokenError:
        return None

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        return None
    try:
        context_user = _user_context(db, user, payload)
    except HTTPException:
        return None
    return context_user, payload.get("workstation_session")