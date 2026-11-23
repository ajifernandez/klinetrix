"""FHIR export add-on: FHIR R4 Bundle export for patient interoperability.

Gated at router level — returns 402 immediately if the clinic hasn't
purchased the add-on, without executing any endpoint logic.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.permissions import clinic_has_addon, require_addon, require_perm
from app.db.session import get_db
from app.models.consultation import Consultation
from app.models.consent import PatientConsent
from app.models.prescription import Prescription
from app.models.user import Patient, User

router = APIRouter()
ADDON = "fhir_export"


def _log_access(db: Session, action: str, resource: str, resource_id: int, *, user_id: int | None = None, patient_id: int | None = None, clinic_id: int | None = None, request: Request | None = None):
    """Minimal audit log — mirrors the pattern in rgpd.py."""
    from app.models.clinic_ops import AuditLog

    db.add(AuditLog(
        clinic_id=clinic_id,
        user_id=user_id,
        action=action,
        resource_type=resource,
        resource_id=resource_id,
        details=f"patient_id={patient_id}",
        ip_address=request.client.host if request else None,
    ))
    db.commit()


def _ensure_same_clinic(obj, user):
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if not user.is_superuser and getattr(obj, "clinic_id", None) != user.clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return obj


@router.get("/export/{patient_id}/fhir")
def export_patient_fhir(
    patient_id: int,
    request: Request,
    current_user=Depends(require_addon(ADDON)),
    db: Session = Depends(get_db),
):
    """FHIR R4 Bundle: Patient, Encounter, MedicationRequest, Consent.

    For interoperability with regional HCE (Historia Clínica Electrónica) systems.
    """
    from app.core.permissions import has_perm

    patient = _ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)
    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    pid = f"patient-{patient.id}"
    iso = lambda d: d.isoformat() if d else None  # noqa: E731

    entries: list[dict] = [
        {
            "resource": {
                "resourceType": "Patient",
                "id": pid,
                "identifier": (
                    [{"system": "urn:oid:1.3.6.1.4.1.0", "value": patient.tax_id}]
                    if patient.tax_id
                    else []
                ),
                "name": [{"text": patient.full_name}],
                "telecom": [
                    t
                    for t in (
                        {"system": "email", "value": patient.email},
                        {"system": "phone", "value": patient.phone},
                    )
                    if t["value"]
                ],
                "address": [{"text": patient.address}] if patient.address else [],
            }
        }
    ]

    # Encounters (consultations)
    for c in db.query(Consultation).filter(Consultation.patient_id == patient_id).all():
        entries.append(
            {
                "resource": {
                    "resourceType": "Encounter",
                    "id": f"encounter-{c.id}",
                    "status": {
                        "completed": "finished",
                        "cancelled": "cancelled",
                        "in_progress": "in-progress",
                    }.get(c.status, "planned"),
                    "class": {
                        "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                        "code": "VR" if c.consultation_type == "video" else "AMB",
                    },
                    "subject": {"reference": f"Patient/{pid}"},
                    "period": {"start": iso(c.scheduled_at), "end": iso(c.ended_at)},
                    "reasonCode": (
                        [{"text": c.reason_for_visit}] if c.reason_for_visit else []
                    ),
                }
            }
        )

    # MedicationRequest (prescriptions)
    for r in db.query(Prescription).filter(Prescription.patient_id == patient_id).all():
        for i, item in enumerate(r.items):
            entries.append(
                {
                    "resource": {
                        "resourceType": "MedicationRequest",
                        "id": f"rx-{r.id}-{i}",
                        "status": "active" if r.status == "active" else "cancelled",
                        "intent": "order",
                        "medicationCodeableConcept": {"text": item.medication_name},
                        "subject": {"reference": f"Patient/{pid}"},
                        "authoredOn": iso(r.prescription_date),
                        "dosageInstruction": [
                            {
                                "text": f"{item.dosage} {item.frequency} {item.duration or ''}".strip()
                            }
                        ],
                    }
                }
            )

    # Consent
    for k in db.query(PatientConsent).filter(PatientConsent.patient_id == patient_id).all():
        entries.append(
            {
                "resource": {
                    "resourceType": "Consent",
                    "id": f"consent-{k.id}",
                    "status": "active" if k.is_active else "inactive",
                    "scope": {"coding": [{"code": "patient-privacy"}]},
                    "category": [{"text": k.consent_type}],
                    "patient": {"reference": f"Patient/{pid}"},
                    "dateTime": iso(k.consented_at),
                }
            }
        )

    _log_access(
        db,
        "EXPORT_FHIR",
        "Patient",
        patient_id,
        user_id=current_user.id,
        patient_id=patient_id,
        clinic_id=patient.clinic_id,
        request=request,
    )

    return {
        "resourceType": "Bundle",
        "type": "collection",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "entry": entries,
    }
