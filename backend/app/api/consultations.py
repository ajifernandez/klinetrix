import os
from datetime import datetime, timedelta
from uuid import uuid4

from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from app.core.config import get_settings
from app.services.video_rooms import new_room_name, set_consultation_video_room
from app.services.patient_access import booking_verify_url, verify_booking_token
from app.features.identity.dependencies import get_current_user
from app.core.permissions import can_access_internal_video, clinic_has_addon, clinic_scoped, ensure_same_clinic, has_perm, require_perm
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
from app.features.identity.memberships import clinical_membership_filter
from app.services import patients as patient_svc
from app.messaging.context import request_id_for
from app.messaging.events import create_event, event_timestamp
from app.messaging.outbox import enqueue_event
from app.services.usage_tracker import track_consultation

router = APIRouter()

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

    return {
        "id": c.id,
        "name": c.name,
        "slug": c.slug,
        "logo_url": c.logo_url,
        "primary_color": c.primary_color,
        "portal": clinic_has_addon(db, c.id, "patient_portal"),
    }


def _generate_video_room(consultation: Consultation) -> None:
    set_consultation_video_room(consultation)


def _generate_jitsi_room(consultation_id: int) -> tuple[str, str]:
    """Legacy helper retained for callers/tests that explicitly request a Jitsi URL."""
    room_name = new_room_name(consultation_id)
    jitsi_domain = os.getenv("JITSI_DOMAIN", "meet.jit.si")
    return room_name, f"https://{jitsi_domain}/{room_name}"


BOOKING_VERIFY_MINUTES = 30


