"""Tenant middleware for multi-tenancy detection and filtering."""
from datetime import datetime

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
from starlette.status import HTTP_403_FORBIDDEN

from app.features.identity.dependencies import get_impersonation_info
from app.models.clinic import Clinic
from app.models.user import User
from app.services.audit import log_access
from app.services.impersonation import get_active_support_access


# A locked clinic must still be able to log in, see why, and PAY (add a card / pay the invoice) to unlock itself.
SUSPENDED_ALLOWED = (
    "/api/v1/auth/",
    "/api/v1/clinic/billing/",
    "/api/v1/clinic/subscription",
    "/api/v1/impersonation/stop-impersonation",
)


class TenantMiddleware(BaseHTTPMiddleware):
    """Detect clinic from request and attach clinic_id to request.state.
    
    The active clinic comes only from the signed JWT membership context. For
    anonymous requests, X-Clinic-Id may select a tenant only for restrictive
    read-only/suspension checks; it never grants access to tenant data.
    
    Superadmin users bypass tenant filtering.
    Suspended clinics get 403 responses.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        request_path = request.scope["path"]

        # Skip tenant check for public endpoints
        public_paths = [
            "/api/health",
            "/api/v1/version",
            "/api/v1/version/",
            "/api/docs",
            "/api/redoc",
            "/api/openapi.json",
        ]
        if request_path in public_paths:
            return await call_next(request)

        # Skip for static files
        if request_path.startswith("/static/"):
            return await call_next(request)

        from app.db.session import SessionLocal as CurrentSessionLocal
        db = CurrentSessionLocal()
        try:
            clinic_id = None
            token = request.headers.get("authorization", "")
            if token.startswith("Bearer "):
                token = token[7:]
                user = self._get_user_from_token(token, db)
                if user:
                    payload = self._get_token_payload(token)
                    impersonation_info = get_impersonation_info(token)
                    if impersonation_info:
                        request.state.is_impersonating = True
                        request.state.impersonated_by = impersonation_info["impersonated_by"]
                        request.state.impersonation_session = impersonation_info["impersonation_session"]

                    support_access_token = payload.get("support_access_session")
                    if support_access_token:
                        support_session = get_active_support_access(db, support_access_token, user.id)
                        if not support_session or not support_session.target_clinic_id:
                            return JSONResponse(
                                status_code=401,
                                content={"detail": "Support access session is no longer active."},
                            )
                        clinic_id = str(support_session.target_clinic_id)
                        request.state.is_support_access = True
                        request.state.support_access_session_id = support_session.id
                        request.state.current_user = user
                    elif user.is_superuser and not impersonation_info:
                        request.state.is_superuser = True
                        request.state.current_user = user
                        return await call_next(request)
                    else:
                        from app.features.identity.memberships import resolve_active_membership

                        membership_id = payload.get("membership_id")
                        token_clinic_id = payload.get("clinic_id")
                        membership = resolve_active_membership(
                            db,
                            user,
                            membership_id=int(membership_id) if membership_id is not None and str(membership_id).isdigit() else None,
                            clinic_id=int(token_clinic_id) if token_clinic_id is not None and str(token_clinic_id).isdigit() else None,
                        )
                        if membership:
                            clinic_id = str(membership.clinic_id)
                            request.state.membership_id = membership.id
                            request.state.clinic_id = membership.clinic_id
                        elif user.clinic_id or membership_id is not None or token_clinic_id is not None:
                            request.state.membership_invalid = True

            # An unauthenticated caller may identify a tenant only so its
            # payment-state restrictions can reject the request; route-level
            # authentication and authorization remain mandatory.
            if clinic_id is None:
                supplied_clinic_id = request.headers.get("x-clinic-id", "")
                if supplied_clinic_id.isdigit():
                    clinic_id = supplied_clinic_id

            if clinic_id:
                try:
                    clinic_id_int = int(clinic_id)
                    clinic = db.query(Clinic).filter(Clinic.id == clinic_id_int).first()

                    if clinic:
                        if not clinic.is_active:
                            return JSONResponse(
                                status_code=HTTP_403_FORBIDDEN,
                                content={
                                    "detail": "El acceso a esta clínica está desactivado. Contacta con soporte.",
                                    "access_mode": "archived",
                                },
                            )

                        # The grace deadline is enforced on every request, even if the scheduler is delayed.
                        if (
                            clinic.status != "suspended"
                            and clinic.read_only_until
                            and clinic.read_only_until <= datetime.utcnow()
                        ):
                            clinic.status = "suspended"
                            clinic.suspended_at = datetime.utcnow()
                            clinic.suspension_reason = (
                                "Bloqueo automático por una factura impagada bajo la política de cobros anterior. "
                                "Regulariza el saldo para solicitar la reactivación."
                            )
                            db.commit()

                        is_read_only = (
                            clinic.status != "suspended"
                            and clinic.read_only_until is not None
                            and clinic.read_only_until > datetime.utcnow()
                        )
                        if is_read_only:
                            request.state.billing_access_mode = "read_only"
                            if request.method not in {"GET", "HEAD", "OPTIONS"} and not request_path.startswith(SUSPENDED_ALLOWED):
                                return JSONResponse(
                                    status_code=HTTP_403_FORBIDDEN,
                                    content={
                                        "detail": "La clínica está en modo solo lectura por facturas pendientes.",
                                        "access_mode": "read_only",
                                        "read_only_until": clinic.read_only_until.isoformat(),
                                    },
                                )

                        # Suspended tenants can still authenticate and settle their balance.
                        if clinic.status == "suspended" and not request_path.startswith(SUSPENDED_ALLOWED):
                            return JSONResponse(
                                status_code=HTTP_403_FORBIDDEN,
                                content={
                                    "detail": "Clinic access suspended. Please contact support.",
                                    "suspension_reason": clinic.suspension_reason,
                                    "access_mode": "suspended",
                                },
                            )
                        request.state.clinic_id = clinic_id_int
                        request.state.clinic = clinic
                    else:
                        # Clinic not found, but continue request (might be unassigned user)
                        pass
                except (ValueError, TypeError):
                    pass

            response = await call_next(request)
            if (
                getattr(request.state, "is_support_access", False)
                and request.method in {"POST", "PUT", "PATCH", "DELETE"}
                and response.status_code < 400
                and not request_path.endswith("/stop-impersonation")
            ):
                user = request.state.current_user
                clinic = request.state.clinic
                log_access(
                    db,
                    "SUPPORT_ACCESS_CHANGE",
                    "Clinic",
                    clinic.id,
                    user_id=user.id,
                    user_email=user.email,
                    clinic_id=clinic.id,
                    request=request,
                    details=(
                        f"{request.method} {request_path} completed successfully "
                        f"during clinic support access (HTTP {response.status_code})"
                    ),
                )
            return response

        finally:
            db.close()

    def _get_user_from_token(self, token: str, db) -> User:
        """Decode JWT token and return user."""
        try:
            import jwt
            from app.core.config import get_settings

            settings = get_settings()
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
            user_id = payload.get("sub")
            token_type = payload.get("type", "access")

            if user_id is None or token_type != "access":
                return None

            user = db.query(User).filter(User.id == int(user_id)).first()
            return user
        except (jwt.InvalidTokenError, ValueError, TypeError):
            return None

    def _get_token_payload(self, token: str) -> dict:
        try:
            import jwt
            from app.core.config import get_settings

            settings = get_settings()
            return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        except Exception:
            return {}
