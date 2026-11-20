"""Prescriptions API: create, list, and generate PDF for electronic recipes."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db.session import get_db
from app.models.prescription import Prescription, PrescriptionItem
from app.models.user import User
from app.services.audit import log_access

router = APIRouter()


# --- Schemas ---

class PrescriptionItemCreate(BaseModel):
    medication_name: str = Field(..., min_length=1, max_length=200)
    dosage: str = Field(..., min_length=1, max_length=100)
    frequency: str = Field(..., min_length=1, max_length=200)
    duration: str = Field("", max_length=100)
    route: str = Field("", max_length=100)
    instructions: str = Field("", max_length=1000)


class PrescriptionCreate(BaseModel):
    consultation_id: int | None = None
    patient_id: int
    diagnosis: str = Field("", max_length=2000)
    notes: str = Field("", max_length=2000)
    items: list[PrescriptionItemCreate]


class PrescriptionItemResponse(BaseModel):
    id: int
    medication_name: str
    dosage: str
    frequency: str
    duration: str
    route: str
    instructions: str


class PrescriptionResponse(BaseModel):
    id: int
    consultation_id: int | None
    patient_id: int
    doctor_id: int
    diagnosis: str
    notes: str
    prescription_date: str
    status: str
    items: list[PrescriptionItemResponse]
    created_at: str


# --- Endpoints ---

@router.post("", response_model=dict)
def create_prescription(
    payload: PrescriptionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new prescription. Doctor only."""
    role = getattr(current_user, "role", None)
    if role not in ("owner", "specialist", "it_admin", "medical_admin") and not current_user.is_medical_professional:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only doctors can create prescriptions")

    # Verify patient exists
    from app.models.user import Patient
    patient = db.query(Patient).filter(Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    # If consultation_id provided, verify it belongs to the doctor
    if payload.consultation_id:
        from app.models.consultation import Consultation
        consultation = db.query(Consultation).filter(Consultation.id == payload.consultation_id).first()
        if not consultation:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consultation not found")
        if consultation.doctor_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this consultation")

    prescription = Prescription(
        consultation_id=payload.consultation_id,
        patient_id=payload.patient_id,
        doctor_id=current_user.id,
        clinic_id=patient.clinic_id,
        diagnosis=payload.diagnosis,
        notes=payload.notes,
        prescription_date=datetime.utcnow().date(),
    )
    db.add(prescription)
    db.flush()

    for item_data in payload.items:
        item = PrescriptionItem(
            prescription_id=prescription.id,
            medication_name=item_data.medication_name,
            dosage=item_data.dosage,
            frequency=item_data.frequency,
            duration=item_data.duration,
            route=item_data.route,
            instructions=item_data.instructions,
        )
        db.add(item)

    db.commit()
    db.refresh(prescription)

    log_access(
        db, "CREATE_PRESCRIPTION", "Prescription", prescription.id,
        user_id=current_user.id,
        patient_id=payload.patient_id,
        clinic_id=patient.clinic_id,
        details=f"Prescription with {len(payload.items)} items"
    )

    return {
        "id": prescription.id,
        "message": "Prescription created successfully",
        "items_count": len(payload.items),
    }


@router.get("/patient/{patient_id}")
def list_patient_prescriptions(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all prescriptions for a patient."""
    role = getattr(current_user, "role", None)
    allowed = {"owner", "specialist", "it_admin", "medical_admin"}
    if not current_user.is_medical_professional and not current_user.is_superuser and role not in allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    prescriptions = (
        db.query(Prescription)
        .filter(Prescription.patient_id == patient_id)
        .order_by(Prescription.prescription_date.desc())
        .all()
    )

    return [
        {
            "id": p.id,
            "prescription_date": p.prescription_date.isoformat() if p.prescription_date else None,
            "diagnosis": p.diagnosis,
            "status": p.status,
            "doctor_id": p.doctor_id,
            "doctor_name": p.doctor.full_name if p.doctor else "Unknown",
            "items": [
                {
                    "medication_name": item.medication_name,
                    "dosage": item.dosage,
                    "frequency": item.frequency,
                    "duration": item.duration,
                }
                for item in p.items
            ],
        }
        for p in prescriptions
    ]


@router.get("/{prescription_id}")
def get_prescription(
    prescription_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a specific prescription with all items."""
    prescription = db.query(Prescription).filter(Prescription.id == prescription_id).first()
    if not prescription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found")

    # Authorize
    if prescription.doctor_id != current_user.id:
        role = getattr(current_user, "role", None)
        if role not in ("owner", "it_admin", "medical_admin"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    return {
        "id": prescription.id,
        "consultation_id": prescription.consultation_id,
        "patient_id": prescription.patient_id,
        "patient_name": prescription.patient.full_name if prescription.patient else "Unknown",
        "doctor_id": prescription.doctor_id,
        "doctor_name": prescription.doctor.full_name if prescription.doctor else "Unknown",
        "diagnosis": prescription.diagnosis,
        "notes": prescription.notes,
        "prescription_date": prescription.prescription_date.isoformat() if prescription.prescription_date else None,
        "status": prescription.status,
        "items": [
            {
                "id": item.id,
                "medication_name": item.medication_name,
                "dosage": item.dosage,
                "frequency": item.frequency,
                "duration": item.duration,
                "route": item.route,
                "instructions": item.instructions,
            }
            for item in prescription.items
        ],
        "created_at": prescription.created_at.isoformat() if prescription.created_at else None,
    }


@router.post("/{prescription_id}/cancel")
def cancel_prescription(
    prescription_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cancel a prescription."""
    prescription = db.query(Prescription).filter(Prescription.id == prescription_id).first()
    if not prescription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prescription not found")

    if prescription.doctor_id != current_user.id:
        role = getattr(current_user, "role", None)
        if role not in ("owner", "it_admin", "medical_admin"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    prescription.status = "cancelled"
    prescription.updated_at = datetime.utcnow()
    db.commit()

    log_access(
        db, "CANCEL_PRESCRIPTION", "Prescription", prescription_id,
        user_id=current_user.id,
        patient_id=prescription.patient_id,
        details="Prescription cancelled"
    )

    return {"id": prescription.id, "status": prescription.status}
