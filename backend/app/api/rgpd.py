"""RGPD compliance API: audit logs, consent management, data export, right to be forgotten."""
import json
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.api.auth import get_current_user
from app.core.permissions import clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.consent import PatientConsent
from app.models.user import Patient, User
from app.models.consultation import Consultation
from app.models.history import ClinicalRecord
from app.services.audit import log_access, get_patient_audit_logs, get_clinic_audit_logs, purge_old_logs

router = APIRouter()


# --- Audit Log Endpoints ---

@router.get("/audit/logs")
def get_audit_logs(
    patient_id: Optional[int] = Query(None, description="Filter by patient"),
    clinic_id: Optional[int] = Query(None, description="Filter by clinic"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get audit logs. Requires admin role."""
    if not has_perm(current_user, "audit.view"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    if not current_user.is_superuser:
        clinic_id = current_user.clinic_id  # tenants can only read their own clinic's logs
        if patient_id:
            ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    if patient_id:
        logs = get_patient_audit_logs(db, patient_id, limit, offset)
    elif clinic_id:
        logs = get_clinic_audit_logs(db, clinic_id, limit, offset)
    else:
        # Superadmin can see all logs
        if not current_user.is_superuser:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Must specify patient_id or clinic_id")
        logs = (
            db.query(AuditLog)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
            .offset(offset)
            .all()
        )

    return [
        {
            "id": log.id,
            "user_id": log.user_id,
            "user_email": log.user_email,
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "patient_id": log.patient_id,
            "clinic_id": log.clinic_id,
            "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat() if log.created_at else None,
            "details": log.details,
        }
        for log in logs
    ]


@router.get("/audit/patient/{patient_id}")
def get_patient_audit_logs_endpoint(
    patient_id: int,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get audit logs for a specific patient. Available to authorized users."""
    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    logs = get_patient_audit_logs(db, patient_id, limit, offset)
    return [
        {
            "id": log.id,
            "user_email": log.user_email,
            "action": log.action,
            "resource_type": log.resource_type,
            "created_at": log.created_at.isoformat() if log.created_at else None,
            "ip_address": log.ip_address,
            "details": log.details,
        }
        for log in logs
    ]


@router.post("/audit/purge")
def purge_old_audit_logs(
    retention_days: int = Query(365, ge=30, le=2555),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Purge audit logs older than retention period. Superadmin only."""
    if not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    count = purge_old_logs(db, retention_days)
    return {"purged": count, "retention_days": retention_days}


# --- Consent Endpoints ---

class ConsentBody(BaseModel):
    signature: str | None = Field(None, max_length=400_000)  # PNG data URL drawn by the patient


@router.post("/consent/{patient_id}")
def record_consent(
    patient_id: int,
    request: Request,
    body: ConsentBody | None = None,
    consent_type: str = Query("data_processing"),
    version: str = Query("1.0"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record patient consent. Patient or authorized staff can create consent."""
    if not (has_perm(current_user, "patients.write") or has_perm(current_user, "clinical.write")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    consent = PatientConsent(
        patient_id=patient_id,
        clinic_id=patient.clinic_id,
        consent_type=consent_type,
        version=version,
        is_active=True,
        consented_at=datetime.utcnow(),
        ip_address=request.client.host if request.client else None,
        signature=body.signature if body and (body.signature or "").startswith("data:image/png;base64,") else None,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)

    # Log the consent
    log_access(
        db, "CREATE_CONSENT", "PatientConsent", consent.id,
        user_id=current_user.id if isinstance(current_user, User) else None,
        patient_id=patient_id,
        clinic_id=patient.clinic_id,
        details=f"Consent type: {consent_type}, version: {version}",
        request=request
    )

    return {"id": consent.id, "consented_at": consent.consented_at.isoformat(), "version": consent.version}


@router.post("/consent/{patient_id}/revoke")
def revoke_consent(
    patient_id: int,
    request: Request,
    consent_type: str = Query("data_processing"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke patient consent."""
    if not (has_perm(current_user, "patients.write") or has_perm(current_user, "clinical.write")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    consent = (
        db.query(PatientConsent)
        .filter(
            PatientConsent.patient_id == patient_id,
            PatientConsent.consent_type == consent_type,
            PatientConsent.is_active.is_(True),
        )
        .order_by(PatientConsent.consented_at.desc())
        .first()
    )
    if not consent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active consent not found")

    consent.is_active = False
    consent.revoked_at = datetime.utcnow()
    db.commit()

    log_access(
        db, "REVOKE_CONSENT", "PatientConsent", consent.id,
        user_id=current_user.id if isinstance(current_user, User) else None,
        patient_id=patient_id,
        details=f"Consent type: {consent_type} revoked",
        request=request
    )

    return {"revoked": True, "revoked_at": consent.revoked_at.isoformat()}


@router.get("/consent/{patient_id}")
def get_patient_consents(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all consents for a patient."""
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    consents = db.query(PatientConsent).filter(
        PatientConsent.patient_id == patient_id
    ).order_by(PatientConsent.consented_at.desc()).all()

    return [
        {
            "id": c.id,
            "consent_type": c.consent_type,
            "version": c.version,
            "is_active": c.is_active,
            "consented_at": c.consented_at.isoformat() if c.consented_at else None,
            "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
            "signed": bool(c.signature),
        }
        for c in consents
    ]


# --- Data Export (Portability) ---

@router.get("/export/{patient_id}")
def export_patient_data(
    patient_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export all patient data in JSON format (data portability right)."""
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    # Authorize: authorized staff
    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    consultations = db.query(Consultation).filter(
        Consultation.patient_id == patient_id
    ).all()

    records = db.query(ClinicalRecord).filter(
        ClinicalRecord.patient_id == patient_id
    ).all()

    consents = db.query(PatientConsent).filter(
        PatientConsent.patient_id == patient_id
    ).all()

    export_data = {
        "export_date": datetime.utcnow().isoformat(),
        "patient": {
            "id": patient.id,
            "full_name": patient.full_name,
            "email": patient.email,
            "phone": patient.phone,
            "created_at": patient.created_at.isoformat() if patient.created_at else None,
        },
        "consultations": [
            {
                "id": c.id,
                "specialty": c.specialty,
                "scheduled_at": c.scheduled_at.isoformat() if c.scheduled_at else None,
                "status": c.status,
                "reason": c.reason_for_visit,
                "notes": c.notes,
            }
            for c in consultations
        ],
        "clinical_records": [
            {
                "id": r.id,
                "chief_complaint": r.chief_complaint,
                "assessment": r.assessment,
                "plan": r.plan,
                "medications": r.medications,
                "allergies": r.allergies,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        "consents": [
            {
                "type": c.consent_type,
                "version": c.version,
                "is_active": c.is_active,
                "consented_at": c.consented_at.isoformat() if c.consented_at else None,
            }
            for c in consents
        ],
    }

    log_access(
        db, "EXPORT_DATA", "Patient", patient_id,
        user_id=current_user.id if isinstance(current_user, User) else None,
        patient_id=patient_id,
        details="Full data export requested",
        request=request
    )

    return export_data


# --- Right to be Forgotten ---

@router.get("/export/{patient_id}/fhir")
def export_patient_fhir(
    patient_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """FHIR R4 Bundle (add-on fhir_export): Patient, Encounter, MedicationRequest, Consent. For interoperability with regional HCE systems."""
    from app.core.permissions import clinic_has_addon
    from app.models.prescription import Prescription

    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    if not current_user.is_superuser and not clinic_has_addon(db, current_user.clinic_id, "fhir_export"):
        raise HTTPException(status_code=status.HTTP_402_PAYMENT_REQUIRED, detail="La exportación FHIR es un add-on no contratado")
    pid = f"patient-{patient.id}"
    iso = lambda d: d.isoformat() if d else None  # noqa: E731
    entries = [{"resource": {
        "resourceType": "Patient", "id": pid,
        "identifier": [{"system": "urn:oid:1.3.6.1.4.1.0", "value": patient.tax_id}] if patient.tax_id else [],
        "name": [{"text": patient.full_name}],
        "telecom": [t for t in ({"system": "email", "value": patient.email}, {"system": "phone", "value": patient.phone}) if t["value"]],
        "address": [{"text": patient.address}] if patient.address else [],
    }}]
    for c in db.query(Consultation).filter(Consultation.patient_id == patient_id).all():
        entries.append({"resource": {
            "resourceType": "Encounter", "id": f"encounter-{c.id}", "status": {"completed": "finished", "cancelled": "cancelled", "in_progress": "in-progress"}.get(c.status, "planned"),
            "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "VR" if c.consultation_type == "video" else "AMB"},
            "subject": {"reference": f"Patient/{pid}"}, "period": {"start": iso(c.scheduled_at), "end": iso(c.ended_at)},
            "reasonCode": [{"text": c.reason_for_visit}] if c.reason_for_visit else [],
        }})
    for r in db.query(Prescription).filter(Prescription.patient_id == patient_id).all():
        for i, item in enumerate(r.items):
            entries.append({"resource": {
                "resourceType": "MedicationRequest", "id": f"rx-{r.id}-{i}", "status": "active" if r.status == "active" else "cancelled", "intent": "order",
                "medicationCodeableConcept": {"text": item.medication_name}, "subject": {"reference": f"Patient/{pid}"},
                "authoredOn": iso(r.prescription_date),
                "dosageInstruction": [{"text": f"{item.dosage} {item.frequency} {item.duration or ''}".strip()}],
            }})
    for k in db.query(PatientConsent).filter(PatientConsent.patient_id == patient_id).all():
        entries.append({"resource": {
            "resourceType": "Consent", "id": f"consent-{k.id}", "status": "active" if k.is_active else "inactive",
            "scope": {"coding": [{"code": "patient-privacy"}]}, "category": [{"text": k.consent_type}],
            "patient": {"reference": f"Patient/{pid}"}, "dateTime": iso(k.consented_at),
        }})
    log_access(db, "EXPORT_FHIR", "Patient", patient_id, user_id=current_user.id, patient_id=patient_id, clinic_id=patient.clinic_id, request=request)
    return {"resourceType": "Bundle", "type": "collection", "timestamp": datetime.utcnow().isoformat() + "Z", "entry": entries}


@router.delete("/forget/{patient_id}", status_code=200)
def right_to_be_forgotten(
    patient_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Anonymize all patient data (right to be forgotten). Superadmin or admin only."""
    if not has_perm(current_user, "settings.manage") and not (
        current_user.is_superuser or current_user.role == "medical_admin"
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

    # Anonymize patient data instead of hard delete (legal requirement)
    patient.full_name = f"ANON-{patient.id}"
    patient.email = f"anon-{patient.id}@deleted.local"
    patient.phone = None
    patient.tax_id = None
    patient.address = None
    from app.services.records import rehash_patient

    # Anonymize related data
    db.query(Consultation).filter(Consultation.patient_id == patient_id).update(
        {"reason_for_visit": None, "notes": None}
    )
    db.query(ClinicalRecord).filter(ClinicalRecord.patient_id == patient_id).update(
        {
            "chief_complaint": "ANONYMIZED",
            "background": "ANONYMIZED",
            "assessment": "ANONYMIZED",
            "plan": "ANONYMIZED",
            "allergies": "ANONYMIZED",
            "medications": "ANONYMIZED",
        }
    )
    db.flush()
    rehash_patient(db, patient_id)  # anonymisation is a logged legal action: re-seal the chain so verification stays valid

    # Revoke all consents
    db.query(PatientConsent).filter(
        PatientConsent.patient_id == patient_id,
        PatientConsent.is_active.is_(True)
    ).update({"is_active": False, "revoked_at": datetime.utcnow()})

    db.commit()

    log_access(
        db, "RIGHT_TO_FORGET", "Patient", patient_id,
        user_id=current_user.id if isinstance(current_user, User) else None,
        patient_id=patient_id,
        details="Patient data anonymized per RGPD right to be forgotten",
        request=request
    )

    return {"anonymized": True, "patient_id": patient_id}
