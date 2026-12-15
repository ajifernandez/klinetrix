"""Weekly agenda: range query for the calendar grid, conflict-free create/move, free slots."""
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.permissions import can_access_internal_video, clinic_has_addon, clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.core.clinic_config import clinic_has_module
from app.db.session import get_db
from app.messaging.context import request_id_for
from app.messaging.events import create_event, event_timestamp
from app.messaging.outbox import enqueue_event
from app.models.clinic import Clinic
from app.models.clinic_ops import ClinicService, PatientInvoice
from app.models.consultation import Consultation, ConsultationStatus
from app.models.extras import AgendaBlock
from app.models.user import Patient, User
from app.features.identity.memberships import clinical_membership_filter
from app.schemas.patient_phone import PhoneNumber, validate_patient_phone_pair
from app.services import patients as patient_svc
from app.services.video_rooms import consultation_video_provider

router = APIRouter()
_agenda = require_perm("consultations.manage", "consultations.own")
INACTIVE = (ConsultationStatus.CANCELLED.value, ConsultationStatus.NO_SHOW.value)
TYPES = {"in_person", "phone", "video"}


def clinic_hours(db: Session, clinic_id: int | None) -> dict:
    c = db.query(Clinic).filter(Clinic.id == clinic_id).first() if clinic_id else None
    return {
        "start_hour": (c.agenda_start_hour if c and c.agenda_start_hour is not None else 8),
        "end_hour": (c.agenda_end_hour if c and c.agenda_end_hour is not None else 21),
        "slot_minutes": (c.slot_minutes if c and c.slot_minutes else 30),
    }


def _end(c: Consultation) -> datetime:
    return c.scheduled_at + timedelta(minutes=c.duration_minutes or 30)


def _naive_utc(value: datetime) -> datetime:
    """Normalize API datetimes to UTC-naive values used by the database columns."""
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def assert_free(db: Session, doctor_id: int, start: datetime, minutes: int, ignore_id: int | None = None, allow_overlap: bool = False, clinic_id: int | None = None) -> None:
    """409 if the doctor already has an active appointment overlapping [start, start+minutes).
    allow_overlap = deliberate double-booking ("encaje"); blocked time (holidays, lunch) still refuses."""
    start = _naive_utc(start)
    end = start + timedelta(minutes=minutes)
    doc = db.query(User).filter(User.id == doctor_id).first()
    blk = _blocked(db, clinic_id if clinic_id is not None else (doc.clinic_id if doc else None), doctor_id, start, end)
    if blk:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Franja bloqueada ({blk.reason or 'no disponible'}) de {blk.start:%H:%M} a {blk.end:%H:%M}")
    if allow_overlap:
        return
    day = datetime(start.year, start.month, start.day)
    rows = (
        db.query(Consultation)
        .filter(Consultation.doctor_id == doctor_id, Consultation.scheduled_at >= day - timedelta(hours=1),
                Consultation.scheduled_at < day + timedelta(days=1, hours=1),
                Consultation.consultation_type != "video",
                Consultation.status.notin_(INACTIVE))
        .all()
    )
    for c in rows:
        if c.id != ignore_id and c.scheduled_at < end and _end(c) > start:
            raise HTTPException(status.HTTP_409_CONFLICT, detail=f"El médico ya tiene una cita a las {c.scheduled_at:%H:%M}")


def _blocked(db: Session, clinic_id: int | None, doctor_id: int, start: datetime, end: datetime) -> AgendaBlock | None:
    return (
        db.query(AgendaBlock)
        .filter(AgendaBlock.clinic_id == clinic_id, (AgendaBlock.doctor_id == doctor_id) | (AgendaBlock.doctor_id.is_(None)),
                AgendaBlock.start < end, AgendaBlock.end > start)
        .first()
    )


def _utc_iso(dt: datetime) -> str:
    """Return ISO string with explicit UTC offset so the frontend (JS) treats it as UTC."""
    from datetime import timezone as tz
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz.utc)
    return dt.isoformat()


