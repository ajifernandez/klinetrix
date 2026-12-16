"""Patient portal (add-on `patient_portal`): passwordless login by e-mail link, then read-only access to the
patient's own appointments, documents and invoices, plus cancelling an upcoming appointment."""
import os
import re
import secrets
from datetime import datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.messaging.context import request_id_for
from app.messaging.events import create_event, event_timestamp
from app.messaging.outbox import enqueue_event
from app.core.permissions import clinic_has_addon
from app.core.security import blind_index
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.clinic_ops import PatientInvoice
from app.models.consultation import Consultation, ConsultationStatus
from app.models.documents import ClinicalDocument
from app.models.user import Patient
from app.schemas.user import UserPreferences, UserPreferencesUpdate
from app.services import patients as patient_svc
from app.services.email import get_email_service
from app.services.redis_store import store

router = APIRouter()
settings = get_settings()
bearer = OAuth2PasswordBearer(tokenUrl="/api/v1/portal/verify", auto_error=True)
ADDON = "patient_portal"
LINK_MINUTES = 30
SESSION_HOURS = 12
CANCEL_MIN_HOURS = 2


def _token(sub: str | int, kind: str, minutes: int, **claims) -> str:
    return jwt.encode(
        {"sub": str(sub), "type": kind, "exp": datetime.utcnow() + timedelta(minutes=minutes), **claims},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


def _eligible_patients(db: Session, email_hash: str) -> list[Patient]:
    rows = patient_svc.find_all_by_email_hash(db, email_hash)
    eligible_clinics = {
        patient.clinic_id
        for patient in rows
        if clinic_has_addon(db, patient.clinic_id, ADDON)
        and db.query(Clinic.id).filter(
            Clinic.id == patient.clinic_id,
            Clinic.is_active.is_(True),
            Clinic.status != "suspended",
        ).first()
    }
    return [patient for patient in rows if patient.clinic_id in eligible_clinics]


def _login_link_token(email_hash: str) -> str:
    jti = secrets.token_urlsafe(32)
    store.set_token(f"portal_login_link:{jti}", {"email_hash": email_hash}, ttl=LINK_MINUTES * 60)
    return _token(email_hash, "portal_link", LINK_MINUTES, jti=jti)


def _clinic_map(db: Session, patients: list[Patient]) -> dict[int, Clinic]:
    clinic_ids = {patient.clinic_id for patient in patients if patient.clinic_id is not None}
    if not clinic_ids:
        return {}
    return {
        clinic.id: clinic
        for clinic in db.query(Clinic).filter(Clinic.id.in_(clinic_ids)).order_by(Clinic.id).all()
    }


def _clinic_payload(clinic: Clinic) -> dict:
    return {"id": clinic.id, "name": clinic.name, "logo_url": clinic.logo_url,
            "phone": clinic.phone, "email": clinic.email}


def current_patients(token: str = Depends(bearer), db: Session = Depends(get_db)) -> list[Patient]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    if payload.get("type") != "patient":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    email_hash = payload.get("sub")
    if not isinstance(email_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", email_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    patients = _eligible_patients(db, email_hash)
    if not patients:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Portal no disponible")
    return patients


class LinkRequest(BaseModel):
    email: EmailStr


@router.post("/login-link")
def login_link(body: LinkRequest, db: Session = Depends(get_db)):
    """Always answers the same, so it cannot be used to discover which e-mails are patients."""
    email_hash = blind_index(body.email)
    patients = _eligible_patients(db, email_hash) if email_hash else []
    if patients:
        patient_languages = {patient.preferred_language for patient in patients}
        language = next(iter(patient_languages)) if len(patient_languages) == 1 else "es"
        base = os.getenv("FRONTEND_BASE_URL", "").rstrip("/")
        url = f"{base}/portal/verify?token={_login_link_token(email_hash)}"
        try:
            get_email_service().send_portal_link(
                body.email,
                "",
                url,
                settings.APP_BRAND_NAME,
                language=language,
                metadata={"recipient_type": "patient", "patient_email_hash": email_hash},
            )
        except Exception as exc:  # noqa: BLE001
            print(f"Portal link email failed: {exc}")
    return {"detail": "Si el email está registrado, recibirás un enlace de acceso."}


class VerifyBody(BaseModel):
    token: str


class GoogleTicketBody(BaseModel):
    ticket: str


@router.get("/google/config")
def google_login_config():
    from app.services.google_oauth import google_oauth_enabled

    return {"enabled": google_oauth_enabled()}


@router.post("/google/login/start")
def start_google_patient_login():
    from app.services.google_oauth import GoogleOAuthError, create_google_authorization_url

    try:
        authorization_url, oauth_state = create_google_authorization_url(
            flow="patient", purpose="login", return_to="/portal"
        )
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.code)
    return {"authorization_url": authorization_url, "state": oauth_state}


@router.post("/google/link/start")
def start_google_patient_link(patients: list[Patient] = Depends(current_patients)):
    from app.services.google_oauth import GoogleOAuthError, create_google_authorization_url

    email_hashes = {patient.email_hash for patient in patients}
    if len(email_hashes) != 1 or not next(iter(email_hashes), None):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="patient_account_identity_ambiguous")
    try:
        authorization_url, oauth_state = create_google_authorization_url(
            flow="patient",
            purpose="link",
            patient_email_hash=next(iter(email_hashes)),
            return_to="/portal/security",
        )
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.code)
    return {"authorization_url": authorization_url, "state": oauth_state}


