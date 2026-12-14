"""Structured nutrition assessments within the patient clinical history."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.permissions import ensure_same_clinic, require_perm
from app.db.session import get_db
from app.features.clinical_management.application.consent import (
    require_active_data_processing_consent,
)
from app.models.nutrition import NutritionAssessment
from app.models.tanita import TanitaMeasurement
from app.models.user import Patient, User
from app.schemas.nutrition import NutritionAssessmentCreate, NutritionAssessmentRead
from app.services.audit import log_access


router = APIRouter()


def _patient_for_current_clinic(db: Session, patient_id: int, user: User) -> Patient:
    patient = ensure_same_clinic(
        db.query(Patient).filter(Patient.id == patient_id).first(), user
    )
    if user.clinic_id is None or patient.clinic_id != user.clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return patient


@router.get(
    "/patients/{patient_id}/nutrition/assessments",
    response_model=list[NutritionAssessmentRead],
)
def list_nutrition_assessments(
    patient_id: int,
    request: Request,
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    assessments = (
        db.query(NutritionAssessment)
        .filter(
            NutritionAssessment.clinic_id == patient.clinic_id,
            NutritionAssessment.patient_id == patient.id,
        )
        .order_by(NutritionAssessment.recorded_at.desc(), NutritionAssessment.id.desc())
        .all()
    )
    log_access(
        db,
        "VIEW_NUTRITION_ASSESSMENTS",
        "Patient",
        patient.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        request=request,
    )
    return assessments


@router.post(
    "/patients/{patient_id}/nutrition/assessments",
    response_model=NutritionAssessmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_nutrition_assessment(
    patient_id: int,
    payload: NutritionAssessmentCreate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    require_active_data_processing_consent(db, patient)
    tanita_measurement = None
    if payload.tanita_measurement_id is not None:
        tanita_measurement = (
            db.query(TanitaMeasurement)
            .filter(
                TanitaMeasurement.id == payload.tanita_measurement_id,
                TanitaMeasurement.clinic_id == patient.clinic_id,
                TanitaMeasurement.patient_id == patient.id,
            )
            .first()
        )
        if tanita_measurement is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    assessment = NutritionAssessment(
        clinic_id=patient.clinic_id,
        patient_id=patient.id,
        tanita_measurement_id=(tanita_measurement.id if tanita_measurement else None),
        assessment_type=payload.assessment_type,
        recorded_at=payload.recorded_at,
        dietary_pattern=payload.dietary_pattern,
        goals=payload.goals,
        professional_notes=payload.professional_notes,
        created_by_id=user.id,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    log_access(
        db,
        "CREATE_NUTRITION_ASSESSMENT",
        "NutritionAssessment",
        assessment.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=(
            f"Tipo={assessment.assessment_type}; "
            f"medición Tanita={assessment.tanita_measurement_id or 'ninguna'}"
        ),
        request=request,
    )
    return assessment