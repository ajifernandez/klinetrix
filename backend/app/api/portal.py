"""Patient portal (add-on `patient_portal`): passwordless login by e-mail link, then read-only access to the
patient's own appointments, prescriptions, documents and invoices, plus cancelling an upcoming appointment."""
import os
from datetime import datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.permissions import clinic_has_addon
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.clinic_ops import PatientInvoice
from app.models.consultation import Consultation, ConsultationStatus
from app.models.documents import ClinicalDocument
from app.models.prescription import Prescription
from app.models.user import Patient, User
from app.services import patients as patient_svc
from app.services.email import get_email_service
from app.services.patient_access import waiting_room_url
from app.services.video_rooms import consultation_video_url

router = APIRouter()
settings = get_settings()
bearer = OAuth2PasswordBearer(tokenUrl="/api/v1/portal/verify", auto_error=True)
ADDON = "patient_portal"
LINK_MINUTES = 15
SESSION_HOURS = 12
CANCEL_MIN_HOURS = 2


def _token(sub: int, kind: str, minutes: int) -> str:
    return jwt.encode({"sub": str(sub), "type": kind, "exp": datetime.utcnow() + timedelta(minutes=minutes)},
                      settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def current_patient(token: str = Depends(bearer), db: Session = Depends(get_db)) -> Patient:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    if payload.get("type") != "patient":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    p = db.query(Patient).filter(Patient.id == int(payload["sub"])).first()
    if not p or not clinic_has_addon(db, p.clinic_id, ADDON):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Portal no disponible")
    return p


class LinkRequest(BaseModel):
    email: EmailStr
    clinic: str | None = None


@router.post("/login-link")
def login_link(body: LinkRequest, db: Session = Depends(get_db)):
    """Always answers the same, so it cannot be used to discover which e-mails are patients."""
    q = db.query(Clinic).filter(Clinic.is_active.is_(True), Clinic.status != "suspended")
    clinic = (q.filter(Clinic.slug == body.clinic).first() if body.clinic else q.order_by(Clinic.id).first())
    if clinic and clinic_has_addon(db, clinic.id, ADDON):
        patient = patient_svc.find_by_email(db, clinic.id, body.email)
        if patient:
            base = os.getenv("FRONTEND_BASE_URL", "").rstrip("/")
            url = f"{base}/portal/verify?token={_token(patient.id, 'portal_link', LINK_MINUTES)}"
            try:
                get_email_service().send_portal_link(patient.email, patient.full_name or "", url, clinic.name)
            except Exception as exc:  # noqa: BLE001
                print(f"Portal link email failed: {exc}")
    return {"detail": "Si el email está registrado, recibirás un enlace de acceso."}


class VerifyBody(BaseModel):
    token: str


@router.post("/verify")
def verify(body: VerifyBody, db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(body.token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Enlace caducado o no válido")
    if payload.get("type") != "portal_link":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Enlace caducado o no válido")
    p = db.query(Patient).filter(Patient.id == int(payload["sub"])).first()
    if not p or not clinic_has_addon(db, p.clinic_id, ADDON):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Portal no disponible")
    return {"access_token": _token(p.id, "patient", SESSION_HOURS * 60), "token_type": "bearer"}


@router.get("/me")
def me(p: Patient = Depends(current_patient), db: Session = Depends(get_db)):
    c = db.query(Clinic).filter(Clinic.id == p.clinic_id).first()
    return {"full_name": p.full_name, "email": p.email, "phone": p.phone,
            "clinic": {"name": c.name, "logo_url": c.logo_url, "phone": c.phone, "email": c.email} if c else None}


@router.get("/appointments")
def appointments(p: Patient = Depends(current_patient), db: Session = Depends(get_db)):
    rows = db.query(Consultation).filter(Consultation.patient_id == p.id).order_by(Consultation.scheduled_at.desc()).limit(100).all()
    now = datetime.utcnow()
    return [{"id": c.id, "start": c.scheduled_at.isoformat(), "doctor": c.doctor.full_name if c.doctor else None,
             "specialty": c.specialty, "type": c.consultation_type, "status": c.status,
             "room_url": waiting_room_url(c.id) if consultation_video_url(c) else None,
             "can_cancel": c.status in (ConsultationStatus.CONFIRMED.value, ConsultationStatus.PENDING.value)
             and c.scheduled_at - now > timedelta(hours=CANCEL_MIN_HOURS)} for c in rows]


@router.post("/appointments/{cid}/cancel")
def cancel(cid: int, p: Patient = Depends(current_patient), db: Session = Depends(get_db)):
    c = db.query(Consultation).filter(Consultation.id == cid, Consultation.patient_id == p.id).first()
    if not c:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if c.status not in (ConsultationStatus.CONFIRMED.value, ConsultationStatus.PENDING.value) or c.scheduled_at - datetime.utcnow() <= timedelta(hours=CANCEL_MIN_HOURS):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"Solo puedes anular con más de {CANCEL_MIN_HOURS} h de antelación; llama a la clínica")
    c.status = ConsultationStatus.CANCELLED.value
    c.video_provider = None
    c.video_room_name = None
    c.jitsi_room_name = None
    c.jitsi_room_url = None
    db.commit()
    return {"status": c.status}


@router.get("/prescriptions")
def prescriptions(p: Patient = Depends(current_patient), db: Session = Depends(get_db)):
    rows = db.query(Prescription).filter(Prescription.patient_id == p.id, Prescription.status == "active").order_by(Prescription.id.desc()).all()
    return [{"id": r.id, "date": r.prescription_date.isoformat() if r.prescription_date else None,
             "doctor": r.doctor.full_name if r.doctor else None,
             "items": [{"name": i.medication_name, "dosage": i.dosage, "frequency": i.frequency, "duration": i.duration} for i in r.items]} for r in rows]


@router.get("/documents")
def documents(p: Patient = Depends(current_patient), db: Session = Depends(get_db)):
    rows = db.query(ClinicalDocument).filter(ClinicalDocument.patient_id == p.id, ClinicalDocument.status == "issued").order_by(ClinicalDocument.id.desc()).all()
    return [{"id": r.id, "number": r.number, "title": r.title, "created_at": r.created_at.isoformat()} for r in rows]


@router.get("/documents/{doc_id}/pdf")
def document_pdf(doc_id: int, p: Patient = Depends(current_patient), db: Session = Depends(get_db)):
    from app.api.documents import render_document_pdf

    d = db.query(ClinicalDocument).filter(ClinicalDocument.id == doc_id, ClinicalDocument.patient_id == p.id, ClinicalDocument.status == "issued").first()
    if not d:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return Response(render_document_pdf(db, d), media_type="application/pdf", headers={"Content-Disposition": f"inline; filename={d.number}.pdf"})


@router.get("/invoices")
def invoices(p: Patient = Depends(current_patient), db: Session = Depends(get_db)):
    rows = db.query(PatientInvoice).filter(PatientInvoice.patient_id == p.id, PatientInvoice.payer_type == "patient",
                                           PatientInvoice.status != "cancelled").order_by(PatientInvoice.id.desc()).all()
    return [{"id": r.id, "number": r.number, "date": r.issue_date.isoformat(), "total": float(r.total), "status": r.status} for r in rows]