def _item(c: Consultation, invoiced: set[int], invoice_summaries: dict[int, dict] | None = None) -> dict:
    from app.services.video_rooms import consultation_video_url

    p = c.payment
    invoice_summary = (invoice_summaries or {}).get(c.id, {})
    return {
        "id": c.id, "doctor_id": c.doctor_id, "doctor_name": c.doctor.full_name if c.doctor else None,
        "patient_id": c.patient_id, "patient_name": c.patient.full_name if c.patient else None,
        "patient_phone": c.patient.phone if c.patient else None,
        "patient_phone_secondary": c.patient.phone_secondary if c.patient else None,
        "start": _utc_iso(c.scheduled_at), "end": _utc_iso(_end(c)), "duration": c.duration_minutes or 30,
        "status": c.status, "type": c.consultation_type, "specialty": c.specialty, "reason": c.reason_for_visit,
        "price": float(c.price) if c.price is not None else None, "service_id": c.service_id,
        "chair_id": c.chair_id, "location_id": c.location_id,
        "payment_method": p.method if p else None,
        "payment_reference": p.payment_reference if p else None,
        "payment_status": p.status if p else None,
        "invoice_count": invoice_summary.get("count", 0),
        "invoice_collected_amount": invoice_summary.get("collected", 0.0),
        "invoice_balance_due": invoice_summary.get("balance_due", 0.0),
        "remind_whatsapp": bool(c.remind_whatsapp), "invoiced": c.id in invoiced,
        "room_url": consultation_video_url(c),
    }


