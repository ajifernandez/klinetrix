"""Google OAuth Authorization Code flow with one-time state and PKCE."""

import base64
import hashlib
import secrets
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.services.redis_store import RedisUnavailableError, store

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
OAUTH_STATE_TTL_SECONDS = 600
OAUTH_TICKET_TTL_SECONDS = 60


class GoogleOAuthError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def google_oauth_enabled() -> bool:
    settings = get_settings()
    return bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET)


def google_redirect_uri() -> str:
    settings = get_settings()
    return settings.GOOGLE_OAUTH_REDIRECT_URI or f"{settings.PUBLIC_APP_URL}/api/v1/auth/google/callback"


def create_google_authorization_url(
    *,
    flow: str,
    purpose: str,
    workstation_id: str | None = None,
    user_id: int | None = None,
    patient_email_hash: str | None = None,
    return_to: str,
) -> tuple[str, str]:
    settings = get_settings()
    if not google_oauth_enabled():
        raise GoogleOAuthError("google_oauth_not_configured")

    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
    state_data = {
        "flow": flow,
        "purpose": purpose,
        "workstation_id": workstation_id,
        "user_id": user_id,
        "patient_email_hash": patient_email_hash,
        "return_to": return_to,
        "code_verifier": verifier,
    }
    try:
        if settings.ENV == "production":
            store.set_shared_token(f"google_oauth_state:{state}", state_data, ttl=OAUTH_STATE_TTL_SECONDS)
        else:
            store.set_token(f"google_oauth_state:{state}", state_data, ttl=OAUTH_STATE_TTL_SECONDS)
    except RedisUnavailableError as error:
        raise GoogleOAuthError("oauth_state_store_unavailable") from error
    query = urlencode({
        "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
        "redirect_uri": google_redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "prompt": "select_account",
    })
    return f"{GOOGLE_AUTHORIZE_URL}?{query}", state


async def exchange_code_for_google_profile(code: str, verifier: str) -> dict:
    settings = get_settings()
    if not google_oauth_enabled():
        raise GoogleOAuthError("google_oauth_not_configured")
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            token_response = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_OAUTH_CLIENT_ID,
                    "client_secret": settings.GOOGLE_OAUTH_CLIENT_SECRET,
                    "redirect_uri": google_redirect_uri(),
                    "grant_type": "authorization_code",
                    "code_verifier": verifier,
                },
            )
            if token_response.status_code != 200:
                raise GoogleOAuthError("google_token_exchange_failed")
            access_token = token_response.json().get("access_token")
            if not isinstance(access_token, str) or not access_token:
                raise GoogleOAuthError("google_token_missing")
            profile_response = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if profile_response.status_code != 200:
                raise GoogleOAuthError("google_profile_failed")
            profile = profile_response.json()
    except GoogleOAuthError:
        raise
    except httpx.HTTPError as error:
        raise GoogleOAuthError("google_provider_unavailable") from error

    verified = profile.get("email_verified")
    if verified is not True and str(verified).lower() != "true":
        raise GoogleOAuthError("google_email_not_verified")
    subject = profile.get("sub")
    email = profile.get("email")
    if not isinstance(subject, str) or not subject or not isinstance(email, str) or not email:
        raise GoogleOAuthError("google_profile_incomplete")
    return {"subject": subject, "email": email, "name": profile.get("name") or ""}


def create_login_ticket(payload: dict) -> str:
    ticket = secrets.token_urlsafe(32)
    try:
        if get_settings().ENV == "production":
            store.set_shared_token(f"google_oauth_ticket:{ticket}", payload, ttl=OAUTH_TICKET_TTL_SECONDS)
        else:
            store.set_token(f"google_oauth_ticket:{ticket}", payload, ttl=OAUTH_TICKET_TTL_SECONDS)
    except RedisUnavailableError as error:
        raise GoogleOAuthError("oauth_state_store_unavailable") from error
    return ticket


def consume_oauth_state(state: str) -> dict | None:
    try:
        if get_settings().ENV == "production":
            return store.consume_shared_token(f"google_oauth_state:{state}")
        return store.consume_token(f"google_oauth_state:{state}")
    except RedisUnavailableError as error:
        raise GoogleOAuthError("oauth_state_store_unavailable") from error


def consume_login_ticket(ticket: str, expected_flow: str) -> dict | None:
    try:
        if get_settings().ENV == "production":
            payload = store.consume_shared_token(f"google_oauth_ticket:{ticket}")
        else:
            payload = store.consume_token(f"google_oauth_ticket:{ticket}")
    except RedisUnavailableError as error:
        raise GoogleOAuthError("oauth_state_store_unavailable") from error
    if not payload or payload.get("flow") != expected_flow:
        return None
    return payload