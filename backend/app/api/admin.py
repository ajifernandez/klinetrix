from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, model_validator
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from app.features.identity.dependencies import get_current_user
from app.core.permissions import can_access_internal_video, clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.db.session import get_db
from app.services import patients as patient_svc
from app.schemas.patient_phone import PhoneNumber, validate_patient_phone_pair
from app.models.consultation import Consultation, ConsultationStatus
from app.models.membership import ClinicMembership
from app.features.identity.memberships import clinical_membership_filter
from app.services.video_rooms import consultation_video_provider, consultation_video_url
from app.models.user import Patient, User

router = APIRouter()


class MedicalProfessionalUpdate(BaseModel):
    is_active: bool | None = None
    is_medical_professional: bool | None = None
    commission_pct: float | None = None
    role: str | None = None
    specialty: str | None = None
    full_name: str | None = None


class MedicalProfessionalOut(BaseModel):
    id: int
    email: str
    full_name: str | None = None
    specialty: str | None = None
    license_number: str | None = None
    role: str | None = None
    is_active: bool
    is_medical_professional: bool
    commission_pct: float | None = None

    class Config:
        from_attributes = True


def _require_admin_clinic(current_user: User):
    """Back-office access: anyone who manages patients/agenda/staff for the clinic."""
    if not (
        has_perm(current_user, "patients.read")
        or has_perm(current_user, "consultations.manage")
        or has_perm(current_user, "staff.manage")
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")


@router.get("/medical-professionals", response_model=list[MedicalProfessionalOut])
def list_medical_professionals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin_clinic(current_user)

    memberships = (
        db.query(ClinicMembership)
        .join(User, User.id == ClinicMembership.user_id)
        .filter(
            ClinicMembership.clinic_id == current_user.clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
            User.is_active.is_(True),
        )
        .order_by(User.full_name.asc())
        .all()
    )
    return [_medical_professional_out(membership) for membership in memberships]


def _medical_professional_out(membership: ClinicMembership) -> dict:
    user = membership.user
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "specialty": user.specialty,
        "license_number": user.license_number,
        "role": membership.role,
        "is_active": user.is_active and membership.status == "active",
        "is_medical_professional": membership.is_medical_professional or membership.role in {"specialist", "medical_admin"},
        "commission_pct": float(membership.commission_pct or 0),
    }