@router.get("/", include_in_schema=False)  # nginx adds the trailing slash to single-segment paths
@router.get("")
def week(
    start: date = Query(..., alias="from"),
    end: date = Query(..., alias="to"),
    doctor_id: int | None = None,
    chair_id: int | None = None,
    location_id: int | None = None,
    specialty: str | None = None,
    own: bool = Query(False, description="If true, show only current user's appointments even if they have manage permission"),
    user: User = Depends(_agenda),
    db: Session = Depends(get_db),
):
    """Appointments between two dates (inclusive) + grid config + doctors that can be shown.
    `specialty` narrows doctors and appointments to that specialty (reception/owner filter).
    `own` forces own-doctor-only view even for users with consultations.manage."""
    if (end - start).days > 45:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Range too large")
    own_only = own or not has_perm(user, "consultations.manage")
    q = clinic_scoped(db.query(Consultation), Consultation, user).options(
        joinedload(Consultation.patient), joinedload(Consultation.doctor), joinedload(Consultation.payment)
    ).filter(Consultation.scheduled_at >= datetime(start.year, start.month, start.day),
             Consultation.scheduled_at < datetime(end.year, end.month, end.day) + timedelta(days=1))
    if not can_access_internal_video(user):
        q = q.filter(Consultation.consultation_type != "video")
    if own_only:
        q = q.filter(Consultation.doctor_id == user.id)
    elif doctor_id:
        q = q.filter(Consultation.doctor_id == doctor_id)
    if specialty and not own_only:
        spec_ids = [u.id for u in clinic_scoped(db.query(User), User, user).filter(User.specialty == specialty).all()]
        q = q.filter(Consultation.doctor_id.in_(spec_ids or [0]))
    if chair_id:
        q = q.filter(Consultation.chair_id == chair_id)
    if location_id:
        q = q.filter(Consultation.location_id == location_id)
    rows = q.order_by(Consultation.scheduled_at).all()
    invoice_summaries: dict[int, dict] = {}
    if rows:
        invoice_rows = db.query(PatientInvoice).options(
            joinedload(PatientInvoice.insurance_collections),
        ).filter(
            PatientInvoice.consultation_id.in_([row.id for row in rows]),
            PatientInvoice.status != "cancelled",
        ).all()
        for invoice in invoice_rows:
            if invoice.payer_type == "insurer":
                collected = sum((float(receipt.amount) for receipt in invoice.insurance_collections), 0.0)
                if collected == 0 and invoice.status == "paid":
                    collected = float(invoice.total)
            else:
                collected = float(invoice.total) if invoice.status == "paid" else 0.0
            summary = invoice_summaries.setdefault(invoice.consultation_id, {
                "count": 0, "collected": 0.0, "balance_due": 0.0,
            })
            summary["count"] += 1
            summary["collected"] += collected
            summary["balance_due"] += max(float(invoice.total) - collected, 0.0)
    invoiced = set(invoice_summaries)
    from app.models.membership import ClinicMembership

    docs_q = (
        db.query(User)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(
            ClinicMembership.clinic_id == user.clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
        )
    )
    if own_only:
        docs_q = docs_q.filter(User.id == user.id)
    all_specialties = sorted({d.specialty for d in docs_q.all() if d.specialty})
    if specialty and not own_only:
        docs_q = docs_q.filter(User.specialty == specialty)
    addons = {
        "whatsapp": clinic_has_addon(db, user.clinic_id, "whatsapp_reminders"),
        "calendar": clinic_has_addon(db, user.clinic_id, "calendar_sync"),
    }
    if can_access_internal_video(user):
        from app.core.config import get_settings

        addons["video"] = get_settings().VIDEO_PROVIDER != "disabled"
    clinic = db.query(Clinic).filter(Clinic.id == user.clinic_id).first()
    dental_resources_enabled = clinic_has_module(clinic, "agenda_by_chair")
    multi_site_enabled = clinic_has_module(clinic, "multi_site")
    from app.models.dental import ClinicLocation, DentalChair

    chairs = []
    locations = []
    if dental_resources_enabled or multi_site_enabled:
        locations = [
            {"id": row.id, "name": row.name}
            for row in db.query(ClinicLocation).filter(
                ClinicLocation.clinic_id == user.clinic_id,
                ClinicLocation.is_active.is_(True),
            ).order_by(ClinicLocation.name).all()
        ]
        if dental_resources_enabled:
            chairs = [
                {"id": row.id, "name": row.name, "location_id": row.location_id,
                 "location_name": row.location.name if row.location else None}
                for row in db.query(DentalChair).options(joinedload(DentalChair.location)).filter(
                    DentalChair.clinic_id == user.clinic_id,
                    DentalChair.is_active.is_(True),
                ).order_by(DentalChair.name).all()
            ]
    return {
        "specialties": all_specialties,
        "config": clinic_hours(db, user.clinic_id),
        "addons": addons,
        "doctors": [{"id": d.id, "name": d.full_name, "specialty": d.specialty} for d in docs_q.order_by(User.full_name).all()],
        "items": [_item(r, invoiced, invoice_summaries) for r in rows],
        "locations": locations,
        "chairs": chairs,
        "blocks": [
            {"id": b.id, "doctor_id": b.doctor_id, "start": _utc_iso(b.start), "end": _utc_iso(b.end), "reason": b.reason}
            for b in clinic_scoped(db.query(AgendaBlock), AgendaBlock, user)
            .filter(AgendaBlock.start < datetime(end.year, end.month, end.day) + timedelta(days=1),
                    AgendaBlock.end > datetime(start.year, start.month, start.day))
            .filter((AgendaBlock.doctor_id == user.id) | (AgendaBlock.doctor_id.is_(None)) if own_only else (AgendaBlock.id > 0))
            .all()
            if not doctor_id or b.doctor_id in (None, doctor_id)
        ],
    }