@router.post("/verify")
def verify(body: VerifyBody, db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(body.token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Enlace caducado o no válido")
    email_hash = payload.get("sub")
    jti = payload.get("jti")
    if (payload.get("type") != "portal_link" or not isinstance(email_hash, str)
            or not re.fullmatch(r"[a-f0-9]{64}", email_hash) or not isinstance(jti, str)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Enlace caducado o no válido")
    token_data = store.consume_token(f"portal_login_link:{jti}")
    if not token_data or token_data.get("email_hash") != email_hash:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Enlace caducado o no válido")
    if not _eligible_patients(db, email_hash):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Portal no disponible")
    return {"access_token": _token(email_hash, "patient", SESSION_HOURS * 60), "token_type": "bearer"}


@router.get("/me")
def me(patients: list[Patient] = Depends(current_patients), db: Session = Depends(get_db)):
    clinics = _clinic_map(db, patients)
    names = {patient.full_name for patient in patients if patient.full_name}
    phones = {patient.phone for patient in patients if patient.phone}
    secondary_phones = {patient.phone_secondary for patient in patients if patient.phone_secondary}
    languages = {patient.preferred_language for patient in patients}
    email_delivery_statuses = {patient.email_delivery_status for patient in patients}
    suppression_reasons = {patient.email_suppression_reason for patient in patients if patient.email_suppression_reason}
    suppressed_at = max((patient.email_suppressed_at for patient in patients if patient.email_suppressed_at), default=None)
    return {
        "full_name": next(iter(names)) if len(names) == 1 else "Paciente",
        "email": patients[0].email,
        "phone": next(iter(phones)) if len(phones) == 1 else None,
        "phone_secondary": next(iter(secondary_phones)) if len(secondary_phones) == 1 else None,
        "preferred_language": next(iter(languages)) if len(languages) == 1 else "es",
        "email_delivery_status": next(iter(email_delivery_statuses)) if len(email_delivery_statuses) == 1 else "unknown",
        "email_is_suppressed": any(patient.email_is_suppressed for patient in patients),
        "email_suppression_reason": next(iter(suppression_reasons)) if len(suppression_reasons) == 1 else None,
        "email_suppressed_at": suppressed_at.isoformat() if suppressed_at else None,
        "clinics": [_clinic_payload(clinic) for clinic in clinics.values()],
    }


@router.patch("/preferences", response_model=UserPreferences)
def update_preferences(
    preferences: UserPreferencesUpdate,
    patients: list[Patient] = Depends(current_patients),
    db: Session = Depends(get_db),
):
    for patient in patients:
        patient.preferred_language = preferences.preferred_language
    db.commit()
    return {"preferred_language": preferences.preferred_language}


@router.get("/google/identity")
def google_identity(patients: list[Patient] = Depends(current_patients), db: Session = Depends(get_db)):
    from app.models.oauth import OAuthIdentity

    email_hash = patients[0].email_hash
    identity = db.query(OAuthIdentity).filter_by(
        provider="google", patient_email_hash=email_hash
    ).first()
    return {
        "linked": identity is not None,
        "provider": identity.provider if identity else None,
        "email": identity.provider_email if identity else None,
        "linked_at": identity.linked_at.isoformat() if identity else None,
    }


@router.delete("/google/identity")
def unlink_google_patient_identity(
    request: Request,
    patients: list[Patient] = Depends(current_patients),
    db: Session = Depends(get_db),
):
    from app.models.oauth import OAuthIdentity
    from app.services.audit import log_access

    email_hashes = {patient.email_hash for patient in patients}
    if len(email_hashes) != 1:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="patient_account_identity_ambiguous")
    identity = db.query(OAuthIdentity).filter_by(
        provider="google", patient_email_hash=next(iter(email_hashes))
    ).first()
    if identity:
        identity_id = identity.id
        db.delete(identity)
        db.flush()
        for patient in patients:
            log_access(
                db,
                action="oauth_identity_unlinked",
                resource_type="oauth_identity",
                resource_id=identity_id,
                patient_id=patient.id,
                clinic_id=patient.clinic_id,
                details="provider=google",
                request=request,
            )
    return {"linked": False}


@router.post("/google/exchange")
def exchange_google_patient_ticket(
    body: GoogleTicketBody,
    db: Session = Depends(get_db),
):
    from app.models.oauth import OAuthIdentity
    from app.services.google_oauth import GoogleOAuthError, consume_login_ticket

    try:
        ticket_data = consume_login_ticket(body.ticket, "patient_login")
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.code)
    if not ticket_data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="oauth_ticket_invalid")
    identity = db.query(OAuthIdentity).filter_by(
        id=ticket_data.get("identity_id"),
        provider="google",
        patient_email_hash=ticket_data.get("patient_email_hash"),
    ).first()
    email_hash = identity.patient_email_hash if identity else None
    patients = _eligible_patients(db, email_hash) if email_hash else []
    if not identity or not patients:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="oauth_account_unavailable")
    identity.last_used_at = datetime.utcnow()
    db.commit()
    return {"access_token": _token(email_hash, "patient", SESSION_HOURS * 60), "token_type": "bearer"}


