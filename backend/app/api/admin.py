from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.orm import joinedload

from app.api.auth import get_current_user
from app.core.permissions import clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.db.session import get_db
from app.services import patients as patient_svc
from app.models.consultation import Consultation, ConsultationStatus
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

    return (
        clinic_scoped(db.query(User), User, current_user)
        .filter(User.is_medical_professional.is_(True))
        .order_by(User.full_name.asc())
        .all()
    )


@router.patch("/medical-professionals/{user_id}", response_model=MedicalProfessionalOut)
def update_medical_professional(
    user_id: int,
    payload: MedicalProfessionalUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not has_perm(current_user, "staff.manage"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    user = ensure_same_clinic(db.query(User).filter(User.id == user_id).first(), current_user)
    if user.is_superuser:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if payload.role == "owner" and current_user.role != "owner" and not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only an owner can grant owner")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(user, k, v)
    if "role" in data and data["role"] is not None and "is_medical_professional" not in data:
        user.is_medical_professional = data["role"] == "specialist" or user.is_medical_professional

    db.commit()
    db.refresh(user)
    return user


class PatientOut(BaseModel):
    id: int
    full_name: str | None = None
    email: str
    phone: str | None = None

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
                "jitsi_room_url": c.jitsi_room_url,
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
        doctor = clinic_scoped(db.query(User), User, current_user).filter(User.id == data["doctor_id"]).first()
        if not doctor or not doctor.is_medical_professional:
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
        "jitsi_room_url": consultation.jitsi_room_url,
        "price": float(consultation.price) if consultation.price is not None else None,
        "payment_method": p.method if p else None,
        "payment_status": p.status if p else None,
        "patient": consultation.patient,
        "doctor": consultation.doctor,
    }


class PatientCreate(BaseModel):
    full_name: str
    email: str
    phone: str | None = None
    tax_id: str | None = None
    address: str | None = None


class PatientUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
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
    current_user: User = Depends(require_perm("patients.write")),
    db: Session = Depends(get_db),
):
    p = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return p


# ─── Dev email log (P0-4: demo email panel) ────────────────────────────────

@router.get("/pending-emails")
def get_pending_emails(current_user: User = Depends(get_current_user)):
    """List emails that would have been sent in dev/demo mode.

    Returns the in-memory log of dev emails (newest first).
    Available to any logged-in user — useful during demos to copy verification links.
    """
    from app.services.email import get_dev_email_log

    return {"emails": get_dev_email_log()}


@router.post("/pending-emails/clear")
def clear_pending_emails(current_user: User = Depends(get_current_user)):
    """Clear the in-memory dev email log."""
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
    """Manually trigger SaaS billing for a specific month.

    Only accessible to it_admin, owner, or superuser.
    Runs idempotently: safe to call multiple times for the same month.
    """
    if not (current_user.is_superuser or current_user.role in ("it_admin", "owner")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only IT admin, owner, or superuser can trigger billing"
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
