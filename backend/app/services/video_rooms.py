import os
import secrets

from app.core.config import get_settings


def new_room_name(consultation_id: int) -> str:
    """Jitsi rooms have no other access barrier, so the name is the secret: 128 random bits."""
    return f"Klinetrix_{consultation_id}_{secrets.token_hex(16)}"


def new_livekit_room_name() -> str:
    """Opaque room name: no patient, clinic, appointment or other business identifier."""
    return f"room-{secrets.token_urlsafe(24)}"


def set_consultation_video_room(consultation) -> str | None:
    """Configure a room using the selected provider without changing existing Jitsi records."""
    settings = get_settings()
    if settings.VIDEO_PROVIDER == "disabled":
        consultation.video_provider = None
        consultation.video_room_name = None
        consultation.jitsi_room_name = None
        consultation.jitsi_room_url = None
        return None
    if settings.VIDEO_PROVIDER == "livekit":
        consultation.video_provider = "livekit"
        consultation.video_room_name = new_livekit_room_name()
        consultation.jitsi_room_name = None
        consultation.jitsi_room_url = None
        return "livekit"

    room_name = new_room_name(consultation.id)
    jitsi_domain = os.getenv("JITSI_DOMAIN", "meet.jit.si")
    consultation.video_provider = "jitsi"
    consultation.jitsi_room_name = room_name
    consultation.jitsi_room_url = f"https://{jitsi_domain}/{room_name}"
    consultation.video_room_name = None
    return "jitsi"


def consultation_video_provider(consultation) -> str | None:
    provider = getattr(consultation, "video_provider", None)
    if provider:
        return provider
    return "jitsi" if getattr(consultation, "jitsi_room_name", None) or getattr(consultation, "jitsi_room_url", None) else None


def has_video_room(consultation) -> bool:
    provider = consultation_video_provider(consultation)
    return bool(
        (provider == "livekit" and getattr(consultation, "video_room_name", None))
        or (provider == "jitsi" and getattr(consultation, "jitsi_room_url", None))
    )


def consultation_video_url(consultation) -> str | None:
    provider = consultation_video_provider(consultation)
    settings = get_settings()
    if provider != settings.VIDEO_PROVIDER or provider == "disabled":
        return None
    if provider == "livekit" and getattr(consultation, "video_room_name", None):
        return f"/video-room?consultation_id={consultation.id}"
    return getattr(consultation, "jitsi_room_url", None) if provider == "jitsi" else None
