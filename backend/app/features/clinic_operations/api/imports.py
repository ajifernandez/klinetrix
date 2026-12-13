"""Clinic CSV import endpoints for migrating existing data."""

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.permissions import require_perm
from app.db.session import get_db
from app.features.clinic_operations.application.clinics import (
    ClinicNotAssignedError,
    get_clinic,
)
from app.models.clinic import Clinic
from app.models.user import User

router = APIRouter()


def _clinic_for_user(db: Session, user: User) -> Clinic:
    try:
        return get_clinic(db, user.clinic_id)
    except ClinicNotAssignedError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/import/patients")
async def import_patients_csv(
    file: UploadFile = File(...),
    user: User = Depends(require_perm("settings.manage")),
    db: Session = Depends(get_db),
):
    """Import patients from a CSV file.

    Expected columns: nombre, email, telefono, dni, direccion
    """
    from app.services.import_csv import import_patients as do_import

    if not file.filename.endswith(".csv"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Solo se aceptan archivos CSV")
    content = await file.read()
    if len(content) > 5_000_000:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El archivo no puede superar 5 MB")
    clinic = _clinic_for_user(db, user)
    return do_import(db, clinic, content)


@router.post("/import/consultations")
async def import_consultations_csv(
    file: UploadFile = File(...),
    user: User = Depends(require_perm("settings.manage")),
    db: Session = Depends(get_db),
):
    """Import consultations from a CSV file.

    Expected columns: email_paciente, doctor, fecha, tipo, motivo, observaciones
    """
    from app.services.import_csv import import_consultations as do_import

    if not file.filename.endswith(".csv"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Solo se aceptan archivos CSV")
    content = await file.read()
    if len(content) > 5_000_000:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="El archivo no puede superar 5 MB")
    clinic = _clinic_for_user(db, user)
    return do_import(db, clinic, content)


@router.get("/import/template/patients")
def download_patient_template(user: User = Depends(require_perm("settings.manage"))):
    """Download a CSV template for patient import."""
    from app.services.import_csv import get_patient_csv_template

    return Response(content=get_patient_csv_template(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=plantilla_pacientes.csv"})


@router.get("/import/template/consultations")
def download_consultation_template(user: User = Depends(require_perm("settings.manage"))):
    """Download a CSV template for consultation import."""
    from app.services.import_csv import get_consultation_csv_template

    return Response(content=get_consultation_csv_template(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=plantilla_consultas.csv"})


__all__ = [
    "download_consultation_template",
    "download_patient_template",
    "import_consultations_csv",
    "import_patients_csv",
    "router",
]