def _expire_unverified(db: Session) -> int:
    """Free the slots of public bookings nobody confirmed in time."""
    expired = (
        db.query(Consultation)
        .filter(
            Consultation.status == ConsultationStatus.PENDING,
            Consultation.verification_expires_at.isnot(None),
            Consultation.verification_expires_at < datetime.utcnow(),
        )
        .with_for_update(skip_locked=True)
        .all()
    )
    for consultation in expired:
        clinic = consultation.clinic
        enqueue_event(
            db,
            create_event(
                event_type="AppointmentCancelled",
                tenant_id=str(consultation.clinic_id),
                request_id=str(uuid4()),
                producer="clinical_management",
                payload={
                    "appointment_id": str(consultation.id),
                    "clinic_name": getattr(clinic, "name", None) or get_settings().APP_BRAND_NAME,
                    "appointment_start_at": event_timestamp(consultation.scheduled_at),
                    "timezone": getattr(clinic, "timezone", None) or "Europe/Madrid",
                    "locale": consultation.patient.preferred_language if consultation.patient else "es",
                },
            ),
        )
        consultation.status = ConsultationStatus.CANCELLED
        consultation.verification_expires_at = None
    if expired:
        db.commit()
    return len(expired)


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
            phone_secondary=payload.patient.phone_secondary,
            preferred_language=payload.patient.preferred_language,
            clinic_id=clinic_id,
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)
    else:
        patient.preferred_language = payload.patient.preferred_language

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

    consultation = Consultation(
        patient_id=patient.id,
        doctor_id=doctor.id,
        clinic_id=clinic_id,
        consultation_type=ConsultationType.IN_PERSON.value,
        specialty=payload.specialty,
        reason_for_visit=payload.reason_for_visit,
        scheduled_at=payload.scheduled_at,
        duration_minutes=payload.duration_minutes,
        status=ConsultationStatus.PENDING,  # becomes CONFIRMED when the patient clicks the emailed link
        verification_expires_at=datetime.utcnow() + timedelta(minutes=BOOKING_VERIFY_MINUTES),
    )
    db.add(consultation)
    db.flush()

    # Keep verification delivery durable with the pending booking transaction.
    clinic_name = membership.clinic.name if membership.clinic else ""
    clinic_timezone = getattr(membership.clinic, "timezone", None) or "Europe/Madrid"
    event = create_event(
        event_type="BookingVerificationRequested",
        tenant_id=str(clinic_id),
        request_id=request_id_for(request),
        producer="clinical_management",
        payload={
            "appointment_id": str(consultation.id),
            "recipient": {
                "email": patient.email,
                "display_name": patient.full_name,
                "preferred_language": patient.preferred_language,
            },
            "clinic_name": clinic_name or get_settings().APP_BRAND_NAME,
            "verification_url": booking_verify_url(
                consultation.id, membership.clinic.slug if membership.clinic else None
            ),
            "expires_at": event_timestamp(consultation.verification_expires_at),
            "appointment_start_at": event_timestamp(consultation.scheduled_at),
            "timezone": clinic_timezone,
            "locale": patient.preferred_language,
        },
    )
    enqueue_event(db, event)
    db.commit()
    db.refresh(consultation)

    return {
        "consultation": consultation,
        "waiting_room_url": None,
        "verification_required": True,
        "patient_email_sent": False,
        "verification_notification_status": "queued",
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
    if c.consultation_type == ConsultationType.VIDEO.value:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if c.status == ConsultationStatus.CONFIRMED:
        return {"status": c.status, "waiting_room_url": None}
    _expire_unverified(db)
    db.refresh(c)
    if c.status != ConsultationStatus.PENDING or c.verification_expires_at is None:
        raise HTTPException(status.HTTP_410_GONE, detail="La reserva ha caducado. Pide una nueva cita.")
    clinic = db.query(Clinic).filter(Clinic.id == c.clinic_id).first()
    doctor = db.query(User).filter(User.id == c.doctor_id).first()
    clinic_name = clinic.name if clinic and clinic.name else get_settings().APP_BRAND_NAME
    clinic_timezone = getattr(clinic, "timezone", None) or "Europe/Madrid"
    request_id = request_id_for(request)
    confirmed_payload = {
        "appointment_id": str(c.id),
        "recipient": {
            "email": c.patient.email,
            "display_name": c.patient.full_name,
            "preferred_language": c.patient.preferred_language,
        },
        "clinic_name": clinic_name,
        "appointment_start_at": event_timestamp(c.scheduled_at),
        "timezone": clinic_timezone,
        "locale": c.patient.preferred_language,
    }
    enqueue_event(
        db,
        create_event(
            event_type="AppointmentConfirmed",
            tenant_id=str(c.clinic_id),
            request_id=request_id,
            producer="clinical_management",
            payload=confirmed_payload,
        ),
    )
    if doctor and doctor.email:
        enqueue_event(
            db,
            create_event(
                event_type="AppointmentStaffNotificationRequested",
                tenant_id=str(c.clinic_id),
                request_id=request_id,
                producer="clinical_management",
                payload={
                    "appointment_id": str(c.id),
                    "recipient": {
                        "email": doctor.email,
                        "display_name": doctor.full_name,
                        "preferred_language": doctor.preferred_language,
                    },
                    "patient_display_name": c.patient.full_name,
                    "specialty": c.specialty or "Medicina general",
                    "clinic_name": clinic_name,
                    "appointment_start_at": event_timestamp(c.scheduled_at),
                    "timezone": clinic_timezone,
                    "locale": doctor.preferred_language,
                },
            ),
        )
    c.status = ConsultationStatus.CONFIRMED
    c.verification_expires_at = None
    c.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(c)
    if c.clinic_id:
        track_consultation(c.clinic_id, db)
    return {"status": c.status, "waiting_room_url": None}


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
    if payload.consultation_type not in {value.value for value in ConsultationType}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid type")
    if payload.consultation_type == ConsultationType.VIDEO:
        from app.core.config import get_settings

        if not can_access_internal_video(current_user):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        if get_settings().VIDEO_PROVIDER == "disabled":
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Esta modalidad de cita no está habilitada.")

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
                phone_secondary=payload.patient.phone_secondary,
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
        consultation_type=payload.consultation_type,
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
    if doctor.clinic_id and consultation.consultation_type != ConsultationType.VIDEO.value:
        track_consultation(doctor.clinic_id, db)

    if payload.consultation_type == ConsultationType.VIDEO:
        _generate_video_room(consultation)
        consultation.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(consultation)

    return {
        "consultation": consultation,
        "waiting_room_url": None,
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

    query = (
        db.query(Consultation)
        .options(joinedload(Consultation.patient))
        .filter(Consultation.doctor_id == current_user.id)
    )
    if not can_access_internal_video(current_user):
        query = query.filter(Consultation.consultation_type != ConsultationType.VIDEO.value)
    return query.order_by(Consultation.scheduled_at.asc()).all()
