import os
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from app.api.auth import get_current_user
from app.core.permissions import clinic_has_addon, clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.db.session import get_db
from app.models.clinic_ops import ClinicService
from app.models.consultation import Consultation, ConsultationStatus
from app.models.user import Patient, User
from app.schemas.consultation import (
    ConsultationWithPatient,
    ConsultationType,
    PublicDoctor,
    PublicBookingCreate,
    PublicBookingResponse,
    StaffConsultationCreate,
)
from app.api.agenda import assert_free, compute_slots
from app.models.clinic import Clinic
from app.services import patients as patient_svc
from app.services.email import get_email_service
from app.services.limit_checker import check_consultation_limit
from app.services.usage_tracker import track_consultation

router = APIRouter()


def _resolve_public_clinic(db: Session, clinic: str | None) -> Clinic:
    """Public pages pick the clinic by slug or id (?clinic=); default: the first active clinic."""
    q = db.query(Clinic).filter(Clinic.status != "suspended", Clinic.is_active.is_(True))
    if clinic:
        row = q.filter(Clinic.slug == clinic).first() or (
            q.filter(Clinic.id == int(clinic)).first() if clinic.isdigit() else None
        )
    else:
        row = q.order_by(Clinic.id.asc()).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinic not found")
    # online booking is part of the "online_booking" add-on: only clinics that have it expose a public page
    if not clinic_has_addon(db, row.id, "online_booking"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserva online no disponible")
    return row


@router.get("/public/doctors", response_model=list[PublicDoctor])
def list_public_doctors(clinic: str | None = None, db: Session = Depends(get_db)):
    c = _resolve_public_clinic(db, clinic)
    doctors = (
        db.query(User)
        .filter(User.clinic_id == c.id)
        .filter(User.is_active.is_(True))
        .filter(User.is_medical_professional.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )

    return [
        {
            "id": d.id,
            "full_name": d.full_name,
            "specialty": d.specialty,
        }
        for d in doctors
    ]


@router.get("/public/clinic")
def public_clinic_info(clinic: str | None = None, db: Session = Depends(get_db)):
    """Branding for public pages (name, logo, color)."""
    c = _resolve_public_clinic(db, clinic)
    return {"id": c.id, "name": c.name, "slug": c.slug, "logo_url": c.logo_url, "primary_color": c.primary_color}


def _generate_jitsi_room(consultation_id: int) -> tuple[str, str]:
    room_name = f"Telemed_{consultation_id}_{secrets.token_hex(4)}"
    jitsi_domain = os.getenv("JITSI_DOMAIN", "meet.jit.si")
    jitsi_room_url = f"https://{jitsi_domain}/{room_name}"
    return room_name, jitsi_room_url


@router.post("/public/book", response_model=PublicBookingResponse)
def public_book_consultation(payload: PublicBookingCreate, db: Session = Depends(get_db)):
    doctor = (
        db.query(User)
        .filter(User.id == payload.doctor_id, User.is_active.is_(True), User.is_medical_professional.is_(True))
        .first()
    )
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Doctor not found"
        )

    if not clinic_has_addon(db, doctor.clinic_id, "online_booking"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserva online no disponible")
    patient = patient_svc.find_by_email(db, doctor.clinic_id, payload.patient.email)
    if not patient:
        patient = Patient(
            full_name=payload.patient.full_name,
            email=payload.patient.email,
            phone=payload.patient.phone,
            clinic_id=doctor.clinic_id,
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)

    # Check clinic consultation limit
    clinic_id = doctor.clinic_id
    if clinic_id:
        limit_check = check_consultation_limit(clinic_id, db)
        if not limit_check.allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=limit_check.message,
            )

    if payload.accept_privacy:
        from app.models.consent import PatientConsent

        already = db.query(PatientConsent).filter(
            PatientConsent.patient_id == patient.id,
            PatientConsent.consent_type == "data_processing",
            PatientConsent.is_active.is_(True),
        ).first()
        if not already:
            db.add(PatientConsent(
                patient_id=patient.id, clinic_id=doctor.clinic_id, consent_type="data_processing",
                version="1.0", is_active=True, consented_at=datetime.utcnow(),
                notes="Aceptado en la reserva online",
            ))
            db.commit()

    has_video = clinic_has_addon(db, doctor.clinic_id, "video_consultation")
    consultation = Consultation(
        patient_id=patient.id,
        doctor_id=doctor.id,
        clinic_id=doctor.clinic_id,
        consultation_type=ConsultationType.VIDEO.value if has_video else ConsultationType.IN_PERSON.value,
        specialty=payload.specialty,
        reason_for_visit=payload.reason_for_visit,
        scheduled_at=payload.scheduled_at,
        duration_minutes=payload.duration_minutes,
        status=ConsultationStatus.CONFIRMED,
    )
    assert_free(db, doctor.id, payload.scheduled_at, payload.duration_minutes)
    db.add(consultation)
    db.commit()
    db.refresh(consultation)

    if has_video:
        room_name, room_url = _generate_jitsi_room(consultation.id)
        consultation.jitsi_room_name = room_name
        consultation.jitsi_room_url = room_url
        consultation.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(consultation)

    if doctor.clinic_id:
        track_consultation(doctor.clinic_id, db)

    email_service = get_email_service()
    if hasattr(email_service, "send_consultation_confirmation"):
        email_service.send_consultation_confirmation(
            patient.email, patient.full_name, consultation
        )
    else:
        print(f"Consultation confirmation email to {patient.email}: {room_url}")

    if hasattr(email_service, "send_doctor_notification"):
        email_service.send_doctor_notification(doctor.email, doctor.full_name, consultation)

    return {
        "consultation": consultation,
        "jitsi_room_url": consultation.jitsi_room_url,
    }


@router.get("/public/availability")
def public_availability(doctor_id: int, day: str, db: Session = Depends(get_db)):
    """Free slots of a doctor on a day (public booking page)."""
    doctor = db.query(User).filter(User.id == doctor_id, User.is_active.is_(True), User.is_medical_professional.is_(True)).first()
    if not doctor or not clinic_has_addon(db, doctor.clinic_id, "online_booking"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    try:
        d = datetime.strptime(day, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid day")
    return {"slots": compute_slots(db, doctor, d)}


@router.post("/", response_model=PublicBookingResponse, include_in_schema=False)  # nginx adds the trailing slash
@router.post("", response_model=PublicBookingResponse)
def create_consultation_staff(
    payload: StaffConsultationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = getattr(current_user, "role", None)
    if not (has_perm(current_user, "consultations.manage") or has_perm(current_user, "consultations.own")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    patient = None
    if payload.patient_id is not None:
        patient = clinic_scoped(db.query(Patient), Patient, current_user).filter(Patient.id == payload.patient_id).first()

    if not patient and payload.patient is not None:
        patient = patient_svc.find_by_email(db, current_user.clinic_id, payload.patient.email)
        if not patient:
            patient = Patient(
                full_name=payload.patient.full_name,
                email=payload.patient.email,
                phone=payload.patient.phone,
                clinic_id=current_user.clinic_id,
            )
            db.add(patient)
            db.commit()
            db.refresh(patient)

    if not patient:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient not provided",
        )

    doctor_id = payload.doctor_id
    if role == "specialist":
        doctor_id = current_user.id

    if not doctor_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Doctor not provided")

    doctor = clinic_scoped(db.query(User), User, current_user).filter(User.id == doctor_id).first()
    if not doctor:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Doctor not found")

    # Check clinic consultation limit
    clinic_id = doctor.clinic_id
    if clinic_id:
        limit_check = check_consultation_limit(clinic_id, db)
        if not limit_check.allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=limit_check.message,
            )

    if payload.consultation_type == ConsultationType.VIDEO and not clinic_has_addon(db, doctor.clinic_id, "video_consultation"):
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="La videoconsulta es un add-on no contratado")
    assert_free(db, doctor.id, payload.scheduled_at, payload.duration_minutes)
    price = payload.price
    if price is None and payload.service_id:
        svc = (
            clinic_scoped(db.query(ClinicService), ClinicService, current_user)
            .filter(ClinicService.id == payload.service_id)
            .first()
        )
        price = svc.price if svc else None

    consultation = Consultation(
        patient_id=patient.id,
        doctor_id=doctor.id,
        clinic_id=doctor.clinic_id,
        service_id=payload.service_id,
        price=price,
        consultation_type=payload.consultation_type.value,
        specialty=payload.specialty,
        reason_for_visit=payload.reason_for_visit,
        scheduled_at=payload.scheduled_at,
        duration_minutes=payload.duration_minutes,
        status=ConsultationStatus.CONFIRMED,
    )
    db.add(consultation)
    db.commit()
    db.refresh(consultation)

    # Track usage
    if doctor.clinic_id:
        track_consultation(doctor.clinic_id, db)

    if payload.consultation_type == ConsultationType.VIDEO:
        room_name, room_url = _generate_jitsi_room(consultation.id)
        consultation.jitsi_room_name = room_name
        consultation.jitsi_room_url = room_url
        consultation.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(consultation)

    return {
        "consultation": consultation,
        "jitsi_room_url": consultation.jitsi_room_url,
    }


@router.get("/me", response_model=list[ConsultationWithPatient])
def list_my_consultations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not (has_perm(current_user, "consultations.own") or has_perm(current_user, "consultations.manage")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized",
        )

    return (
        db.query(Consultation)
        .options(joinedload(Consultation.patient))
        .filter(Consultation.doctor_id == current_user.id)
        .order_by(Consultation.scheduled_at.asc())
        .all()
    )
