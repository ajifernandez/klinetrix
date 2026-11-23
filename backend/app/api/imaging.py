"""Medical images (add-on medical_imaging): upload, list, view."""
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.permissions import ensure_same_clinic, require_addon, require_perm
from app.db.session import get_db
from app.models.extras import ImagingStudy
from app.models.user import Patient, User
from app.services.audit import log_access

router = APIRouter()
_addon = Depends(require_addon("medical_imaging"))
MAX_BYTES = 4_000_000
TYPES = {"image/png", "image/jpeg", "image/webp"}


def _out(s: ImagingStudy) -> dict:
    return {"id": s.id, "title": s.title, "modality": s.modality, "notes": s.notes, "mime": s.mime,
            "taken_at": s.taken_at.isoformat(), "size": len(s.data)}


@router.get("/patient/{patient_id}")
def list_images(patient_id: int, user: User = Depends(require_perm("clinical.read")), _=_addon, db: Session = Depends(get_db)):
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    rows = db.query(ImagingStudy).filter(ImagingStudy.patient_id == patient_id).order_by(ImagingStudy.taken_at.desc()).all()
    return [_out(r) for r in rows]


@router.post("/patient/{patient_id}", status_code=201)
async def upload_image(
    patient_id: int, file: UploadFile = File(...), title: str = Form(...), modality: str | None = Form(None),
    notes: str | None = Form(None),
    user: User = Depends(require_perm("clinical.write")), _=_addon, db: Session = Depends(get_db),
    request: Request = None,
):
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    data = await file.read()
    if file.content_type not in TYPES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Formato no válido: PNG, JPG o WebP")
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="La imagen no puede superar 4 MB")
    s = ImagingStudy(clinic_id=patient.clinic_id, patient_id=patient_id, title=title[:150], modality=modality, notes=notes,
                     mime=file.content_type, data=data, uploaded_by_id=user.id)
    db.add(s)
    db.commit()
    if request:
        log_access(db, "UPLOAD_IMAGE", "ImagingStudy", s.id, user_id=user.id, patient_id=patient_id, clinic_id=patient.clinic_id, request=request)
    return _out(s)


@router.get("/{image_id}/file")
def image_file(image_id: int, request: Request, user: User = Depends(require_perm("clinical.read")), _=_addon, db: Session = Depends(get_db)):
    s = ensure_same_clinic(db.query(ImagingStudy).filter(ImagingStudy.id == image_id).first(), user)
    log_access(db, "VIEW_IMAGE", "ImagingStudy", s.id, user_id=user.id, patient_id=s.patient_id, clinic_id=s.clinic_id, request=request)
    return Response(s.data, media_type=s.mime, headers={"Cache-Control": "private, max-age=300"})


@router.delete("/{image_id}")
def delete_image(image_id: int, user: User = Depends(require_perm("clinical.write")), _=_addon, db: Session = Depends(get_db)):
    s = ensure_same_clinic(db.query(ImagingStudy).filter(ImagingStudy.id == image_id).first(), user)
    db.delete(s)
    db.commit()
    return {"detail": "deleted"}
