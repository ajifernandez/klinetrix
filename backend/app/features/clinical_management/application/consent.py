from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.consent import PatientConsent
from app.models.user import Patient


def require_active_data_processing_consent(db: Session, patient: Patient) -> None:
    consent = (
        db.query(PatientConsent)
        .filter(
            PatientConsent.patient_id == patient.id,
            or_(
                PatientConsent.clinic_id == patient.clinic_id,
                PatientConsent.clinic_id.is_(None),
            ),
            PatientConsent.consent_type == "data_processing",
            PatientConsent.is_active.is_(True),
        )
        .order_by(PatientConsent.consented_at.desc())
        .first()
    )
    if consent is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail=(
                "El paciente no tiene consentimiento activo de tratamiento de datos. "
                "Solicita el consentimiento antes de registrar datos nutricionales."
            ),
        )