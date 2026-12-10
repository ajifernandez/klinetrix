import logging
import os
from datetime import datetime, timedelta

from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from app.services.video_rooms import consultation_video_url, new_room_name, set_consultation_video_room
from app.services.patient_access import booking_verify_url, verify_booking_token, waiting_room_url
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
from app.models.membership import ClinicMembership
from app.services.membership_service import clinical_membership_filter
from app.services import patients as patient_svc
from app.services.email import get_email_service
from app.services.usage_tracker import track_consultation

router = APIRouter()
_logger = logging.getLogger(__name__)

PUBLIC_BOOKINGS_PER_HOUR = int(os.getenv("PUBLIC_BOOKINGS_PER_HOUR", "10"))


def _resolve_public_clinic(db: Session, clinic: str | None) -> Clinic:
    """Public pages pick the clinic by slug or id (?clinic=). Without it, only a single-clinic
    deployment resolves (never guess a tenant when several exist)."""
    q = db.query(Clinic).filter(Clinic.status != "suspended", Clinic.is_active.is_(True))
    if clinic:
        row = q.filter(Clinic.slug == clinic).first() or (
            q.filter(Clinic.id == int(clinic)).first() if clinic.isdigit() else None
        )
    else:
        rows = q.order_by(Clinic.id.asc()).limit(2).all()
        row = rows[0] if len(rows) == 1 else None
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Clinic not found")
    # online booking is part of the "online_booking" add-on: only clinics that have it expose a public page
    if not clinic_has_addon(db, row.id, "online_booking"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserva online no disponible")
    return row


def _public_doctor_membership(db: Session, doctor_id: int, clinic_id: int):
    return (
        db.query(ClinicMembership)
        .join(User, User.id == ClinicMembership.user_id)
        .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
        .filter(
            ClinicMembership.user_id == doctor_id,
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
            Clinic.status != "suspended",
            Clinic.is_active.is_(True),
        )
        .first()
    )


@router.get("/public/doctors", response_model=list[PublicDoctor])
def list_public_doctors(clinic: str | None = None, db: Session = Depends(get_db)):
    c = _resolve_public_clinic(db, clinic)
    doctors = (
        db.query(User)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(ClinicMembership.clinic_id == c.id, ClinicMembership.status == "active")
        .filter(clinical_membership_filter())
        .filter(User.is_active.is_(True))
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
    from app.core.config import get_settings

    return {
        "id": c.id,
        "name": c.name,
        "slug": c.slug,
        "logo_url": c.logo_url,
        "primary_color": c.primary_color,
        "video_consultation_available": (
            get_settings().VIDEO_PROVIDER != "disabled"
            and clinic_has_addon(db, c.id, "video_consultation")
        ),
    }


def _generate_video_room(consultation: Consultation) -> None:
    set_consultation_video_room(consultation)


def _generate_jitsi_room(consultation_id: int) -> tuple[str, str]:
    """Legacy helper retained for callers/tests that explicitly request a Jitsi URL."""
    room_name = new_room_name(consultation_id)
    jitsi_domain = os.getenv("JITSI_DOMAIN", "meet.jit.si")
    return room_name, f"https://{jitsi_domain}/{room_name}"


BOOKING_VERIFY_MINUTES = 30


def _expire_unverified(db: Session) -> None:
    """Free the slots of public bookings nobody confirmed in time."""
    n = (db.query(Consultation)
         .filter(Consultation.status == ConsultationStatus.PENDING,
                 Consultation.verification_expires_at.isnot(None),
                 Consultation.verification_expires_at < datetime.utcnow())
         .update({"status": ConsultationStatus.CANCELLED, "verification_expires_at": None}, synchronize_session=False))
    if n:
        db.commit()


@router.post("/public/book", response_model=PublicBookingResponse)
def public_book_consultation(payload: PublicBookingCreate, request: Request, db: Session = Depends(get_db)):
    if not payload.accept_privacy:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Debes aceptar el tratamiento de datos (RGPD)")
    from app.services.redis_store import store

    ip = request.client.host if request.client else "unknown"
    if store.increment_with_expiry(f"public_book:{ip}", ttl=3600) > PUBLIC_BOOKINGS_PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="Demasiadas reservas. Inténtalo más tarde.")
    doctor = db.query(User).filter(User.id == payload.doctor_id, User.is_active.is_(True)).first()
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Doctor not found"
        )

    clinic_id = payload.clinic_id or doctor.clinic_id
    if not clinic_id:
        candidates = db.query(ClinicMembership.clinic_id).filter(
            ClinicMembership.user_id == doctor.id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
        ).all()
        if len(candidates) != 1:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="clinic_id is required for this doctor")
        clinic_id = candidates[0][0]
    membership = _public_doctor_membership(db, doctor.id, clinic_id)
    if not membership:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")

    if not clinic_has_addon(db, clinic_id, "online_booking"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserva online no disponible")
    _expire_unverified(db)  # lapsed unconfirmed bookings must not block the slot
    assert_free(
        db,
        doctor.id,
        payload.scheduled_at,
        payload.duration_minutes,
        clinic_id=clinic_id,
    )

    patient = patient_svc.find_by_email(db, clinic_id, payload.patient.email)
    if not patient:
        patient = Patient(
            full_name=payload.patient.full_name,
            email=payload.patient.email,
            phone=payload.patient.phone,
            clinic_id=clinic_id,
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)

    # Consultations are unlimited on every plan (licences are what is priced)
    from app.models.consent import PatientConsent

    already = db.query(PatientConsent).filter(
        PatientConsent.patient_id == patient.id,
        PatientConsent.consent_type == "data_processing",
        PatientConsent.is_active.is_(True),
    ).first()
    if not already:
        db.add(PatientConsent(
            patient_id=patient.id, clinic_id=clinic_id, consent_type="data_processing",
            version="1.0", is_active=True, consented_at=datetime.utcnow(),
            notes="Aceptado en la reserva online",
        ))
        db.commit()

    from app.core.config import get_settings

    has_video = (
        get_settings().VIDEO_PROVIDER != "disabled"
        and clinic_has_addon(db, clinic_id, "video_consultation")
    )
    consultation = Consultation(
        patient_id=patient.id,
        doctor_id=doctor.id,
        clinic_id=clinic_id,
        consultation_type=ConsultationType.VIDEO.value if has_video else ConsultationType.IN_PERSON.value,
        specialty=payload.specialty,
        reason_for_visit=payload.reason_for_visit,
        scheduled_at=payload.scheduled_at,
        duration_minutes=payload.duration_minutes,
        status=ConsultationStatus.PENDING,  # becomes CONFIRMED when the patient clicks the emailed link
        verification_expires_at=datetime.utcnow() + timedelta(minutes=BOOKING_VERIFY_MINUTES),
    )
    db.add(consultation)
    db.commit()
    db.refresh(consultation)

    # The booking only counts once the patient proves the email is theirs (double opt-in).
    clinic_name = membership.clinic.name if membership.clinic else ""
    email_sent = False
    try:
        delivery = get_email_service().send_booking_verification(
            patient.email,
            patient.full_name,
            consultation,
            booking_verify_url(consultation.id),
            clinic_name=clinic_name,
        )
        email_sent = bool(delivery.get("success", True)) if isinstance(delivery, dict) else delivery is not False
    except Exception:  # noqa: BLE001
        _logger.exception(
            "Booking verification email failed for consultation %s", consultation.id
        )

    if not email_sent:
        _logger.warning(
            "Booking verification email was not delivered for consultation %s",
            consultation.id,
        )
        consultation.status = ConsultationStatus.CANCELLED
        consultation.verification_expires_at = None
        db.commit()

    return {
        "consultation": consultation,
        "waiting_room_url": None,
        "verification_required": True,
        "patient_email_sent": email_sent,
    }


class PublicBookingConfirm(BaseModel):
    id: int
    t: str


@router.post("/public/confirm")
def public_confirm_booking(payload: PublicBookingConfirm, request: Request, db: Session = Depends(get_db)):
    """Patient clicked the emailed link: confirm the booking (idempotent), then send the confirmation + notify the doctor."""
    from app.services.redis_store import store

    ip = request.client.host if request.client else "unknown"
    if store.increment_with_expiry(f"public_confirm:{ip}", ttl=3600) > 30:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="Demasiados intentos")
    c = db.query(Consultation).filter(Consultation.id == payload.id).first()
    if not c or not verify_booking_token(payload.id, payload.t):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")  # same answer for unknown id and bad token
    if c.status == ConsultationStatus.CONFIRMED:
        return {"status": c.status, "waiting_room_url": waiting_room_url(c.id) if consultation_video_url(c) else None}
    _expire_unverified(db)
    db.refresh(c)
    if c.status != ConsultationStatus.PENDING or c.verification_expires_at is None:
        raise HTTPException(status.HTTP_410_GONE, detail="La reserva ha caducado. Pide una nueva cita.")
    if c.consultation_type == ConsultationType.VIDEO.value:
        from app.core.config import get_settings

        if not clinic_has_addon(db, c.clinic_id, "video_consultation"):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
        if get_settings().VIDEO_PROVIDER == "disabled":
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="La videoconsulta no está disponible")

    c.status = ConsultationStatus.CONFIRMED
    c.verification_expires_at = None
    if c.consultation_type == ConsultationType.VIDEO.value and clinic_has_addon(db, c.clinic_id, "video_consultation"):
        _generate_video_room(c)
    c.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(c)
    if c.clinic_id:
        track_consultation(c.clinic_id, db)

    clinic = db.query(Clinic).filter(Clinic.id == c.clinic_id).first()
    svc = get_email_service()
    try:
        svc.send_consultation_confirmation(c.patient.email, c.patient.full_name, c, clinic_name=clinic.name if clinic else "")
    except Exception:  # noqa: BLE001
        _logger.exception("Patient confirmation email failed for consultation %s", c.id)
    try:
        doctor = db.query(User).filter(User.id == c.doctor_id).first()
        if doctor and hasattr(svc, "send_doctor_notification"):
            svc.send_doctor_notification(doctor.email, doctor.full_name, c)
    except Exception:  # noqa: BLE001
        _logger.exception("Doctor booking email failed for consultation %s", c.id)
    return {"status": c.status, "waiting_room_url": waiting_room_url(c.id) if consultation_video_url(c) else None}


