from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.permissions import ensure_same_clinic, require_perm
from app.db.session import get_db
from app.features.clinical_management.application.consent import (
    require_active_data_processing_consent,
)
from app.models.audiology import AudiologyAssessment
from app.models.documents import ClinicalDocument
from app.models.user import Patient, User
from app.schemas.audiology import AudiologyAssessmentCreate, AudiologyAssessmentRead
from app.services.audit import log_access


router = APIRouter()


def _patient_for_current_clinic(db: Session, patient_id: int, user: User) -> Patient:
    patient = ensure_same_clinic(
        db.query(Patient).filter(Patient.id == patient_id).first(), user
    )
    if user.clinic_id is None or patient.clinic_id != user.clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return patient


def _require_audiology_profile(user: User) -> None:
    clinic = user.clinic
    specialties = list(getattr(clinic, "clinic_specialties", None) or [])
    if not specialties:
        specialties = [getattr(clinic, "clinic_type", None) or ""]
    if "audiology" not in specialties:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")


@router.get(
    "/patients/{patient_id}/audiology/assessments",
    response_model=list[AudiologyAssessmentRead],
)
def list_audiology_assessments(
    patient_id: int,
    request: Request,
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    _require_audiology_profile(user)
    assessments = (
        db.query(AudiologyAssessment)
        .filter(
            AudiologyAssessment.clinic_id == patient.clinic_id,
            AudiologyAssessment.patient_id == patient.id,
        )
        .order_by(AudiologyAssessment.performed_at.desc(), AudiologyAssessment.id.desc())
        .all()
    )
    log_access(
        db,
        "VIEW_AUDIOLOGY_ASSESSMENTS",
        "Patient",
        patient.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Valoraciones devueltas={len(assessments)}",
        request=request,
    )
    return assessments


@router.post(
    "/patients/{patient_id}/audiology/assessments",
    response_model=AudiologyAssessmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_audiology_assessment(
    patient_id: int,
    payload: AudiologyAssessmentCreate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    _require_audiology_profile(user)
    require_active_data_processing_consent(db, patient)
    document = None
    if payload.clinical_document_id is not None:
        document = (
            db.query(ClinicalDocument)
            .filter(
                ClinicalDocument.id == payload.clinical_document_id,
                ClinicalDocument.clinic_id == patient.clinic_id,
                ClinicalDocument.patient_id == patient.id,
                ClinicalDocument.status == "issued",
            )
            .first()
        )
        if document is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    assessment = AudiologyAssessment(
        clinic_id=patient.clinic_id,
        patient_id=patient.id,
        clinical_document_id=document.id if document else None,
        performed_at=payload.performed_at,
        test_type=payload.test_type,
        threshold_unit="dB HL",
        thresholds=[threshold.model_dump() for threshold in payload.thresholds],
        source=payload.source,
        provenance=payload.provenance,
        notes=payload.notes,
        created_by_id=user.id,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    log_access(
        db,
        "CREATE_AUDIOLOGY_ASSESSMENT",
        "AudiologyAssessment",
        assessment.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=(
            f"Tipo={assessment.test_type}; unidad={assessment.threshold_unit}; "
            f"origen={assessment.source}; documento={assessment.clinical_document_id or 'ninguno'}"
        ),
        request=request,
    )
    return assessment