@router.get("/search")
def search_appointments(
    q: str = Query(..., min_length=2, max_length=60),
    specialty: str | None = None,
    doctor_id: int | None = None,
    own: bool = Query(False),
    user: User = Depends(_agenda),
    db: Session = Depends(get_db),
):
    """Find appointments by patient (name, phone, e-mail), doctor or reason, across all dates (-1y .. +1y).
    Patient fields are encrypted, so matching is done in Python after tenant scoping.
    ponytail: scans one year of the clinic's appointments; add an indexed search table past ~100k rows."""
    now = datetime.utcnow()
    rows = (
        clinic_scoped(db.query(Consultation), Consultation, user)
        .options(joinedload(Consultation.patient), joinedload(Consultation.doctor))
        .filter(Consultation.scheduled_at >= now - timedelta(days=365), Consultation.scheduled_at <= now + timedelta(days=365))
    )
    if not can_access_internal_video(user):
        rows = rows.filter(Consultation.consultation_type != "video")
    search_own = own or not has_perm(user, "consultations.manage")
    if search_own:
        rows = rows.filter(Consultation.doctor_id == user.id)
    elif doctor_id:
        rows = rows.filter(Consultation.doctor_id == doctor_id)
    term = q.strip().lower()
    out = []
    for c in rows.order_by(Consultation.scheduled_at.desc()).all():
        if specialty and (c.doctor.specialty if c.doctor else None) != specialty:
            continue
        hay = " ".join(filter(None, [c.patient.full_name if c.patient else "", c.patient.phone if c.patient else "",
                                     c.patient.phone_secondary if c.patient else "",
                                     c.patient.email if c.patient else "", c.doctor.full_name if c.doctor else "", c.reason_for_visit]))
        if term in hay.lower():
            out.append({"id": c.id, "start": _utc_iso(c.scheduled_at), "patient_id": c.patient_id,
                        "patient_name": c.patient.full_name if c.patient else None, "doctor_id": c.doctor_id,
                        "doctor_name": c.doctor.full_name if c.doctor else None, "specialty": c.doctor.specialty if c.doctor else c.specialty,
                        "status": c.status, "reason": c.reason_for_visit})
        if len(out) >= 40:
            break
    return {"results": out}


class NewAppointment(BaseModel):
    doctor_id: int | None = None
    patient_id: int | None = None
    patient_name: str | None = None  # quick create when the patient is not registered yet
    patient_email: str | None = None
    patient_phone: PhoneNumber = None
    patient_phone_secondary: PhoneNumber = None
    start: datetime
    duration: int | None = Field(None, ge=5, le=480)
    service_id: int | None = None
    location_id: int | None = None
    chair_id: int | None = None
    type: str = "in_person"
    reason: str | None = None
    remind_whatsapp: bool = False
    overlap: bool = False   # allow stacking on top of another appointment
    payment_method: str | None = None  # deprecated: a payment must be registered against an invoice

    @model_validator(mode="after")
    def validate_patient_phones(self):
        validate_patient_phone_pair(self.patient_phone, self.patient_phone_secondary)
        return self


class MoveAppointment(BaseModel):
    doctor_id: int | None = None
    start: datetime | None = None
    duration: int | None = Field(None, ge=5, le=480)
    location_id: int | None = None
    chair_id: int | None = None
    status: str | None = None
    reason: str | None = None
    remind_whatsapp: bool | None = None
    overlap: bool = False


def _check_type(db: Session, user: User, t: str) -> None:
    if t not in TYPES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid type")
    if t == "video":
        if not can_access_internal_video(user):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
        if get_settings().VIDEO_PROVIDER == "disabled":
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Esta modalidad de cita no está habilitada.")


def _check_wa(db: Session, user: User, flag: bool) -> None:
    if flag and not clinic_has_addon(db, user.clinic_id, "whatsapp_reminders"):
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, detail="Los recordatorios WhatsApp son un add-on no contratado")


def _clinic_doctors(db: Session, clinic_id: int):
    from app.models.membership import ClinicMembership

    return (
        db.query(User)
        .join(ClinicMembership, ClinicMembership.user_id == User.id)
        .filter(
            ClinicMembership.clinic_id == clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
        )
    )


