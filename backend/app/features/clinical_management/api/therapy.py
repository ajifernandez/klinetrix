"""Shared episode, goal and session workflows for therapy practices."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.clinic_config import ClinicType
from app.core.permissions import ensure_same_clinic, require_perm
from app.db.session import get_db
from app.features.clinical_management.application.consent import (
    require_active_data_processing_consent,
)
from app.models.consultation import Consultation, ConsultationStatus
from app.models.therapy import TherapyEpisode, TherapyGoal, TherapySession
from app.models.user import Patient, User
from app.schemas.therapy import (
    TherapyDiscipline,
    TherapyEpisodeCreate,
    TherapyEpisodeRead,
    TherapyEpisodeUpdate,
    TherapyGoalCreate,
    TherapyGoalRead,
    TherapyGoalUpdate,
    TherapySessionCreate,
    TherapySessionRead,
)
from app.services.audit import log_access


router = APIRouter()
THERAPY_DISCIPLINES = set(TherapyDiscipline.__args__)


def _patient_for_current_clinic(db: Session, patient_id: int, user: User) -> Patient:
    patient = ensure_same_clinic(
        db.query(Patient).filter(Patient.id == patient_id).first(), user
    )
    if user.clinic_id is None or patient.clinic_id != user.clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return patient


def _selected_disciplines(user: User) -> set[str]:
    clinic = user.clinic
    specialties = list(getattr(clinic, "clinic_specialties", None) or [])
    if not specialties:
        clinic_type = getattr(clinic, "clinic_type", None) or ClinicType.GENERAL_MEDICINE.value
        specialties = [clinic_type]
    return set(specialties) & THERAPY_DISCIPLINES


def _episode_for_patient(
    db: Session, patient: Patient, episode_id: int
) -> TherapyEpisode:
    episode = (
        db.query(TherapyEpisode)
        .filter(
            TherapyEpisode.id == episode_id,
            TherapyEpisode.clinic_id == patient.clinic_id,
            TherapyEpisode.patient_id == patient.id,
        )
        .first()
    )
    if episode is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return episode


def _episode_response(db: Session, episode: TherapyEpisode) -> dict:
    goals = (
        db.query(TherapyGoal)
        .filter(
            TherapyGoal.clinic_id == episode.clinic_id,
            TherapyGoal.patient_id == episode.patient_id,
            TherapyGoal.episode_id == episode.id,
        )
        .order_by(TherapyGoal.created_at, TherapyGoal.id)
        .all()
    )
    sessions = (
        db.query(TherapySession)
        .filter(
            TherapySession.clinic_id == episode.clinic_id,
            TherapySession.patient_id == episode.patient_id,
            TherapySession.episode_id == episode.id,
        )
        .order_by(TherapySession.performed_at.desc(), TherapySession.id.desc())
        .all()
    )
    return {
        "id": episode.id,
        "clinic_id": episode.clinic_id,
        "patient_id": episode.patient_id,
        "discipline": episode.discipline,
        "title": episode.title,
        "status": episode.status,
        "started_at": episode.started_at,
        "ended_at": episode.ended_at,
        "referral_reason": episode.referral_reason,
        "created_by_id": episode.created_by_id,
        "created_at": episode.created_at,
        "goals": goals,
        "sessions": sessions,
    }


@router.get(
    "/patients/{patient_id}/therapy/episodes",
    response_model=list[TherapyEpisodeRead],
)
def list_therapy_episodes(
    patient_id: int,
    request: Request,
    discipline: str | None = Query(default=None),
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    selected = _selected_disciplines(user)
    if discipline is not None and discipline not in selected:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    query = db.query(TherapyEpisode).filter(
        TherapyEpisode.clinic_id == patient.clinic_id,
        TherapyEpisode.patient_id == patient.id,
    )
    if discipline:
        query = query.filter(TherapyEpisode.discipline == discipline)
    elif selected:
        query = query.filter(TherapyEpisode.discipline.in_(selected))
    else:
        return []
    episodes = query.order_by(TherapyEpisode.started_at.desc(), TherapyEpisode.id.desc()).all()
    log_access(
        db,
        "VIEW_THERAPY_EPISODES",
        "Patient",
        patient.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Episodios devueltos={len(episodes)}",
        request=request,
    )
    return [_episode_response(db, episode) for episode in episodes]


@router.post(
    "/patients/{patient_id}/therapy/episodes",
    response_model=TherapyEpisodeRead,
    status_code=status.HTTP_201_CREATED,
)
def create_therapy_episode(
    patient_id: int,
    payload: TherapyEpisodeCreate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    if payload.discipline not in _selected_disciplines(user):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La disciplina no está seleccionada para esta clínica.",
        )
    require_active_data_processing_consent(db, patient)
    episode = TherapyEpisode(
        clinic_id=patient.clinic_id,
        patient_id=patient.id,
        discipline=payload.discipline,
        title=payload.title,
        status="active",
        started_at=payload.started_at,
        referral_reason=payload.referral_reason,
        created_by_id=user.id,
    )
    db.add(episode)
    db.commit()
    db.refresh(episode)
    log_access(
        db,
        "CREATE_THERAPY_EPISODE",
        "TherapyEpisode",
        episode.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Disciplina={episode.discipline}",
        request=request,
    )
    return _episode_response(db, episode)


@router.patch(
    "/patients/{patient_id}/therapy/episodes/{episode_id}",
    response_model=TherapyEpisodeRead,
)
def update_therapy_episode(
    patient_id: int,
    episode_id: int,
    payload: TherapyEpisodeUpdate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    require_active_data_processing_consent(db, patient)
    episode = _episode_for_patient(db, patient, episode_id)
    previous_status = episode.status
    episode.status = payload.status
    if payload.status == "completed":
        episode.ended_at = payload.ended_at or datetime.now(timezone.utc)
    else:
        episode.ended_at = payload.ended_at
    db.commit()
    db.refresh(episode)
    log_access(
        db,
        "UPDATE_THERAPY_EPISODE",
        "TherapyEpisode",
        episode.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Estado={previous_status}->{episode.status}",
        request=request,
    )
    return _episode_response(db, episode)


@router.post(
    "/patients/{patient_id}/therapy/episodes/{episode_id}/goals",
    response_model=TherapyGoalRead,
    status_code=status.HTTP_201_CREATED,
)
def create_therapy_goal(
    patient_id: int,
    episode_id: int,
    payload: TherapyGoalCreate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    require_active_data_processing_consent(db, patient)
    episode = _episode_for_patient(db, patient, episode_id)
    if episode.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El episodio no está activo.")
    goal = TherapyGoal(
        clinic_id=patient.clinic_id,
        patient_id=patient.id,
        episode_id=episode.id,
        description=payload.description,
        status="active",
        target_date=payload.target_date,
        created_by_id=user.id,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    log_access(
        db,
        "CREATE_THERAPY_GOAL",
        "TherapyGoal",
        goal.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Episodio={episode.id}",
        request=request,
    )
    return goal


@router.patch(
    "/patients/{patient_id}/therapy/episodes/{episode_id}/goals/{goal_id}",
    response_model=TherapyGoalRead,
)
def update_therapy_goal(
    patient_id: int,
    episode_id: int,
    goal_id: int,
    payload: TherapyGoalUpdate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    require_active_data_processing_consent(db, patient)
    episode = _episode_for_patient(db, patient, episode_id)
    goal = (
        db.query(TherapyGoal)
        .filter(
            TherapyGoal.id == goal_id,
            TherapyGoal.clinic_id == patient.clinic_id,
            TherapyGoal.patient_id == patient.id,
            TherapyGoal.episode_id == episode.id,
        )
        .first()
    )
    if goal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    previous_status = goal.status
    data = payload.model_dump(exclude_unset=True)
    if "status" in data and data["status"] is not None:
        goal.status = data["status"]
    if "target_date" in data:
        goal.target_date = data["target_date"]
    db.commit()
    db.refresh(goal)
    log_access(
        db,
        "UPDATE_THERAPY_GOAL",
        "TherapyGoal",
        goal.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Episodio={episode.id}; estado={previous_status}->{goal.status}",
        request=request,
    )
    return goal


@router.post(
    "/patients/{patient_id}/therapy/episodes/{episode_id}/sessions",
    response_model=TherapySessionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_therapy_session(
    patient_id: int,
    episode_id: int,
    payload: TherapySessionCreate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    require_active_data_processing_consent(db, patient)
    episode = _episode_for_patient(db, patient, episode_id)
    if episode.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El episodio no está activo.")
    if payload.goals_addressed:
        valid_goal_ids = {
            goal_id
            for (goal_id,) in db.query(TherapyGoal.id)
            .filter(
                TherapyGoal.id.in_(payload.goals_addressed),
                TherapyGoal.clinic_id == patient.clinic_id,
                TherapyGoal.patient_id == patient.id,
                TherapyGoal.episode_id == episode.id,
            )
            .all()
        }
        if valid_goal_ids != set(payload.goals_addressed):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if payload.consultation_id is not None:
        consultation = (
            db.query(Consultation)
            .filter(
                Consultation.id == payload.consultation_id,
                Consultation.clinic_id == patient.clinic_id,
                Consultation.patient_id == patient.id,
                Consultation.status == ConsultationStatus.COMPLETED.value,
            )
            .first()
        )
        if consultation is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
        already_linked = db.query(TherapySession.id).filter(
            TherapySession.clinic_id == patient.clinic_id,
            TherapySession.consultation_id == consultation.id,
        ).first()
        if already_linked:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="La cita ya está vinculada a una sesión terapéutica.")

    session = TherapySession(
        clinic_id=patient.clinic_id,
        patient_id=patient.id,
        episode_id=episode.id,
        consultation_id=payload.consultation_id,
        performed_at=payload.performed_at,
        duration_minutes=payload.duration_minutes,
        session_notes=payload.session_notes,
        home_program=payload.home_program,
        goals_addressed=payload.goals_addressed,
        created_by_id=user.id,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    log_access(
        db,
        "CREATE_THERAPY_SESSION",
        "TherapySession",
        session.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Episodio={episode.id}; cita={session.consultation_id or 'sin vincular'}",
        request=request,
    )
    return session