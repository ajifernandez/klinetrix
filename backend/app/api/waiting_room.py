"""Virtual waiting room API for patient queue management."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db.session import get_db
from app.models.consultation import Consultation, ConsultationStatus
from app.models.user import User
from app.services.audit import log_access

router = APIRouter()


@router.post("/waiting-room/{consultation_id}/join")
def join_waiting_room(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Patient joins the virtual waiting room. Changes status to WAITING."""
    consultation = db.query(Consultation).filter(Consultation.id == consultation_id).first()
    if not consultation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consultation not found")

    # Only the patient's doctor can manage this, or staff
    role = getattr(current_user, "role", None)
    if consultation.doctor_id != current_user.id and role not in ("owner", "it_admin", "medical_admin"):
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
        details="Doctor prepared waiting room for patient"
    )

    return {
        "consultation_id": consultation.id,
        "status": consultation.status,
        "jitsi_room_url": consultation.jitsi_room_url,
        "message": "Waiting room is ready. Patient can join."
    }


@router.post("/waiting-room/{consultation_id}/accept")
def accept_from_waiting_room(
    consultation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Doctor accepts the patient from waiting room. Starts the consultation."""
    consultation = db.query(Consultation).filter(Consultation.id == consultation_id).first()
    if not consultation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consultation not found")

    if consultation.doctor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    if consultation.status != ConsultationStatus.WAITING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consultation must be in WAITING status"
        )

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
        details="Doctor accepted patient from waiting room"
    )

    return {
        "consultation_id": consultation.id,
        "status": consultation.status,
        "jitsi_room_url": consultation.jitsi_room_url,
        "message": "Consultation started"
    }


@router.get("/waiting-room/doctor/{doctor_id}")
def get_doctor_waiting_queue(
    doctor_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get list of patients waiting for a specific doctor."""
    role = getattr(current_user, "role", None)
    if doctor_id != current_user.id and role not in ("owner", "it_admin", "medical_admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    waiting = (
        db.query(Consultation)
        .filter(
            Consultation.doctor_id == doctor_id,
            Consultation.status == ConsultationStatus.WAITING,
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
            "jitsi_room_url": c.jitsi_room_url,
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
    """Get waiting status for a patient's consultation."""
    consultation = db.query(Consultation).filter(Consultation.id == consultation_id).first()
    if not consultation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consultation not found")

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
            "jitsi_room_url": consultation.jitsi_room_url,
        }
    elif consultation.status == ConsultationStatus.IN_PROGRESS:
        return {
            "consultation_id": consultation.id,
            "status": consultation.status,
            "message": "Your consultation has started",
            "jitsi_room_url": consultation.jitsi_room_url,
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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Patient leaves the waiting room. Cancels the consultation."""
    consultation = db.query(Consultation).filter(Consultation.id == consultation_id).first()
    if not consultation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consultation not found")

    if consultation.status != ConsultationStatus.WAITING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consultation is not in waiting room"
        )

    consultation.status = ConsultationStatus.CANCELLED
    consultation.updated_at = datetime.utcnow()
    db.commit()

    log_access(
        db, "LEAVE_WAITING_ROOM", "Consultation", consultation_id,
        user_id=current_user.id,
        patient_id=consultation.patient_id,
        clinic_id=consultation.clinic_id,
        details="Patient left waiting room"
    )

    return {
        "consultation_id": consultation.id,
        "status": consultation.status,
        "message": "You have left the waiting room"
    }
