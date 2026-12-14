from datetime import datetime

from sqlalchemy.orm import Session

from app.models.consent import PatientConsent
from app.models.therapy import TherapyEpisode, TherapyGoal, TherapySession
from app.models.user import Patient, User


THERAPY_DEMO_CONTENT = {
    "speech_therapy": {
        "title": "Episodio de comunicación (demostración)",
        "goals": [
            "Registrar avances en las tareas acordadas",
            "Revisar el objetivo de comunicación en seguimiento",
        ],
    },
    "occupational_therapy": {
        "title": "Episodio de desempeño funcional (demostración)",
        "goals": [
            "Registrar progreso en la actividad funcional acordada",
            "Revisar el objetivo de autonomía en seguimiento",
        ],
    },
    "chiropractic": {
        "title": "Episodio de seguimiento (demostración)",
        "goals": [
            "Registrar evolución referida entre sesiones",
            "Revisar el objetivo acordado con el profesional",
        ],
    },
}


def seed_therapy_example(
    db: Session,
    clinic_id: int,
    patient: Patient,
    doctor: User,
    discipline: str,
    started_at: datetime,
    performed_at: datetime,
    referral_reason: str,
) -> TherapyEpisode | None:
    content = THERAPY_DEMO_CONTENT.get(discipline)
    if content is None:
        return None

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

    episode = TherapyEpisode(
        clinic_id=clinic_id,
        patient_id=patient.id,
        discipline=discipline,
        title=content["title"],
        status="active",
        started_at=started_at,
        referral_reason=referral_reason or "Motivo ficticio de demostración.",
        created_by_id=doctor.id,
    )
    db.add(episode)
    db.flush()
    goals = [
        TherapyGoal(
            clinic_id=clinic_id,
            patient_id=patient.id,
            episode_id=episode.id,
            description=description,
            status="active",
            created_by_id=doctor.id,
        )
        for description in content["goals"]
    ]
    db.add_all(goals)
    db.flush()
    db.add(TherapySession(
        clinic_id=clinic_id,
        patient_id=patient.id,
        episode_id=episode.id,
        performed_at=performed_at,
        duration_minutes=45,
        session_notes="Sesión ficticia de ejemplo; confirmar la evolución con el profesional.",
        home_program="Actividad de demostración acordada y supervisada por el profesional.",
        goals_addressed=[goal.id for goal in goals],
        created_by_id=doctor.id,
    ))
    return episode