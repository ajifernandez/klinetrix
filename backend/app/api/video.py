import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.api.auth import get_current_user
from app.core.permissions import clinic_has_addon, ensure_same_clinic
from app.db.session import get_db
from app.models.consultation import Consultation
from app.models.user import User
from app.services.patient_access import verify_waiting_room_token
from app.services.video_rooms import (
    consultation_video_provider,
    consultation_video_url,
    has_video_room,
    new_room_name as new_room_name,  # noqa: F401 - compatibility export for legacy Jitsi callers/tests
    set_consultation_video_room,
)

router = APIRouter()
_logger = logging.getLogger(__name__)


class PatientJoinRequest(BaseModel):
    capability_token: str = Field(max_length=256)


def _require_video_addon(consultation: Consultation, db: Session) -> None:
    if not consultation.clinic_id or not clinic_has_addon(db, consultation.clinic_id, "video_consultation"):
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="La videoconsulta no está disponible")


def _prepare_livekit_room(consultation: Consultation, db: Session) -> None:
    if not consultation.video_room_name:
        set_consultation_video_room(consultation)
    try:
        from app.services.livekit_video import create_livekit_room

        create_livekit_room(consultation.video_room_name)
    except Exception as exc:  # noqa: BLE001
        _logger.warning("Could not create LiveKit room (%s)", type(exc).__name__)
        db.rollback()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="El servicio de vídeo no está disponible")


def _issue_livekit_credentials(consultation: Consultation, role: str) -> dict:
    from app.services.livekit_video import issue_livekit_token

    settings = get_settings()
    try:
        token = issue_livekit_token(consultation.video_room_name, role)
    except Exception as exc:  # noqa: BLE001
        _logger.warning("Could not issue LiveKit token (%s)", type(exc).__name__)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="El servicio de vídeo no está disponible")
    return {
        "provider": "livekit",
        "url": settings.LIVEKIT_PUBLIC_URL,
        "token": token,
        "token_expires_in": settings.LIVEKIT_TOKEN_TTL_MINUTES * 60,
    }