def _validate_dental_resources(
    db: Session,
    clinic_id: int,
    location_id: int | None,
    chair_id: int | None,
) -> tuple[int | None, int | None]:
    if location_id is None and chair_id is None:
        return None, None
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if chair_id is not None and not clinic_has_module(clinic, "agenda_by_chair"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if location_id is not None and not (
        clinic_has_module(clinic, "multi_site") or clinic_has_module(clinic, "agenda_by_chair")
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    from app.models.dental import ClinicLocation, DentalChair

    if chair_id is not None:
        chair = db.query(DentalChair).filter(
            DentalChair.id == chair_id,
            DentalChair.clinic_id == clinic_id,
            DentalChair.is_active.is_(True),
        ).first()
        if not chair:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
        if location_id is not None and location_id != chair.location_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="El sillón no pertenece a la sede seleccionada.")
        location_id = chair.location_id
    if location_id is not None and not db.query(ClinicLocation).filter(
        ClinicLocation.id == location_id,
        ClinicLocation.clinic_id == clinic_id,
        ClinicLocation.is_active.is_(True),
    ).first():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return location_id, chair_id


def _assert_chair_free(
    db: Session,
    clinic_id: int,
    chair_id: int | None,
    start: datetime,
    minutes: int,
    ignore_id: int | None = None,
) -> None:
    if chair_id is None:
        return
    start = _naive_utc(start)
    end = start + timedelta(minutes=minutes)
    rows = db.query(Consultation).filter(
        Consultation.clinic_id == clinic_id,
        Consultation.chair_id == chair_id,
        Consultation.status.notin_(INACTIVE),
        Consultation.consultation_type != "video",
        Consultation.scheduled_at >= start - timedelta(minutes=480),
        Consultation.scheduled_at < end,
    ).all()
    for row in rows:
        if row.id != ignore_id and row.scheduled_at < end and _end(row) > start:
            raise HTTPException(status.HTTP_409_CONFLICT, detail=f"El sillón ya tiene una cita a las {row.scheduled_at:%H:%M}")


@router.post("/appointments", status_code=201)
def create(p: NewAppointment, user: User = Depends(_agenda), db: Session = Depends(get_db)):
    from app.services.usage_tracker import track_consultation

    doctor_id = p.doctor_id if has_perm(user, "consultations.manage") else user.id
    doctor = _clinic_doctors(db, user.clinic_id).filter(User.id == doctor_id).first()
    if not doctor:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Doctor not found")
    _check_type(db, user, p.type)
    is_video = p.type == "video"
    remind_whatsapp = bool(p.remind_whatsapp and not is_video)
    payment_method = p.payment_method if not is_video else None
    if payment_method:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Emite una factura antes de registrar el cobro.",
        )
    if not is_video:
        _check_wa(db, user, remind_whatsapp)

    svc = clinic_scoped(db.query(ClinicService), ClinicService, user).filter(ClinicService.id == p.service_id).first() if p.service_id else None
    location_id, chair_id = _validate_dental_resources(
        db, user.clinic_id, p.location_id, p.chair_id
    )
    if is_video and (location_id is not None or chair_id is not None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Esta cita no admite gabinete asignado.")

    patient = None
    if p.patient_id:
        patient = clinic_scoped(db.query(Patient), Patient, user).filter(Patient.id == p.patient_id).first()
    elif p.patient_name and p.patient_email:
        patient = patient_svc.find_by_email(db, user.clinic_id, p.patient_email) or Patient(
            full_name=p.patient_name, email=p.patient_email, phone=p.patient_phone,
            phone_secondary=p.patient_phone_secondary, clinic_id=user.clinic_id)
        db.add(patient)
        db.flush()
    if not patient:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Patient not provided")

    minutes = p.duration or (svc.duration_minutes if svc else None) or clinic_hours(db, user.clinic_id)["slot_minutes"]
    assert_free(db, doctor.id, p.start, minutes, allow_overlap=p.overlap, clinic_id=user.clinic_id)
    _assert_chair_free(db, user.clinic_id, chair_id, p.start, minutes)

    c = Consultation(
        patient_id=patient.id, doctor_id=doctor.id, clinic_id=user.clinic_id, consultation_type=p.type,
        specialty=doctor.specialty or "Medicina general", reason_for_visit=p.reason, scheduled_at=_naive_utc(p.start),
        duration_minutes=minutes, status=ConsultationStatus.CONFIRMED.value, service_id=svc.id if svc else None,
        price=svc.price if svc and not is_video else None, remind_whatsapp=remind_whatsapp,
        location_id=location_id, chair_id=chair_id,
    )
    db.add(c)
    db.commit()
    db.refresh(c)

    if p.type == "video":
        from app.services.video_rooms import set_consultation_video_room

        set_consultation_video_room(c)
        db.commit()
    if user.clinic_id and c.consultation_type != "video":
        track_consultation(user.clinic_id, db)
    return _item(c, set())


@router.patch("/appointments/{cid}")
def move(
    cid: int,
    p: MoveAppointment,
    request: Request,
    user: User = Depends(_agenda),
    db: Session = Depends(get_db),
):
    c = ensure_same_clinic(db.query(Consultation).options(joinedload(Consultation.patient), joinedload(Consultation.doctor))
                           .filter(Consultation.id == cid).first(), user)
    if c.consultation_type == "video" and not can_access_internal_video(user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    old_status = c.status
    old_start = c.scheduled_at
    old_doctor_id = c.doctor_id
    old_doctor_name = c.doctor.full_name if c.doctor else ""
    manage = has_perm(user, "consultations.manage")
    if not manage and c.doctor_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
    data = p.model_dump(exclude_unset=True)
    if not manage and ("chair_id" in data or "location_id" in data):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
    if data.get("start") is not None:
        data["start"] = _naive_utc(data["start"])
    if "status" in data and data["status"] not in {s.value for s in ConsultationStatus}:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Invalid status")
    if "remind_whatsapp" in data:
        if c.consultation_type == "video":
            data["remind_whatsapp"] = False
        else:
            _check_wa(db, user, bool(data["remind_whatsapp"]))
    if data.get("doctor_id") and data["doctor_id"] != c.doctor_id:
        if not manage:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
        d = _clinic_doctors(db, user.clinic_id).filter(User.id == data["doctor_id"]).first()
        if not d:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Doctor not found")
    new_doc = data.get("doctor_id") or c.doctor_id
    new_start = data.get("start") or c.scheduled_at
    new_len = data.get("duration") or c.duration_minutes or 30
    new_chair_id = data.get("chair_id", c.chair_id)
    new_location_id = data.get("location_id", c.location_id)
    if "chair_id" in data or "location_id" in data:
        if (
            "location_id" in data
            and "chair_id" not in data
            and new_location_id != c.location_id
        ):
            new_chair_id = None
        if "chair_id" in data and data["chair_id"] is None and "location_id" not in data:
            new_location_id = None
        new_location_id, new_chair_id = _validate_dental_resources(
            db, user.clinic_id, new_location_id, new_chair_id
        )
    if c.consultation_type == "video" and (new_location_id is not None or new_chair_id is not None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Esta cita no admite gabinete asignado.")
    final_status = data.get("status", c.status)
    if final_status not in INACTIVE and (new_doc, new_start, new_len) != (c.doctor_id, c.scheduled_at, c.duration_minutes or 30):
        assert_free(db, new_doc, new_start, new_len, ignore_id=c.id, allow_overlap=p.overlap, clinic_id=user.clinic_id)
    if final_status not in INACTIVE and (
        (new_start, new_len, new_chair_id) != (c.scheduled_at, c.duration_minutes or 30, c.chair_id)
    ):
        _assert_chair_free(db, user.clinic_id, new_chair_id, new_start, new_len, ignore_id=c.id)
    c.doctor_id, c.scheduled_at, c.duration_minutes = new_doc, new_start, new_len
    c.location_id, c.chair_id = new_location_id, new_chair_id
    if "status" in data:
        c.status = data["status"]
        if data["status"] == ConsultationStatus.IN_PROGRESS.value and not c.started_at:
            c.started_at = datetime.utcnow()
        if data["status"] == ConsultationStatus.COMPLETED.value and not c.ended_at:
            c.ended_at = datetime.utcnow()
    if final_status in {
        ConsultationStatus.COMPLETED.value,
        ConsultationStatus.CANCELLED.value,
        ConsultationStatus.NO_SHOW.value,
    } and c.video_room_name and consultation_video_provider(c) == "livekit":
        try:
            from app.services.livekit_video import close_livekit_room

            close_livekit_room(c.video_room_name)
        except Exception as exc:  # noqa: BLE001
            import logging

            logging.getLogger(__name__).warning("Could not close LiveKit room (%s)", type(exc).__name__)
            db.rollback()
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="No se pudo cerrar la sala de vídeo")
    if final_status in {
        ConsultationStatus.COMPLETED.value,
        ConsultationStatus.CANCELLED.value,
        ConsultationStatus.NO_SHOW.value,
    }:
        c.video_provider = None
        c.video_room_name = None
        c.jitsi_room_name = None
        c.jitsi_room_url = None
    elif old_status in {
        ConsultationStatus.COMPLETED.value,
        ConsultationStatus.CANCELLED.value,
        ConsultationStatus.NO_SHOW.value,
    } and c.consultation_type == "video":
        from app.services.video_rooms import set_consultation_video_room

        set_consultation_video_room(c)
    if "reason" in data:
        c.reason_for_visit = data["reason"]
    if "remind_whatsapp" in data:
        c.remind_whatsapp = bool(data["remind_whatsapp"])
        if c.remind_whatsapp:
            c.reminder_24h_sent_at = c.reminder_1h_sent_at = None
    clinic = c.clinic
    clinic_name = getattr(clinic, "name", None) or get_settings().APP_BRAND_NAME
    clinic_timezone = getattr(clinic, "timezone", None) or "Europe/Madrid"
    recipient = (
        {
            "email": c.patient.email,
            "display_name": c.patient.full_name,
            "preferred_language": c.patient.preferred_language,
        }
        if c.patient and c.patient.email
        else None
    )
    request_id = request_id_for(request)
    if final_status == ConsultationStatus.CANCELLED.value and old_status != final_status:
        event_payload = {
            "appointment_id": str(c.id),
            "clinic_name": clinic_name,
            "appointment_start_at": event_timestamp(old_start),
            "timezone": clinic_timezone,
            "locale": c.patient.preferred_language if c.patient else "es",
        }
        if recipient:
            event_payload["recipient"] = recipient
        enqueue_event(
            db,
            create_event(
                event_type="AppointmentCancelled",
                tenant_id=str(c.clinic_id),
                request_id=request_id,
                producer="clinical_management",
                actor_user_id=str(user.id),
                payload=event_payload,
            ),
        )
    elif (
        final_status == ConsultationStatus.CONFIRMED.value
        and old_status == ConsultationStatus.PENDING.value
        and recipient
    ):
        enqueue_event(
            db,
            create_event(
                event_type="AppointmentConfirmed",
                tenant_id=str(c.clinic_id),
                request_id=request_id,
                producer="clinical_management",
                actor_user_id=str(user.id),
                payload={
                    "appointment_id": str(c.id),
                    "recipient": recipient,
                    "clinic_name": clinic_name,
                    "appointment_start_at": event_timestamp(c.scheduled_at),
                    "timezone": clinic_timezone,
                    "locale": c.patient.preferred_language if c.patient else "es",
                },
            ),
        )
    elif (new_start != old_start or new_doc != old_doctor_id) and final_status not in INACTIVE:
        event_payload = {
            "appointment_id": str(c.id),
            "clinic_name": clinic_name,
            "previous_start_at": event_timestamp(old_start),
            "new_start_at": event_timestamp(new_start),
            "timezone": clinic_timezone,
            "locale": c.patient.preferred_language if c.patient else "es",
        }
        if recipient:
            event_payload["recipient"] = recipient
        if new_doc != old_doctor_id:
            new_doctor = db.query(User).filter(User.id == new_doc).first()
            event_payload["previous_doctor_name"] = old_doctor_name or "Profesional"
            event_payload["new_doctor_name"] = (
                new_doctor.full_name if new_doctor else "Profesional"
            )
        enqueue_event(
            db,
            create_event(
                event_type="AppointmentRescheduled",
                tenant_id=str(c.clinic_id),
                request_id=request_id,
                producer="clinical_management",
                actor_user_id=str(user.id),
                payload=event_payload,
            ),
        )
        c.email_reminder_24h_sent_at = None
        c.email_reminder_24h_queued_at = None
        c.reminder_24h_sent_at = None
        c.reminder_24h_queued_at = None
        c.reminder_1h_sent_at = None
        c.reminder_1h_queued_at = None
        c.whatsapp_last_sent_at = None
        c.whatsapp_last_queued_at = None
    db.commit()
    db.refresh(c)
    return _item(c, set())


@router.get("/free-slots")
def free_slots(
    doctor_id: int, day: date, minutes: int | None = None,
    user: User = Depends(_agenda), db: Session = Depends(get_db),
):
    doctor = _clinic_doctors(db, user.clinic_id).filter(User.id == doctor_id).first()
    if not doctor:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return {"slots": compute_slots(db, doctor, day, minutes, clinic_id=user.clinic_id)}


def compute_slots(db: Session, doctor: User, day: date, minutes: int | None = None, clinic_id: int | None = None) -> list[str]:
    clinic_id = clinic_id if clinic_id is not None else doctor.clinic_id
    cfg = clinic_hours(db, clinic_id)
    step = minutes or cfg["slot_minutes"]
    t = datetime(day.year, day.month, day.day, cfg["start_hour"])
    close = datetime(day.year, day.month, day.day, cfg["end_hour"])
    busy = [(c.scheduled_at, _end(c)) for c in db.query(Consultation).filter(
        Consultation.doctor_id == doctor.id, Consultation.scheduled_at >= datetime(day.year, day.month, day.day) - timedelta(hours=1),
        Consultation.scheduled_at < datetime(day.year, day.month, day.day) + timedelta(days=1),
        Consultation.consultation_type != "video", Consultation.status.notin_(INACTIVE)).all()]
    out = []
    while t + timedelta(minutes=step) <= close:
        e = t + timedelta(minutes=step)
        if t > datetime.utcnow() and not any(b0 < e and b1 > t for b0, b1 in busy) and not _blocked(db, clinic_id, doctor.id, t, e):
            out.append(t.strftime("%H:%M"))
        t += timedelta(minutes=cfg["slot_minutes"])
    return out


class BlockIn(BaseModel):
    doctor_id: int | None = None   # None = whole clinic (only managers)
    start: datetime
    end: datetime
    reason: str | None = Field(None, max_length=150)


@router.post("/blocks", status_code=201)
def create_block(p: BlockIn, user: User = Depends(_agenda), db: Session = Depends(get_db)):
    """Block a time range (lunch, guardia, holiday). Doctors block their own agenda; managers anyone's or the clinic's."""
    if p.end <= p.start:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="La hora de fin debe ser posterior al inicio")
    manage = has_perm(user, "consultations.manage")
    doctor_id = p.doctor_id if manage else user.id
    if doctor_id and not clinic_scoped(db.query(User), User, user).filter(User.id == doctor_id).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Doctor not found")
    b = AgendaBlock(clinic_id=user.clinic_id, doctor_id=doctor_id, start=_naive_utc(p.start),
                    end=_naive_utc(p.end), reason=p.reason, created_by_id=user.id)
    db.add(b)
    db.commit()
    return {"id": b.id}


@router.delete("/blocks/{bid}")
def delete_block(bid: int, user: User = Depends(_agenda), db: Session = Depends(get_db)):
    b = ensure_same_clinic(db.query(AgendaBlock).filter(AgendaBlock.id == bid).first(), user)
    if not has_perm(user, "consultations.manage") and b.doctor_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
    db.delete(b)
    db.commit()
    return {"detail": "deleted"}


# ─── Calendar sync (add-on calendar_sync) ────────────────────────────────────
# Moved to: app/api/calendar_sync.py (router-level gating at /calendar-sync)
