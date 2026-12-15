"""Email capability link for a patient booking, who does not need an account to confirm it.

Stateless (no column/migration). It is bound to one consultation and only confirms that booking.
"""
import hashlib
import hmac
from urllib.parse import urlencode

from app.core.config import get_settings


def booking_token(consultation_id: int) -> str:
    key = get_settings().SECRET_KEY.encode()
    return hmac.new(key, f"booking-verify:{consultation_id}".encode(), hashlib.sha256).hexdigest()[:48]


def verify_booking_token(consultation_id: int, token: str | None) -> bool:
    return bool(token) and hmac.compare_digest(booking_token(consultation_id), token)


def booking_verify_url(consultation_id: int, clinic_slug: str | None = None) -> str:
    base = get_settings().PUBLIC_APP_URL.rstrip("/")
    params = {"id": consultation_id, "t": booking_token(consultation_id)}
    if clinic_slug:
        params["clinic"] = clinic_slug
    return f"{base}/booking/confirm?{urlencode(params)}"