def _start_livekit_consultation(consultation: Consultation, db: Session) -> None:
    if consultation.consultation_type != "video":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Esta cita no es una videoconsulta")
    if consultation.status not in {"confirmed", "waiting", "in_progress"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La consulta no se puede iniciar")
    if not consultation.video_room_name:
        set_consultation_video_room(consultation)
    _prepare_livekit_room(consultation, db)
    if consultation.status != "in_progress":
        consultation.video_provider = "livekit"
        consultation.jitsi_room_name = None
        consultation.jitsi_room_url = None
        consultation.status = "in_progress"
        consultation.started_at = consultation.started_at or datetime.utcnow()
        consultation.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(consultation)


@router.post("/consultations/{consultation_id}/start-video")
def start_video_consultation(
    consultation_id: int,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Start a consultation using the configured video provider."""

    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)

    # Check permissions
    if consultation.doctor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to start this consultation",
        )

    # Check if consultation is confirmed
    if consultation.status != "confirmed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consultation must be confirmed before starting",
        )

    _require_video_addon(consultation, db)
    provider = get_settings().VIDEO_PROVIDER
    response.headers["Cache-Control"] = "no-store, private"
    if provider == "disabled":
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="La videoconsulta está deshabilitada")
    if provider == "livekit":
        _start_livekit_consultation(consultation, db)
        return {**_issue_livekit_credentials(consultation, "doctor"), "room_url": consultation_video_url(consultation)}

    if not consultation.jitsi_room_name:
        set_consultation_video_room(consultation)
    consultation.status = "in_progress"
    consultation.started_at = consultation.started_at or datetime.utcnow()
    db.commit()
    return {"room_name": consultation.jitsi_room_name, "room_url": consultation.jitsi_room_url,
            "jitsi_domain": consultation.jitsi_room_url.split("/")[2] if consultation.jitsi_room_url else None}


@router.post("/consultations/{consultation_id}/end-video")
def end_video_consultation(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """End video consultation"""

    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)

    # Check permissions
    if consultation.doctor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to end this consultation",
        )
    provider = consultation_video_provider(consultation)
    if provider == "livekit" and consultation.video_room_name:
        try:
            from app.services.livekit_video import close_livekit_room

            close_livekit_room(consultation.video_room_name)
        except Exception as exc:  # noqa: BLE001
            _logger.warning("Could not close LiveKit room (%s)", type(exc).__name__)
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="No se pudo cerrar la sala de vídeo")

    consultation.status = "completed"
    consultation.ended_at = datetime.utcnow()
    consultation.video_provider = None
    consultation.video_room_name = None
    consultation.jitsi_room_name = None
    consultation.jitsi_room_url = None
    db.commit()
    from app.services.usage_tracker import meter_video_call

    minutes = meter_video_call(db, consultation)

    return {"message": "Consultation ended successfully", "billed_minutes": minutes}


@router.get("/consultations/{consultation_id}/video-info")
def get_video_info(
    consultation_id: int,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get video consultation information"""

    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)

    # Check permissions (doctor or patient)
    if consultation.doctor_id != current_user.id and not hasattr(
        current_user, "patient_id"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this consultation",
        )
    _require_video_addon(consultation, db)

    if not has_video_room(consultation):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video consultation not started",
        )

    provider = consultation_video_provider(consultation)
    if provider != get_settings().VIDEO_PROVIDER or provider == "disabled":
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="El proveedor de vídeo no está disponible")
    response.headers["Cache-Control"] = "no-store, private"
    if provider == "livekit":
        _require_video_addon(consultation, db)
        if consultation.status != "in_progress":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La consulta todavía no ha comenzado")
        return {"provider": "livekit", "room_url": consultation_video_url(consultation), "status": consultation.status,
                "scheduled_at": consultation.scheduled_at, "started_at": consultation.started_at}

    jitsi_domain = consultation.jitsi_room_url.split("/")[2] if consultation.jitsi_room_url else None

    return {
        "room_name": consultation.jitsi_room_name,
        "room_url": consultation.jitsi_room_url,
        "jitsi_domain": jitsi_domain,
        "status": consultation.status,
        "scheduled_at": consultation.scheduled_at,
        "started_at": consultation.started_at,
    }


@router.post("/consultations/{consultation_id}/join-token")
def doctor_livekit_join_token(
    consultation_id: int,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)
    if consultation.doctor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No autorizado")
    _require_video_addon(consultation, db)
    if get_settings().VIDEO_PROVIDER != "livekit":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LiveKit no está habilitado")
    _start_livekit_consultation(consultation, db)
    response.headers["Cache-Control"] = "no-store, private"
    return _issue_livekit_credentials(consultation, "doctor")


@router.post("/public/consultations/{consultation_id}/join-token")
def patient_livekit_join_token(
    consultation_id: int,
    payload: PatientJoinRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    from app.services.redis_store import store

    ip = request.client.host if request.client else "unknown"
    import hashlib

    rate_key = hashlib.sha256(f"{consultation_id}:{ip}".encode()).hexdigest()[:24]
    if store.increment_with_expiry(f"livekit_join:{rate_key}", ttl=60) > 30:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Demasiadas solicitudes")
    consultation = db.query(Consultation).filter(Consultation.id == consultation_id).first()
    if (
        not consultation
        or not verify_waiting_room_token(consultation_id, payload.capability_token)
        or consultation.status != "in_progress"
        or consultation.consultation_type != "video"
        or consultation_video_provider(consultation) != "livekit"
        or get_settings().VIDEO_PROVIDER != "livekit"
        or not has_video_room(consultation)
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No encontrado")
    _require_video_addon(consultation, db)
    _prepare_livekit_room(consultation, db)
    response.headers["Cache-Control"] = "no-store, private"
    return _issue_livekit_credentials(consultation, "patient")
