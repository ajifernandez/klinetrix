"""Virtual waiting room API for patient queue management."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.features.identity.dependencies import get_current_user
from app.core.config import get_settings
from app.core.permissions import can_access_internal_video, clinic_has_addon, clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.db.session import get_db
from app.models.consultation import Consultation, ConsultationStatus
from app.models.user import User
from app.services.audit import log_access
from app.services.patient_access import verify_waiting_room_token
from app.services.redis_store import store
from app.services.video_rooms import consultation_video_provider, consultation_video_url

router = APIRouter()
_ENDED = (ConsultationStatus.COMPLETED, ConsultationStatus.CANCELLED, ConsultationStatus.NO_SHOW)
public_router = APIRouter()  # no login: authorised by the link token, add-on checked per clinic


def require_waiting_room_access(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    consultation_id = request.path_params.get("consultation_id")
    if consultation_id is not None and str(consultation_id).isdigit():
        query = db.query(Consultation).filter(Consultation.id == int(consultation_id))
        if not current_user.is_superuser:
            query = query.filter(Consultation.clinic_id == current_user.clinic_id)
        consultation = query.first()
        if (
            consultation
            and consultation.consultation_type == "video"
            and not can_access_internal_video(current_user)
        ):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if not can_access_internal_video(current_user) and not clinic_has_addon(
        db, current_user.clinic_id, "waiting_room"
    ):
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, detail="La sala de espera no está disponible")
    return current_user


def _require_doctor_or_manager(consultation: Consultation, user: User) -> None:
    if consultation.doctor_id != user.id and not has_perm(user, "consultations.manage"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")


# ── Patient endpoints: no account, authorised by the HMAC link token (?t=) ───────────────

def _patient_consultation(consultation_id: int, t: str | None, request: Request, db: Session) -> Consultation:
    ip = request.client.host if request.client else "unknown"
    if store.increment_with_expiry(f"waiting_public:{ip}", ttl=60) > 60:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests")
    consultation = db.query(Consultation).filter(Consultation.id == consultation_id).first()
    # same 404 for unknown id and bad token: no oracle for valid consultation ids
    if not consultation or not verify_waiting_room_token(consultation_id, t):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if consultation.consultation_type == "video" or not clinic_has_addon(db, consultation.clinic_id, "waiting_room"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    # The link expires when the consultation ends (completed/cancelled/no-show), however it was closed.
    if consultation.status in _ENDED:
        raise HTTPException(status.HTTP_410_GONE, detail="This consultation has ended; the link has expired")
    return consultation


@public_router.get("/waiting-room/public/{consultation_id}")
def public_waiting_status(consultation_id: int, request: Request, t: str | None = None, db: Session = Depends(get_db)):
    c = _patient_consultation(consultation_id, t, request, db)
    if c.status == ConsultationStatus.WAITING:
        position = (
            db.query(Consultation)
            .filter(
                Consultation.doctor_id == c.doctor_id,
                Consultation.status == ConsultationStatus.WAITING,
                Consultation.updated_at < c.updated_at,
            )
            .count()
        ) + 1
        return {
            "consultation_id": c.id, "status": c.status, "position_in_queue": position,
            "waited_seconds": int((datetime.utcnow() - c.updated_at).total_seconds()),
            "estimated_wait_minutes": position * 30,
        }
    if c.status == ConsultationStatus.IN_PROGRESS:
        return {"consultation_id": c.id, "status": c.status, "message": "Your consultation has started"}
    return {"consultation_id": c.id, "status": c.status, "message": "Consultation is not in waiting room"}


@public_router.post("/waiting-room/public/{consultation_id}/join")
def public_join_waiting_room(consultation_id: int, request: Request, t: str | None = None, db: Session = Depends(get_db)):
    """Patient checks in."""
    c = _patient_consultation(consultation_id, t, request, db)
    if c.status == ConsultationStatus.WAITING:
        return {"consultation_id": c.id, "status": c.status}
    if c.status not in (ConsultationStatus.CONFIRMED, ConsultationStatus.PENDING):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Consultation cannot join the waiting room")
    c.status = ConsultationStatus.WAITING
    c.updated_at = datetime.utcnow()
    db.commit()
    log_access(db, "PATIENT_JOIN_WAITING_ROOM", "Consultation", c.id, user_id=None, patient_id=c.patient_id,
               clinic_id=c.clinic_id, details="Patient checked in via link", request=request)
    return {"consultation_id": c.id, "status": c.status}


@public_router.post("/waiting-room/public/{consultation_id}/leave")
def public_leave_waiting_room(consultation_id: int, request: Request, t: str | None = None, db: Session = Depends(get_db)):
    """Patient steps out: back to CONFIRMED, so the link keeps working and nothing is cancelled."""
    c = _patient_consultation(consultation_id, t, request, db)
    if c.status != ConsultationStatus.WAITING:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Consultation is not in waiting room")
    c.status = ConsultationStatus.CONFIRMED
    c.updated_at = datetime.utcnow()
    db.commit()
    return {"consultation_id": c.id, "status": c.status}


@router.post("/waiting-room/{consultation_id}/join")
def join_waiting_room(
    consultation_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Patient joins the virtual waiting room. Changes status to WAITING."""
    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)
    if consultation.consultation_type == "video" and not can_access_internal_video(current_user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    # Only the patient's doctor can manage this, or staff
    role = getattr(current_user, "role", None)
    if consultation.doctor_id != current_user.id and role not in ("owner", "medical_admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    if consultation.status not in (ConsultationStatus.CONFIRMED, ConsultationStatus.PENDING):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Consultation must be CONFIRMED or PENDING to join waiting room"
        )

    consultation.status = ConsultationStatus.WAITING
    consultation.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(consultation)

    log_access(
        db, "JOIN_WAITING_ROOM", "Consultation", consultation_id,
        user_id=current_user.id,
        patient_id=consultation.patient_id,
        clinic_id=consultation.clinic_id,
        details="Doctor prepared waiting room for patient",
        request=request
    )

    return {
        "consultation_id": consultation.id,
        "status": consultation.status,
        "jitsi_room_url": consultation.jitsi_room_url if consultation_video_url(consultation) and consultation_video_provider(consultation) == "jitsi" else None,
        "video_provider": consultation_video_provider(consultation) if consultation_video_url(consultation) else None,
        "message": "Waiting room is ready. Patient can join."
    }


@router.post("/waiting-room/{consultation_id}/accept")
def accept_from_waiting_room(
    consultation_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Doctor accepts the patient from waiting room. Starts the consultation."""
    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)
    if consultation.consultation_type == "video" and not can_access_internal_video(current_user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    if consultation.doctor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    if consultation.status != ConsultationStatus.WAITING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consultation must be in WAITING status"
        )
    configured_provider = get_settings().VIDEO_PROVIDER
    if consultation.consultation_type == "video" and configured_provider == "disabled":
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Esta modalidad de cita no está habilitada.")
    if (
        consultation.consultation_type == "video"
        and configured_provider == "livekit"
        and not can_access_internal_video(current_user)
        and not clinic_has_addon(db, consultation.clinic_id, "video_consultation")
    ):
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, detail="Esta modalidad de cita no está disponible.")
    if consultation.consultation_type == "video" and configured_provider == "livekit":
        try:
            from app.services.livekit_video import create_livekit_room
            from app.services.video_rooms import set_consultation_video_room

            if not consultation.video_room_name:
                set_consultation_video_room(consultation)
            create_livekit_room(consultation.video_room_name)
        except Exception as exc:  # noqa: BLE001
            import logging

            logging.getLogger(__name__).warning(
                "Could not create LiveKit room (%s)", type(exc).__name__
            )
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="El servicio de vídeo no está disponible")
        consultation.video_provider = "livekit"
        consultation.jitsi_room_name = None
        consultation.jitsi_room_url = None
    elif consultation.consultation_type == "video" and configured_provider == "jitsi" and not consultation.jitsi_room_url:
        from app.services.video_rooms import set_consultation_video_room

        set_consultation_video_room(consultation)
    consultation.status = ConsultationStatus.IN_PROGRESS
    consultation.started_at = datetime.utcnow()
    consultation.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(consultation)

    log_access(
        db, "ACCEPT_FROM_WAITING_ROOM", "Consultation", consultation_id,
        user_id=current_user.id,
        patient_id=consultation.patient_id,
        clinic_id=consultation.clinic_id,
        details="Doctor accepted patient from waiting room",
        request=request
    )

    return {
        "consultation_id": consultation.id,
        "status": consultation.status,
        "jitsi_room_url": consultation.jitsi_room_url if consultation_video_url(consultation) and consultation_video_provider(consultation) == "jitsi" else None,
        "video_provider": consultation_video_provider(consultation) if consultation_video_url(consultation) else None,
        "room_url": consultation_video_url(consultation),
        "message": "Consultation started"
    }


@router.get("/waiting-room/doctor/{doctor_id}")
def get_doctor_waiting_queue(
    doctor_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get list of patients waiting for a specific doctor."""
    if doctor_id != current_user.id and not has_perm(current_user, "consultations.manage"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    waiting = (
        clinic_scoped(db.query(Consultation), Consultation, current_user)
        .filter(
            Consultation.doctor_id == doctor_id,
            Consultation.status == ConsultationStatus.WAITING,
        )
        .filter(
            Consultation.consultation_type != "video"
            if not can_access_internal_video(current_user)
            else Consultation.id > 0
        )
        .order_by(Consultation.updated_at.asc())
        .all()
    )

    queue = []
    for i, c in enumerate(waiting):
        waited_seconds = (datetime.utcnow() - c.updated_at).total_seconds()
        queue.append({
            "consultation_id": c.id,
            "patient_id": c.patient_id,
            "patient_name": c.patient.full_name if c.patient else "Unknown",
            "position": i + 1,
            "waited_seconds": int(waited_seconds),
            "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None,
            "specialty": c.specialty,
            "jitsi_room_url": c.jitsi_room_url if consultation_video_url(c) and consultation_video_provider(c) == "jitsi" else None,
            "video_provider": consultation_video_provider(c) if consultation_video_url(c) else None,
            "room_url": consultation_video_url(c),
        })

    return {
        "doctor_id": doctor_id,
        "queue_length": len(queue),
        "queue": queue,
    }


@router.get("/waiting-room/patient/{consultation_id}")
def get_patient_waiting_status(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Staff view of a consultation's waiting status (patients use /waiting-room/public/...)."""
    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)
    if consultation.consultation_type == "video" and not can_access_internal_video(current_user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    _require_doctor_or_manager(consultation, current_user)

    if consultation.status == ConsultationStatus.WAITING:
        waited_seconds = (datetime.utcnow() - consultation.updated_at).total_seconds()
        # Estimate: average consultation is 30 min, position in queue * avg duration
        position = (
            db.query(Consultation)
            .filter(
                Consultation.doctor_id == consultation.doctor_id,
                Consultation.status == ConsultationStatus.WAITING,
                Consultation.updated_at < consultation.updated_at,
            )
            .count()
        ) + 1
        estimated_wait_minutes = position * 30

        return {
            "consultation_id": consultation.id,
            "status": consultation.status,
            "position_in_queue": position,
            "waited_seconds": int(waited_seconds),
            "estimated_wait_minutes": estimated_wait_minutes,
            "jitsi_room_url": consultation.jitsi_room_url if consultation_video_url(consultation) and consultation_video_provider(consultation) == "jitsi" else None,
            "video_provider": consultation_video_provider(consultation) if consultation_video_url(consultation) else None,
            "room_url": consultation_video_url(consultation),
        }
    elif consultation.status == ConsultationStatus.IN_PROGRESS:
        return {
            "consultation_id": consultation.id,
            "status": consultation.status,
            "message": "Your consultation has started",
            "jitsi_room_url": consultation.jitsi_room_url if consultation_video_url(consultation) and consultation_video_provider(consultation) == "jitsi" else None,
            "video_provider": consultation_video_provider(consultation) if consultation_video_url(consultation) else None,
            "room_url": consultation_video_url(consultation),
        }
    else:
        return {
            "consultation_id": consultation.id,
            "status": consultation.status,
            "message": "Consultation is not in waiting room",
        }


@router.post("/waiting-room/{consultation_id}/leave")
def leave_waiting_room(
    consultation_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Staff removes a consultation from the waiting room. Cancels it."""
    consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == consultation_id).first(), current_user)
    if consultation.consultation_type == "video" and not can_access_internal_video(current_user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    _require_doctor_or_manager(consultation, current_user)

    if consultation.status != ConsultationStatus.WAITING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consultation is not in waiting room"
        )

    consultation.status = ConsultationStatus.CANCELLED
    consultation.video_provider = None
    consultation.video_room_name = None
    consultation.jitsi_room_name = None
    consultation.jitsi_room_url = None
    consultation.updated_at = datetime.utcnow()
    db.commit()

    log_access(
        db, "LEAVE_WAITING_ROOM", "Consultation", consultation_id,
        user_id=current_user.id,
        patient_id=consultation.patient_id,
        clinic_id=consultation.clinic_id,
        details="Patient left waiting room",
        request=request
    )

    return {
        "consultation_id": consultation.id,
        "status": consultation.status,
        "message": "You have left the waiting room"
    }