@router.post("/google/link/complete")
def complete_google_patient_link(
    body: GoogleTicketBody,
    request: Request,
    patients: list[Patient] = Depends(current_patients),
    db: Session = Depends(get_db),
):
    from app.api.auth import _google_profile_from_ticket, _link_google_identity
    from app.services.google_oauth import GoogleOAuthError, consume_login_ticket

    try:
        ticket_data = consume_login_ticket(body.ticket, "patient_link")
    except GoogleOAuthError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=error.code)
    email_hashes = {patient.email_hash for patient in patients}
    if not ticket_data or len(email_hashes) != 1 or ticket_data.get("patient_email_hash") != next(iter(email_hashes)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="oauth_ticket_invalid")
    try:
        _link_google_identity(
            db,
            _google_profile_from_ticket(ticket_data),
            patient_email_hash=ticket_data["patient_email_hash"],
            request=request,
        )
    except Exception as error:
        from app.services.google_oauth import GoogleOAuthError

        if isinstance(error, GoogleOAuthError):
            raise HTTPException(status.HTTP_409_CONFLICT, detail=error.code)
        raise
    return {"linked": True, "return_to": "/portal/security"}


@router.get("/appointments")
def appointments(patients: list[Patient] = Depends(current_patients), db: Session = Depends(get_db)):
    patient_ids = [patient.id for patient in patients]
    clinics = _clinic_map(db, patients)
    rows = db.query(Consultation).join(Patient, Consultation.patient_id == Patient.id).filter(
        Patient.id.in_(patient_ids),
        Consultation.clinic_id == Patient.clinic_id,
        Consultation.consultation_type != "video",
    ).order_by(Consultation.scheduled_at.desc()).limit(100).all()
    now = datetime.utcnow()
    return [{"id": c.id, "start": c.scheduled_at.isoformat(), "doctor": c.doctor.full_name if c.doctor else None,
             "specialty": c.specialty, "type": c.consultation_type, "status": c.status,
             "clinic": _clinic_payload(clinics[c.clinic_id]),
             "can_cancel": c.status in (ConsultationStatus.CONFIRMED.value, ConsultationStatus.PENDING.value)
             and c.scheduled_at - now > timedelta(hours=CANCEL_MIN_HOURS)} for c in rows]


