from datetime import datetime

from sqlalchemy.orm import Session

from app.models.audiology import AudiologyAssessment
from app.models.consent import PatientConsent
from app.models.user import Patient, User


AUDIOLOGY_DEMO_THRESHOLDS = [
    {"frequency_hz": 250, "left_db_hl": 15.0, "right_db_hl": 10.0},
    {"frequency_hz": 500, "left_db_hl": 15.0, "right_db_hl": 10.0},
    {"frequency_hz": 1000, "left_db_hl": 20.0, "right_db_hl": 15.0},
    {"frequency_hz": 2000, "left_db_hl": 20.0, "right_db_hl": 15.0},
    {"frequency_hz": 4000, "left_db_hl": 25.0, "right_db_hl": 20.0},
    {"frequency_hz": 8000, "left_db_hl": 25.0, "right_db_hl": 20.0},
]


def seed_audiology_example(
    db: Session,
    clinic_id: int,
    patient: Patient,
    doctor: User,
    performed_at: datetime,
    offset_db: float = 0,
) -> AudiologyAssessment:
    consent = (
        db.query(PatientConsent)
        .filter(
            PatientConsent.clinic_id == clinic_id,
            PatientConsent.patient_id == patient.id,
            PatientConsent.consent_type == "data_processing",
            PatientConsent.is_active.is_(True),
        )
        .first()
    )
    if consent is None:
        db.add(PatientConsent(
            clinic_id=clinic_id,
            patient_id=patient.id,
            consent_type="data_processing",
            version="1.0",
            is_active=True,
            consented_at=datetime.utcnow(),
            notes="Consentimiento de demostración para paciente ficticio",
        ))
        db.flush()

    assessment = AudiologyAssessment(
        clinic_id=clinic_id,
        patient_id=patient.id,
        performed_at=performed_at,
        test_type="air_conduction",
        threshold_unit="dB HL",
        thresholds=[
            {
                **threshold,
                "left_db_hl": threshold["left_db_hl"] + offset_db,
                "right_db_hl": threshold["right_db_hl"] + offset_db,
            }
            for threshold in AUDIOLOGY_DEMO_THRESHOLDS
        ],
        source="manual",
        provenance="Equipo ficticio de demostración; procedencia registrada manualmente.",
        notes="Resultados sintéticos de demostración; no son una conclusión diagnóstica.",
        created_by_id=doctor.id,
    )
    db.add(assessment)
    return assessment