@router.patch("/medical-professionals/{user_id}", response_model=MedicalProfessionalOut)
def update_medical_professional(
    user_id: int,
    payload: MedicalProfessionalUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not has_perm(current_user, "staff.manage"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    membership = db.query(ClinicMembership).filter(
        ClinicMembership.user_id == user_id,
        ClinicMembership.clinic_id == current_user.clinic_id,
    ).first()
    user = db.query(User).filter(User.id == user_id).first()
    if not membership or not user or user.is_superuser:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if payload.role is not None and payload.role not in {"owner", "medical_admin", "administration", "reception", "specialist"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid clinic role")
    can_grant_privileged_clinic_access = current_user.is_superuser or current_user.role in {
        "owner",
        "medical_admin",
    }
    if (
        payload.is_medical_professional is True
        or payload.role in {"owner", "medical_admin", "administration", "specialist"}
    ) and not can_grant_privileged_clinic_access:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a clinic owner or medical administrator can grant clinical or administrative roles",
        )
    if payload.role in {"owner", "medical_admin"} and current_user.role != "owner" and not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only an owner can grant this role")
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No puedes modificar tu propia membresía")

    data = payload.model_dump(exclude_unset=True)
    next_role = data.get("role", membership.role)
    next_clinical = next_role in {"specialist", "medical_admin"} or data.get(
        "is_medical_professional", membership.is_medical_professional
    )
    if (data.get("is_active") is True and membership.status != "active") or (
        membership.status == "active" and next_clinical and membership.role not in {"specialist", "medical_admin"}
    ):
        from app.services.billing import free_plan_cap_error

        cap = free_plan_cap_error(db, current_user.clinic_id, next_role, next_clinical)
        if cap:
            raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=cap)
    removing_owner = membership.role == "owner" and (
        data.get("role", "owner") != "owner" or data.get("is_active", membership.status == "active") is False
    )
    if removing_owner:
        other_owners = db.query(ClinicMembership.id).filter(
            ClinicMembership.clinic_id == current_user.clinic_id,
            ClinicMembership.role == "owner",
            ClinicMembership.status == "active",
            ClinicMembership.id != membership.id,
        ).count()
        if not other_owners:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La clínica debe conservar al menos un propietario activo")
    for k, v in data.items():
        if k == "role" and v is not None:
            membership.role = v
        elif k == "commission_pct" and v is not None:
            membership.commission_pct = v
        elif k == "is_medical_professional" and v is not None:
            membership.is_medical_professional = v
        elif k == "is_active" and v is not None:
            membership.status = "active" if v else "inactive"
        elif k in {"specialty", "full_name"}:
            setattr(user, k, v)
    membership.updated_at = datetime.utcnow()
    if membership.status != "active":
        from app.models.clinic import ClinicWorkstationSession

        db.query(ClinicWorkstationSession).filter(
            ClinicWorkstationSession.clinic_id == membership.clinic_id,
            ClinicWorkstationSession.user_id == membership.user_id,
        ).delete(synchronize_session=False)

    db.commit()
    db.refresh(user)
    db.refresh(membership)
    return _medical_professional_out(membership)


class PatientOut(BaseModel):
    id: int
    full_name: str | None = None
    email: str
    phone: str | None = None
    phone_secondary: str | None = None
    email_delivery_status: str = "unknown"
    email_bounced_at: datetime | None = None
    email_complained_at: datetime | None = None
    email_suppressed_at: datetime | None = None
    email_suppression_reason: str | None = None
    email_is_suppressed: bool = False

    class Config:
        from_attributes = True


@router.get("/patients", response_model=list[PatientOut])
def list_patients(
    q: str | None = None,
    limit: int = 200,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin_clinic(current_user)

    rows = (
        clinic_scoped(db.query(Patient), Patient, current_user)
        .order_by(Patient.created_at.desc())
        .all()
    )
    rows = patient_svc.search(rows, q)
    return rows[: min(limit, 500)] if limit and limit > 0 else rows


class AdminDoctorOut(BaseModel):
    id: int
    email: str
    full_name: str | None = None
    specialty: str | None = None

    class Config:
        from_attributes = True


class AdminConsultationOut(BaseModel):
    id: int
    patient_id: int
    doctor_id: int
    consultation_type: str
    specialty: str
    reason_for_visit: str | None = None
    scheduled_at: str
    duration_minutes: int
    status: str
    jitsi_room_url: str | None = None
    room_url: str | None = None
    price: float | None = None
    payment_method: str | None = None
    payment_status: str | None = None
    patient: PatientOut
    doctor: AdminDoctorOut


@router.get("/consultations", response_model=list[AdminConsultationOut])
def list_consultations(
    day: str | None = None,
    doctor_id: int | None = None,
    patient_id: int | None = None,
    status_filter: str | None = None,
    limit: int = 500,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin_clinic(current_user)

    query = clinic_scoped(db.query(Consultation), Consultation, current_user).options(
        joinedload(Consultation.patient), joinedload(Consultation.doctor), joinedload(Consultation.payment)
    )
    if not can_access_internal_video(current_user):
        query = query.filter(Consultation.consultation_type != "video")

    if day:
        from datetime import datetime, timedelta

        try:
            start = datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid day")
        end = start + timedelta(days=1)
        query = query.filter(Consultation.scheduled_at >= start).filter(Consultation.scheduled_at < end)

    if not has_perm(current_user, "consultations.manage"):
        doctor_id = current_user.id  # doctors only see their own agenda here
    if doctor_id is not None:
        query = query.filter(Consultation.doctor_id == doctor_id)
    if patient_id is not None:
        query = query.filter(Consultation.patient_id == patient_id)

    if status_filter:
        query = query.filter(Consultation.status == status_filter)

    query = query.order_by(Consultation.scheduled_at.asc())
    if limit and limit > 0:
        query = query.limit(min(limit, 1000))

    rows = query.all()

    def _iso(dt):
        try:
            return dt.isoformat()
        except Exception:
            return str(dt)

    out: list[AdminConsultationOut] = []
    for c in rows:
        p = c.payment
        out.append(
            {
                "id": c.id,
                "patient_id": c.patient_id,
                "doctor_id": c.doctor_id,
                "consultation_type": c.consultation_type,
                "specialty": c.specialty,
                "reason_for_visit": c.reason_for_visit,
                "scheduled_at": _iso(c.scheduled_at),
                "duration_minutes": c.duration_minutes,
                "status": c.status,
                "jitsi_room_url": c.jitsi_room_url if consultation_video_url(c) and consultation_video_provider(c) == "jitsi" else None,
                "room_url": consultation_video_url(c),
                "price": float(c.price) if c.price is not None else None,
                "payment_method": p.method if p else None,
                "payment_status": p.status if p else None,
                "patient": c.patient,
                "doctor": c.doctor,
            }
        )
    return out


class ConsultationUpdate(BaseModel):
    doctor_id: int | None = None
    scheduled_at: str | None = None
    duration_minutes: int | None = None
    status: str | None = None
    notes: str | None = None


@router.patch("/consultations/{consultation_id}", response_model=AdminConsultationOut)
def update_consultation(
    consultation_id: int,
    payload: ConsultationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_admin_clinic(current_user)

    consultation = ensure_same_clinic(
        db.query(Consultation)
        .options(joinedload(Consultation.patient), joinedload(Consultation.doctor), joinedload(Consultation.payment))
        .filter(Consultation.id == consultation_id)
        .first(),
        current_user,
    )
    if consultation.consultation_type == "video" and not can_access_internal_video(current_user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if not has_perm(current_user, "consultations.manage"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    data = payload.model_dump(exclude_unset=True)

    if "scheduled_at" in data and data["scheduled_at"]:
        from datetime import datetime

        try:
            data["scheduled_at"] = datetime.fromisoformat(data["scheduled_at"])
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid scheduled_at")

    if "status" in data and data["status"] is not None:
        allowed_status = {s.value for s in ConsultationStatus}
        if data["status"] not in allowed_status:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid status")

    if "doctor_id" in data and data["doctor_id"] is not None:
        doctor = db.query(ClinicMembership).filter(
            ClinicMembership.user_id == data["doctor_id"],
            ClinicMembership.clinic_id == current_user.clinic_id,
            ClinicMembership.status == "active",
            clinical_membership_filter(),
        ).first()
        if not doctor:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Doctor not found")

    for k, v in data.items():
        setattr(consultation, k, v)

    db.commit()
    db.refresh(consultation)

    def _iso(dt):
        try:
            return dt.isoformat()
        except Exception:
            return str(dt)

    p = consultation.payment
    return {
        "id": consultation.id,
        "patient_id": consultation.patient_id,
        "doctor_id": consultation.doctor_id,
        "consultation_type": consultation.consultation_type,
        "specialty": consultation.specialty,
        "reason_for_visit": consultation.reason_for_visit,
        "scheduled_at": _iso(consultation.scheduled_at),
        "duration_minutes": consultation.duration_minutes,
        "status": consultation.status,
        "jitsi_room_url": consultation.jitsi_room_url if consultation_video_url(consultation) and consultation_video_provider(consultation) == "jitsi" else None,
        "room_url": consultation_video_url(consultation),
        "price": float(consultation.price) if consultation.price is not None else None,
        "payment_method": p.method if p else None,
        "payment_status": p.status if p else None,
        "patient": consultation.patient,
        "doctor": consultation.doctor,
    }


class PatientCreate(BaseModel):
    full_name: str
    email: str
    phone: PhoneNumber = None
    phone_secondary: PhoneNumber = None
    tax_id: str | None = None
    address: str | None = None

    @model_validator(mode="after")
    def validate_phones(self):
        validate_patient_phone_pair(self.phone, self.phone_secondary)
        return self


class PatientUpdate(BaseModel):
    full_name: str | None = None
    email: EmailStr | None = None
    phone: PhoneNumber = None
    phone_secondary: PhoneNumber = None
    tax_id: str | None = None
    address: str | None = None


class PatientDetail(PatientOut):
    tax_id: str | None = None
    address: str | None = None


@router.post("/patients", response_model=PatientDetail, status_code=201)
def create_patient(
    payload: PatientCreate,
    current_user: User = Depends(require_perm("patients.write")),
    db: Session = Depends(get_db),
):
    if patient_svc.find_by_email(db, current_user.clinic_id, payload.email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Patient email already registered")
    p = Patient(**payload.model_dump(), clinic_id=current_user.clinic_id)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.get("/patients/{patient_id}", response_model=PatientDetail)
def get_patient(
    patient_id: int,
    current_user: User = Depends(require_perm("patients.read")),
    db: Session = Depends(get_db),
):
    return ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)


@router.patch("/patients/{patient_id}", response_model=PatientDetail)
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    request: Request,
    current_user: User = Depends(require_perm("patients.write")),
    db: Session = Depends(get_db),
):
    p = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    updates = payload.model_dump(exclude_unset=True)
    email_changed = "email" in updates
    if email_changed:
        if not updates["email"]:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="El email del paciente es obligatorio")
        normalized_email = str(updates["email"]).strip().lower()
        existing = patient_svc.find_by_email(db, current_user.clinic_id, normalized_email)
        if existing and existing.id != p.id:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe un paciente con ese email en esta clínica")
        updates["email"] = normalized_email
    try:
        validate_patient_phone_pair(
            updates.get("phone", p.phone),
            updates.get("phone_secondary", p.phone_secondary),
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    for k, v in updates.items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    if email_changed:
        from app.services.audit import log_access

        log_access(
            db,
            action="UPDATE_PATIENT_EMAIL",
            resource_type="Patient",
            resource_id=p.id,
            user_id=current_user.id,
            user_email=current_user.email,
            patient_id=p.id,
            clinic_id=p.clinic_id,
            details="patient email updated",
            request=request,
        )
    return p


# ─── Dev email log (P0-4: demo email panel) ────────────────────────────────

@router.get("/pending-emails")
def get_pending_emails(current_user: User = Depends(get_current_user)):
    """List emails that would have been sent in dev/demo mode (newest first). Superadmin only:
    the log holds temp passwords and reset links from every clinic."""
    if not current_user.is_superuser:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Superadmin access required")
    from app.services.email import get_dev_email_log

    return {"emails": get_dev_email_log()}


@router.post("/pending-emails/clear")
def clear_pending_emails(current_user: User = Depends(get_current_user)):
    """Clear the in-memory dev email log (superadmin only)."""
    if not current_user.is_superuser:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Superadmin access required")
    from app.services.email import clear_dev_email_log

    count = clear_dev_email_log()
    return {"cleared": count}


# ─── Billing scheduler (P1-3: manual trigger) ────────────────────────────────

class BillingRunRequest(BaseModel):
    month: str | None = None  # YYYY-MM format; defaults to current month


class BillingRunResponse(BaseModel):
    month: str
    generated: int = 0
    paid: int = 0
    failed: int = 0
    overdue: int = 0
    lost: int = 0
    error: str | None = None


@router.post("/billing/run", response_model=BillingRunResponse)
def run_billing_manual(
    payload: BillingRunRequest = BillingRunRequest(),
    current_user: User = Depends(get_current_user),
):
    """Manually trigger platform-wide SaaS billing for a specific month."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only superadmins can trigger platform-wide billing",
        )

    from app.services.reminder_scheduler import run_billing_manual as scheduler_run

    result = scheduler_run(payload.month)

    return BillingRunResponse(
        month=result.get("month", ""),
        generated=result.get("generated", 0),
        paid=result.get("paid", 0),
        failed=result.get("failed", 0),
        overdue=result.get("overdue", 0),
        lost=result.get("lost", 0),
        error=result.get("error"),
    )