@router.post("/appointments/{cid}/cancel")
def cancel(
    cid: int,
    request: Request,
    patients: list[Patient] = Depends(current_patients),
    db: Session = Depends(get_db),
):
    patient_ids = [patient.id for patient in patients]
    c = db.query(Consultation).join(Patient, Consultation.patient_id == Patient.id).filter(
        Consultation.id == cid,
        Patient.id.in_(patient_ids),
        Consultation.clinic_id == Patient.clinic_id,
    ).first()
    if not c or c.consultation_type == "video":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if c.status not in (ConsultationStatus.CONFIRMED.value, ConsultationStatus.PENDING.value) or c.scheduled_at - datetime.utcnow() <= timedelta(hours=CANCEL_MIN_HOURS):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"Solo puedes anular con más de {CANCEL_MIN_HOURS} h de antelación; llama a la clínica")
    c.status = ConsultationStatus.CANCELLED.value
    c.updated_at = datetime.utcnow()
    c.video_provider = None
    c.video_room_name = None
    c.jitsi_room_name = None
    c.jitsi_room_url = None
    clinic = db.query(Clinic).filter_by(id=c.clinic_id).first()
    payload = {
        "appointment_id": str(c.id),
        "clinic_name": clinic.name if clinic and clinic.name else settings.APP_BRAND_NAME,
        "appointment_start_at": event_timestamp(c.scheduled_at),
        "timezone": getattr(clinic, "timezone", None) or "Europe/Madrid",
        "locale": c.patient.preferred_language if c.patient else "es",
    }
    if c.patient and c.patient.email:
        payload["recipient"] = {
            "email": c.patient.email,
            "display_name": c.patient.full_name,
            "preferred_language": c.patient.preferred_language,
        }
    enqueue_event(
        db,
        create_event(
            event_type="AppointmentCancelled",
            tenant_id=str(c.clinic_id),
            request_id=request_id_for(request),
            producer="patient_engagement",
            payload=payload,
        ),
    )
    db.commit()
    return {"status": c.status}


@router.get("/documents")
def documents(patients: list[Patient] = Depends(current_patients), db: Session = Depends(get_db)):
    patient_ids = [patient.id for patient in patients]
    clinics = _clinic_map(db, patients)
    rows = db.query(ClinicalDocument).join(Patient, ClinicalDocument.patient_id == Patient.id).filter(
        Patient.id.in_(patient_ids),
        ClinicalDocument.clinic_id == Patient.clinic_id,
        ClinicalDocument.status == "issued",
    ).order_by(ClinicalDocument.id.desc()).all()
    return [{"id": r.id, "number": r.number, "title": r.title, "created_at": r.created_at.isoformat(),
             "clinic": _clinic_payload(clinics[r.clinic_id])} for r in rows]


@router.get("/documents/{doc_id}/pdf")
def document_pdf(doc_id: int, patients: list[Patient] = Depends(current_patients), db: Session = Depends(get_db)):
    from app.api.documents import render_document_pdf

    patient_ids = [patient.id for patient in patients]
    d = db.query(ClinicalDocument).join(Patient, ClinicalDocument.patient_id == Patient.id).filter(
        ClinicalDocument.id == doc_id,
        Patient.id.in_(patient_ids),
        ClinicalDocument.clinic_id == Patient.clinic_id,
        ClinicalDocument.status == "issued",
    ).first()
    if not d:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return Response(render_document_pdf(db, d), media_type="application/pdf", headers={"Content-Disposition": f"inline; filename={d.number}.pdf"})


@router.get("/invoices")
def invoices(patients: list[Patient] = Depends(current_patients), db: Session = Depends(get_db)):
    patient_ids = [patient.id for patient in patients]
    clinics = _clinic_map(db, patients)
    rows = db.query(PatientInvoice).join(Patient, PatientInvoice.patient_id == Patient.id).filter(
        Patient.id.in_(patient_ids),
        PatientInvoice.clinic_id == Patient.clinic_id,
        PatientInvoice.payer_type == "patient",
        PatientInvoice.status != "cancelled",
    ).order_by(PatientInvoice.id.desc()).all()
    return [{"id": r.id, "number": r.number, "date": r.issue_date.isoformat(), "total": float(r.total),
             "status": r.status, "clinic": _clinic_payload(clinics[r.clinic_id])} for r in rows]
