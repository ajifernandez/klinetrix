from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.permissions import clinic_scoped, ensure_same_clinic, require_perm
from app.db.session import get_db
from app.models.consent import PatientConsent
from app.models.consultation import Consultation
from app.models.history import ClinicalRecord as ClinicalRecordModel
from app.models.insurance import Insurance
from app.models.prescription import Prescription
from app.models.user import Patient, User
from app.schemas.doctor import DoctorPatient
from app.schemas.doctor_consultations import ConsultationWithPatient
from app.schemas.history import ClinicalRecord as ClinicalRecordSchema, ClinicalRecordCreate, ClinicalRecordUpdate

router = APIRouter()

_clinical_read = require_perm("clinical.read")
_clinical_write = require_perm("clinical.write")


def _require_medical_user(current_user: User):
    """Kept for pdf_clinica: any user with clinical read access."""
    from app.core.permissions import has_perm

    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")


def _patient_or_404(db: Session, patient_id: int, user: User) -> Patient:
    return ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)


@router.get("/patients", response_model=list[DoctorPatient])
def list_patients_for_doctor(
    current_user: User = Depends(_clinical_read),
    db: Session = Depends(get_db),
):
    patients = (
        clinic_scoped(db.query(Patient), Patient, current_user)
        .order_by(Patient.created_at.desc())
        .all()
    )
    ids = [p.id for p in patients]

    # one query per aggregate instead of 3 per patient
    counts = dict(
        db.query(ClinicalRecordModel.patient_id, func.count(ClinicalRecordModel.id))
        .filter(ClinicalRecordModel.patient_id.in_(ids))
        .group_by(ClinicalRecordModel.patient_id)
        .all()
    ) if ids else {}
    latest: dict[int, ClinicalRecordModel] = {}
    if ids:
        for r in (
            db.query(ClinicalRecordModel)
            .filter(ClinicalRecordModel.patient_id.in_(ids))
            .order_by(ClinicalRecordModel.created_at.asc())
            .all()
        ):
            latest[r.patient_id] = r  # ascending order -> last write wins = newest

    result = [
        DoctorPatient(
            id=p.id,
            full_name=p.full_name,
            email=p.email,
            phone=p.phone,
            created_at=p.created_at,
            latest_record=latest.get(p.id),
            records_count=counts.get(p.id, 0),
            latest_record_date=latest[p.id].created_at if p.id in latest else None,
        )
        for p in patients
    ]
    # patients with recent activity first, then alphabetical
    result.sort(key=lambda d: (d.full_name or "").lower())
    return result


@router.get("/patients/{patient_id}/summary")
def get_patient_summary(
    patient_id: int,
    current_user: User = Depends(_clinical_read),
    db: Session = Depends(get_db),
):
    """One-screen summary: allergies, current medication, recent visits, insurance, consent."""
    patient = _patient_or_404(db, patient_id, current_user)

    records = (
        db.query(ClinicalRecordModel)
        .filter(ClinicalRecordModel.patient_id == patient_id)
        .order_by(ClinicalRecordModel.created_at.desc())
        .all()
    )
    allergies = next((r.allergies for r in records if r.allergies and r.allergies.strip()), None)
    medications = next((r.medications for r in records if r.medications and r.medications.strip()), None)
    background = next((r.background for r in records if r.background and r.background.strip()), None)

    visits = (
        db.query(Consultation)
        .filter(Consultation.patient_id == patient_id)
        .order_by(Consultation.scheduled_at.desc())
        .limit(5)
        .all()
    )
    rx = (
        db.query(Prescription)
        .filter(Prescription.patient_id == patient_id, Prescription.status == "active")
        .order_by(Prescription.created_at.desc())
        .limit(5)
        .all()
    )
    insurances = (
        db.query(Insurance)
        .filter(Insurance.patient_id == patient_id, Insurance.is_active.is_(True))
        .all()
    )
    consents = (
        db.query(PatientConsent)
        .filter(PatientConsent.patient_id == patient_id, PatientConsent.is_active.is_(True))
        .all()
    )
    return {
        "patient": {
            "id": patient.id, "full_name": patient.full_name, "email": patient.email,
            "phone": patient.phone, "tax_id": patient.tax_id, "address": patient.address,
        },
        "allergies": allergies,
        "medications": medications,
        "background": background,
        "records_count": len(records),
        "recent_visits": [
            {"id": c.id, "scheduled_at": c.scheduled_at.isoformat(), "specialty": c.specialty,
             "status": c.status, "reason": c.reason_for_visit}
            for c in visits
        ],
        "active_prescriptions": [
            {"id": p.id, "date": p.prescription_date.isoformat() if p.prescription_date else None,
             "diagnosis": p.diagnosis, "items": [i.medication_name for i in p.items]}
            for p in rx
        ],
        "insurances": [
            {"id": i.id, "provider_name": i.provider_name, "policy_number": i.policy_number,
             "coverage_percentage": float(i.coverage_percentage or 0)}
            for i in insurances
        ],
        "consents": [c.consent_type for c in consents],
    }


@router.get("/patients/{patient_id}/history", response_model=list[ClinicalRecordSchema])
def get_patient_history(
    patient_id: int,
    current_user: User = Depends(_clinical_read),
    db: Session = Depends(get_db),
):
    _patient_or_404(db, patient_id, current_user)
    return (
        db.query(ClinicalRecordModel)
        .filter(ClinicalRecordModel.patient_id == patient_id)
        .order_by(ClinicalRecordModel.created_at.desc())
        .all()
    )


@router.post("/patients/{patient_id}/history", response_model=ClinicalRecordSchema)
def create_patient_record(
    patient_id: int,
    payload: ClinicalRecordCreate,
    current_user: User = Depends(_clinical_write),
    db: Session = Depends(get_db),
):
    patient = _patient_or_404(db, patient_id, current_user)
    record = ClinicalRecordModel(
        patient_id=patient_id,
        clinic_id=patient.clinic_id,
        chief_complaint=payload.chief_complaint,
        background=payload.background,
        assessment=payload.assessment,
        plan=payload.plan,
        allergies=payload.allergies,
        medications=payload.medications,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _record_or_404(db: Session, patient_id: int, record_id: int, user: User) -> ClinicalRecordModel:
    _patient_or_404(db, patient_id, user)
    record = (
        db.query(ClinicalRecordModel)
        .filter(ClinicalRecordModel.id == record_id, ClinicalRecordModel.patient_id == patient_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
    return record


@router.put("/patients/{patient_id}/history/{record_id}", response_model=ClinicalRecordSchema)
def update_patient_record(
    patient_id: int,
    record_id: int,
    payload: ClinicalRecordUpdate,
    current_user: User = Depends(_clinical_write),
    db: Session = Depends(get_db),
):
    record = _record_or_404(db, patient_id, record_id, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record


@router.get("/consultations", response_model=list[ConsultationWithPatient])
def get_doctor_consultations(
    current_user: User = Depends(require_perm("consultations.own", "consultations.manage")),
    db: Session = Depends(get_db),
):
    """Consultations assigned to the logged-in professional."""
    return (
        db.query(Consultation)
        .filter(Consultation.doctor_id == current_user.id)
        .order_by(Consultation.scheduled_at.desc())
        .all()
    )


@router.delete("/patients/{patient_id}/history/{record_id}")
def delete_patient_record(
    patient_id: int,
    record_id: int,
    current_user: User = Depends(_clinical_write),
    db: Session = Depends(get_db),
):
    record = _record_or_404(db, patient_id, record_id, current_user)
    db.delete(record)
    db.commit()
    return {"detail": "Record deleted"}
