"""Prescriptions API: create, list, and generate PDF for electronic recipes."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.permissions import clinic_scoped, ensure_same_clinic, has_perm, require_perm
from app.db.session import get_db
from app.models.consultation import Consultation
from app.models.prescription import Prescription, PrescriptionItem
from app.models.user import Patient, User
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

# nginx redirects single-segment API paths to their trailing-slash form (redirect_slashes is off here),
# so root routes are registered both ways.
@router.post("/", response_model=dict, include_in_schema=False)
@router.post("", response_model=dict)
def create_prescription(
    payload: PrescriptionCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new prescription. Doctor only."""
    if not has_perm(current_user, "clinical.write"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only doctors can create prescriptions")

    # Verify patient exists
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == payload.patient_id).first(), current_user)

    # If consultation_id provided, verify it belongs to the doctor
    if payload.consultation_id:
        consultation = ensure_same_clinic(db.query(Consultation).filter(Consultation.id == payload.consultation_id).first(), current_user)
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
        details=f"Prescription with {len(payload.items)} items",
        request=request
    )

    return {
        "id": prescription.id,
        "message": "Prescription created successfully",
        "items_count": len(payload.items),
    }


# Small built-in table of well-known risky pairs (substring match on the drug name). NOT a replacement for a
# drug database: it flags the obvious ones so the doctor double-checks. ponytail: swap for CIMA/AEMPS data later.
INTERACTIONS = [
    (("warfarina", "acenocumarol", "sintrom"), ("ibuprofeno", "naproxeno", "diclofenaco", "aspirina", "ácido acetilsalicílico", "ketorolaco"), "Anticoagulante + AINE/antiagregante: riesgo de hemorragia"),
    (("enalapril", "lisinopril", "ramipril", "losartán", "valsartán"), ("ibuprofeno", "naproxeno", "diclofenaco"), "IECA/ARA-II + AINE: riesgo de fallo renal y menor efecto antihipertensivo"),
    (("enalapril", "lisinopril", "ramipril", "losartán", "valsartán"), ("espironolactona", "potasio"), "IECA/ARA-II + ahorrador de potasio: riesgo de hiperpotasemia"),
    (("sildenafilo", "tadalafilo"), ("nitroglicerina", "isosorbida"), "Inhibidor PDE5 + nitrato: hipotensión grave (contraindicado)"),
    (("simvastatina", "atorvastatina"), ("claritromicina", "eritromicina", "itraconazol"), "Estatina + macrólido/azol: riesgo de rabdomiólisis"),
    (("metformina",), ("contraste yodado",), "Metformina + contraste yodado: suspender temporalmente"),
    (("tramadol", "fluoxetina", "sertralina", "paroxetina"), ("tramadol", "fluoxetina", "sertralina", "paroxetina", "linezolid"), "Combinación serotoninérgica: riesgo de síndrome serotoninérgico"),
]
ALLERGY_CLASSES = {"penicilina": ("amoxicilina", "ampicilina", "penicilina", "amoxicilina-clavulánico", "augmentine"),
                   "aines": ("ibuprofeno", "naproxeno", "diclofenaco", "aspirina", "ketorolaco", "dexketoprofeno"),
                   "sulfamidas": ("sulfametoxazol", "cotrimoxazol")}


class CheckBody(BaseModel):
    patient_id: int
    medications: list[str] = Field(min_length=1, max_length=30)


