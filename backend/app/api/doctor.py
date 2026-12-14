from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.features.identity.dependencies import get_current_user
from app.core.permissions import can_access_internal_video, clinic_scoped, ensure_same_clinic, require_perm
from app.core.clinic_config import clinic_has_module
from app.db.session import get_db
from app.models.consent import PatientConsent
from app.models.consultation import Consultation
from app.models.history import ClinicalRecord as ClinicalRecordModel
from app.services import records as record_svc
from app.services.audit import log_access
from app.models.insurance import Insurance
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

    consented_patient_ids = set()
    if ids:
        consented_patient_ids = {
            patient_id
            for (patient_id,) in db.query(PatientConsent.patient_id)
            .filter(
                PatientConsent.patient_id.in_(ids),
                PatientConsent.consent_type == "data_processing",
                PatientConsent.is_active.is_(True),
                or_(
                    PatientConsent.clinic_id == current_user.clinic_id,
                    PatientConsent.clinic_id.is_(None),
                ),
            )
            .distinct()
            .all()
        }

    has_clinical_notes = clinic_has_module(current_user.clinic, "clinical_notes")
    counts = {}
    latest: dict[int, ClinicalRecordModel] = {}
    if ids and has_clinical_notes:
        # one query per aggregate instead of 3 per patient
        counts = dict(
            db.query(ClinicalRecordModel.patient_id, func.count(ClinicalRecordModel.id))
            .filter(ClinicalRecordModel.patient_id.in_(ids))
            .group_by(ClinicalRecordModel.patient_id)
            .all()
        )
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
            has_data_processing_consent=p.id in consented_patient_ids,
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

    has_clinical_notes = clinic_has_module(current_user.clinic, "clinical_notes")
    records = []
    if has_clinical_notes:
        records = (
            db.query(ClinicalRecordModel)
            .filter(ClinicalRecordModel.patient_id == patient_id)
            .order_by(ClinicalRecordModel.created_at.desc())
            .all()
        )
    allergies = next((r.allergies for r in records if r.allergies and r.allergies.strip()), None)
    medications = next((r.medications for r in records if r.medications and r.medications.strip()), None)
    background = next((r.background for r in records if r.background and r.background.strip()), None)

    visits_query = (
        db.query(Consultation)
        .filter(Consultation.patient_id == patient_id)
    )
    if not can_access_internal_video(current_user):
        visits_query = visits_query.filter(Consultation.consultation_type != "video")
    visits = visits_query.order_by(Consultation.scheduled_at.desc()).limit(5).all()
    insurances = []
    if clinic_has_module(current_user.clinic, "standard_billing"):
        insurances = (
            db.query(Insurance)
            .filter(Insurance.patient_id == patient_id, Insurance.is_active.is_(True))
            .all()
        )
    consents = []
    if clinic_has_module(current_user.clinic, "digital_consents"):
        consents = (
            db.query(PatientConsent)
            .filter(
                PatientConsent.patient_id == patient_id,
                PatientConsent.is_active.is_(True),
                PatientConsent.consent_type != "video_consultation",
            )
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
        "insurances": [
            {"id": i.id, "provider_name": i.provider_name, "policy_number": i.policy_number,
             "coverage_percentage": float(i.coverage_percentage or 0)}
            for i in insurances
        ],
        "consents": [c.consent_type for c in consents],
    }


def _with_amendments(rows: list[ClinicalRecordModel]) -> list[ClinicalRecordModel]:
    """Attach `amended_by` (ids of later notes that correct each note) for the API output."""
    by: dict[int, list[int]] = {}
    for r in rows:
        if r.amends_id:
            by.setdefault(r.amends_id, []).append(r.id)
    for r in rows:
        r.amended_by = sorted(by.get(r.id, []))
    return rows


@router.get("/patients/{patient_id}/history", response_model=list[ClinicalRecordSchema])
def get_patient_history(
    patient_id: int,
    current_user: User = Depends(_clinical_read),
    db: Session = Depends(get_db),
):
    _patient_or_404(db, patient_id, current_user)
    rows = (
        db.query(ClinicalRecordModel)
        .filter(ClinicalRecordModel.patient_id == patient_id)
        .order_by(ClinicalRecordModel.created_at.desc())
        .all()
    )
    return _with_amendments(rows)


@router.get("/patients/{patient_id}/history/verify")
def verify_history(patient_id: int, current_user: User = Depends(_clinical_read), db: Session = Depends(get_db)):
    """Recompute the hash chain of the patient's notes: any altered or removed note breaks it."""
    _patient_or_404(db, patient_id, current_user)
    return record_svc.verify_chain(db, patient_id)


@router.post("/patients/{patient_id}/history", response_model=ClinicalRecordSchema)
def create_patient_record(
    patient_id: int,
    payload: ClinicalRecordCreate,
    request: Request,
    current_user: User = Depends(_clinical_write),
    db: Session = Depends(get_db),
):
    patient = _patient_or_404(db, patient_id, current_user)

    # Require active data_processing consent before creating clinical records
    consent = (
        db.query(PatientConsent)
        .filter(
            PatientConsent.patient_id == patient_id,
            PatientConsent.consent_type == "data_processing",
            PatientConsent.is_active.is_(True),
        )
        .order_by(PatientConsent.consented_at.desc())
        .first()
    )
    if not consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El paciente no tiene consentimiento activo de tratamiento de datos. Solicita el consentimiento antes de crear registros clínicos.",
        )

    if payload.amends_id:
        original = db.query(ClinicalRecordModel).filter(
            ClinicalRecordModel.id == payload.amends_id, ClinicalRecordModel.patient_id == patient_id).first()
        if not original:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La nota a corregir no existe en este paciente")
    record = record_svc.add_record(
        db, patient, current_user.id,
        payload.model_dump(include=set(record_svc.FIELDS)), amends_id=payload.amends_id)
    db.commit()
    db.refresh(record)
    log_access(db, "AMEND_RECORD" if payload.amends_id else "CREATE_RECORD", "ClinicalRecord", record.id,
               user_id=current_user.id, user_email=current_user.email, patient_id=patient_id, clinic_id=patient.clinic_id,
               details=f"corrige nota #{payload.amends_id}" if payload.amends_id else None,
               request=request)
    return _with_amendments([record])[0]


_IMMUTABLE = "Las notas clínicas no se pueden editar ni borrar. Para rectificar, añade una nota de corrección enlazada a la original."


@router.put("/patients/{patient_id}/history/{record_id}", include_in_schema=False)
def update_patient_record(patient_id: int, record_id: int, current_user: User = Depends(_clinical_write)):
    raise HTTPException(status_code=status.HTTP_405_METHOD_NOT_ALLOWED, detail=_IMMUTABLE)


@router.get("/consultations", response_model=list[ConsultationWithPatient])
def get_doctor_consultations(
    current_user: User = Depends(require_perm("consultations.own", "consultations.manage")),
    db: Session = Depends(get_db),
):
    """Consultations assigned to the logged-in professional."""
    query = (
        db.query(Consultation)
        .filter(Consultation.doctor_id == current_user.id)
    )
    if not can_access_internal_video(current_user):
        query = query.filter(Consultation.consultation_type != "video")
    return query.order_by(Consultation.scheduled_at.desc()).all()


@router.delete("/patients/{patient_id}/history/{record_id}", include_in_schema=False)
def delete_patient_record(patient_id: int, record_id: int, current_user: User = Depends(_clinical_write)):
    raise HTTPException(status_code=status.HTTP_405_METHOD_NOT_ALLOWED, detail=_IMMUTABLE)