@router.get("/public/availability")
def public_availability(doctor_id: int, day: str, clinic_id: int | None = None, db: Session = Depends(get_db)):
    """Free slots of a doctor on a day (public booking page)."""
    doctor = db.query(User).filter(User.id == doctor_id, User.is_active.is_(True)).first()
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    clinic_id = clinic_id or doctor.clinic_id
    if not clinic_id:
        candidates = db.query(ClinicMembership.clinic_id).filter(
            ClinicMembership.user_id == doctor.id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
        ).all()
        if len(candidates) != 1:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="clinic_id is required for this doctor")
        clinic_id = candidates[0][0]
    if not _public_doctor_membership(db, doctor.id, clinic_id) or not clinic_has_addon(db, clinic_id, "online_booking"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    _expire_unverified(db)
    try:
        d = datetime.strptime(day, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid day")
    return {"slots": compute_slots(db, doctor, d, clinic_id=clinic_id)}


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
    if payload.consultation_type == ConsultationType.VIDEO:
        from app.core.config import get_settings

        if get_settings().VIDEO_PROVIDER == "disabled":
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="La videoconsulta no está disponible")
        if not clinic_has_addon(db, current_user.clinic_id, "video_consultation"):
            raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="La videoconsulta es un add-on no contratado")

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

    # Consultations are unlimited on every plan (licences are what is priced)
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
        _generate_video_room(consultation)
        consultation.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(consultation)

    return {
        "consultation": consultation,
        "waiting_room_url": waiting_room_url(consultation.id) if consultation_video_url(consultation) else None,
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