@router.post("/check")
def check_prescription(body: CheckBody, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Warnings BEFORE issuing: allergy match, duplicate of an active medication, known risky combinations."""
    from app.models.history import ClinicalRecord

    if not has_perm(current_user, "clinical.write"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == body.patient_id).first(), current_user)
    new = [m.strip().lower() for m in body.medications if m.strip()]
    warnings: list[dict] = []
    allergies = " ".join(
        (r.allergies or "") for r in db.query(ClinicalRecord).filter(ClinicalRecord.patient_id == patient.id).order_by(ClinicalRecord.created_at.desc()).limit(5)
    ).lower()
    for m in new:
        if allergies and m in allergies:
            warnings.append({"level": "danger", "message": f"{m}: el paciente tiene registrada alergia a este fármaco"})
        for cls, drugs in ALLERGY_CLASSES.items():
            if cls in allergies and any(d in m for d in drugs):
                warnings.append({"level": "danger", "message": f"{m}: alergia registrada a {cls}"})
    active = [i.medication_name.lower() for rx in db.query(Prescription).filter(Prescription.patient_id == patient.id, Prescription.status == "active").all() for i in rx.items]
    for m in new:
        if any(m in a or a in m for a in active):
            warnings.append({"level": "warning", "message": f"{m}: ya hay una receta activa con este medicamento"})
    pool = new + active
    for a_set, b_set, msg in INTERACTIONS:
        hit_a = [m for m in pool if any(x in m for x in a_set)]
        hit_b = [m for m in pool if any(x in m for x in b_set) and m not in hit_a]
        if hit_a and hit_b and (any(m in new for m in hit_a + hit_b)):
            warnings.append({"level": "warning", "message": f"{', '.join(sorted(set(hit_a + hit_b)))}: {msg}"})
    return {"warnings": warnings}


def _rx_out(p: Prescription) -> dict:
    return {
        "id": p.id,
        "patient_id": p.patient_id,
        "patient_name": p.patient.full_name if p.patient else "Unknown",
        "prescription_date": p.prescription_date.isoformat() if p.prescription_date else None,
        "diagnosis": p.diagnosis,
        "status": p.status,
        "doctor_id": p.doctor_id,
        "doctor_name": p.doctor.full_name if p.doctor else "Unknown",
        "items": [
            {
                "medication_name": i.medication_name, "dosage": i.dosage,
                "frequency": i.frequency, "duration": i.duration,
            }
            for i in p.items
        ],
    }


@router.get("/", include_in_schema=False)
@router.get("")
def list_prescriptions(
    limit: int = 200,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Prescriptions of the clinic (doctors only see their own)."""
    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    q = clinic_scoped(db.query(Prescription), Prescription, current_user)
    if current_user.role == "specialist":
        q = q.filter(Prescription.doctor_id == current_user.id)
    rows = q.order_by(Prescription.created_at.desc()).limit(min(limit, 500)).all()
    return [_rx_out(p) for p in rows]


@router.get("/{prescription_id}/pdf")
def prescription_pdf(
    prescription_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Printable prescription (clinic header, items, doctor signature line)."""
    from html import escape

    from fastapi.responses import Response
    from weasyprint import HTML

    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    p = ensure_same_clinic(
        db.query(Prescription).filter(Prescription.id == prescription_id).first(), current_user
    )
    clinic = p.clinic
    rows = "".join(
        f"<tr><td>{escape(i.medication_name)}</td><td>{escape(i.dosage)}</td>"
        f"<td>{escape(i.frequency)}</td><td>{escape(i.duration or '')}</td>"
        f"<td>{escape(i.instructions or '')}</td></tr>"
        for i in p.items
    )
    from app.services.pdfs import SHARED_CSS, clinic_header

    color = "#1e40af"
    if clinic and clinic.primary_color:
        c = clinic.primary_color
        color = c if c.startswith("#") else f"#{c}"
    html = f"""<html><head>{SHARED_CSS}</head>
    <body>
    {clinic_header(clinic, subtitle="Receta médica")}
    <div class="muted" style="margin-bottom:12px">Nº {p.id} · {p.prescription_date} · Diagnóstico: {escape(p.diagnosis or '-')}</div>
    <div class="box"><b>Paciente:</b> {escape(p.patient.full_name or '') if p.patient else ''}</div>
    <table style="margin-top:18px"><tr><th>Medicamento</th><th>Dosis</th><th>Pauta</th><th>Duración</th><th>Indicaciones</th></tr>
    {rows}</table>
    {'<p style="margin-top:12px">' + escape(p.notes or '') + '</p>' if p.notes else ''}
    <div style="margin-top:80px;border-top:1px solid {color};width:260px;padding-top:4px">
    Dr/a. {escape(p.doctor.full_name or '') if p.doctor else ''}<br/>
    <span class="muted">Nº colegiado: {escape((p.doctor.license_number or '-') if p.doctor else '-')}</span></div>
    {'<p style="color:#dc2626"><b>RECETA ANULADA</b></p>' if p.status == 'cancelled' else ''}
    <div class="footer-note">Documento generado por Telemed — {p.prescription_date}</div>
    </body></html>"""
    return Response(
        content=HTML(string=html).write_pdf(),
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=receta_{p.id}.pdf"},
    )


@router.get("/patient/{patient_id}")
def list_patient_prescriptions(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all prescriptions for a patient."""
    if not has_perm(current_user, "clinical.read"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), current_user)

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
    prescription = ensure_same_clinic(db.query(Prescription).filter(Prescription.id == prescription_id).first(), current_user)

    # Authorize
    if prescription.doctor_id != current_user.id:
        role = getattr(current_user, "role", None)
        if role not in ("owner", "medical_admin"):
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
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cancel a prescription."""
    prescription = ensure_same_clinic(db.query(Prescription).filter(Prescription.id == prescription_id).first(), current_user)

    if prescription.doctor_id != current_user.id:
        role = getattr(current_user, "role", None)
        if role not in ("owner", "medical_admin"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    prescription.status = "cancelled"
    prescription.updated_at = datetime.utcnow()
    db.commit()

    log_access(
        db, "CANCEL_PRESCRIPTION", "Prescription", prescription_id,
        user_id=current_user.id,
        patient_id=prescription.patient_id,
        details="Prescription cancelled",
        request=request
    )

    return {"id": prescription.id, "status": prescription.status}
