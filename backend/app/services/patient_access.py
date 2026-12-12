"""Capability link for patients, who have no account: HMAC(consultation id) in the waiting-room URL.

Stateless (no column/migration). It is bound to one consultation and only grants the
waiting-room status/check-in/leave endpoints; the Jitsi URL is revealed only once the doctor accepts.
"""
import hashlib
import hmac
from urllib.parse import urlencode

from app.core.config import get_settings


def waiting_room_token(consultation_id: int) -> str:
    key = get_settings().SECRET_KEY.encode()
    return hmac.new(key, f"waiting-room:{consultation_id}".encode(), hashlib.sha256).hexdigest()[:48]


def verify_waiting_room_token(consultation_id: int, token: str | None) -> bool:
    return bool(token) and hmac.compare_digest(waiting_room_token(consultation_id), token)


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


def waiting_room_url(consultation_id: int) -> str:
    base = get_settings().PUBLIC_APP_URL.rstrip("/")
    return f"{base}/waiting-room?id={consultation_id}&t={waiting_room_token(consultation_id)}"
