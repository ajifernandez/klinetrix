"""Patient-scoped Tanita measurement endpoints."""

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.permissions import ensure_same_clinic, require_perm
from app.db.session import get_db
from app.features.clinical_management.application.tanita_import import preview_tanita_csv
from app.features.clinical_management.application.consent import (
    require_active_data_processing_consent,
)
from app.features.clinical_management.application.tanita_reports import (
    render_tanita_measurement_pdf,
    render_tanita_trend_pdf,
)
from app.models.clinic import Clinic
from app.models.tanita import TanitaMeasurement
from app.models.user import Patient, User
from app.schemas.tanita import (
    TanitaImportPreview,
    TanitaImportResult,
    TanitaMeasurementCreate,
    TanitaMeasurementRead,
    TanitaMeasurementUpdate,
)
from app.services.audit import log_access


router = APIRouter()
MAX_CSV_BYTES = 5_000_000
MAX_IMPORT_ROWS = 1_000
MAX_TREND_MEASUREMENTS = 5_000


def _patient_for_current_clinic(db: Session, patient_id: int, user: User) -> Patient:
    patient = ensure_same_clinic(
        db.query(Patient).filter(Patient.id == patient_id).first(), user
    )
    if user.clinic_id is None or patient.clinic_id != user.clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return patient


def _measurements_for_patient(db: Session, patient: Patient) -> list[TanitaMeasurement]:
    return (
        db.query(TanitaMeasurement)
        .filter(
            TanitaMeasurement.clinic_id == patient.clinic_id,
            TanitaMeasurement.patient_id == patient.id,
        )
        .order_by(TanitaMeasurement.measured_at.desc(), TanitaMeasurement.id.desc())
        .all()
    )


def _existing_measurement_timestamps(db: Session, patient: Patient) -> list[dict[str, Any]]:
    rows = (
        db.query(
            TanitaMeasurement.id.label("id"),
            TanitaMeasurement.measured_at.label("measured_at"),
        )
        .filter(
            TanitaMeasurement.clinic_id == patient.clinic_id,
            TanitaMeasurement.patient_id == patient.id,
        )
        .all()
    )
    return [{"id": row.id, "measured_at": row.measured_at} for row in rows]


def _measurement_for_patient(
    db: Session, patient_id: int, measurement_id: int, user: User
) -> TanitaMeasurement:
    measurement = ensure_same_clinic(
        db.query(TanitaMeasurement)
        .filter(TanitaMeasurement.id == measurement_id)
        .first(),
        user,
    )
    if measurement.patient_id != patient_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return measurement


def _clinic_for_patient(db: Session, patient: Patient) -> Clinic:
    clinic = db.query(Clinic).filter(Clinic.id == patient.clinic_id).first()
    if clinic is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return clinic


def _parse_upload(
    file: UploadFile,
    existing_measurements: list[Any],
) -> TanitaImportPreview:
    if not file.filename or not file.filename.casefold().endswith(".csv"):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Selecciona un archivo CSV de Tanita.",
        )
    file_bytes = file.file.read(MAX_CSV_BYTES + 1)
    if len(file_bytes) > MAX_CSV_BYTES:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="El archivo CSV no puede superar 5 MB.",
        )
    try:
        preview = preview_tanita_csv(file_bytes, existing_measurements)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    if len(preview.rows) > MAX_IMPORT_ROWS:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"El archivo no puede contener más de {MAX_IMPORT_ROWS} mediciones.",
        )
    return preview


@router.get(
    "/patients/{patient_id}/tanita",
    response_model=list[TanitaMeasurementRead],
)
def list_patient_tanita_measurements(
    patient_id: int,
    request: Request,
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    measurements = _measurements_for_patient(db, patient)
    log_access(
        db,
        "VIEW_TANITA_MEASUREMENTS",
        "Patient",
        patient.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        request=request,
    )
    return measurements


@router.post(
    "/patients/{patient_id}/tanita/preview",
    response_model=TanitaImportPreview,
)
def preview_patient_tanita_csv(
    patient_id: int,
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    require_active_data_processing_consent(db, patient)
    existing_measurements = _existing_measurement_timestamps(db, patient)
    preview = _parse_upload(file, existing_measurements)
    log_access(
        db,
        "PREVIEW_TANITA_CSV",
        "Patient",
        patient.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        request=request,
    )
    return preview


@router.post(
    "/patients/{patient_id}/tanita/import",
    response_model=TanitaImportResult,
    status_code=status.HTTP_201_CREATED,
)
def import_patient_tanita_csv(
    patient_id: int,
    request: Request,
    file: UploadFile = File(...),
    allow_duplicates: bool = Query(default=False),
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    require_active_data_processing_consent(db, patient)
    db.query(Patient).filter(Patient.id == patient.id).with_for_update().one()
    preview = _parse_upload(file, _existing_measurement_timestamps(db, patient))
    if not preview.rows:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "No hay mediciones válidas para importar.",
                "preview": preview.model_dump(mode="json"),
            },
        )
    if preview.duplicate_candidates and not allow_duplicates:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail={
                "message": "Se detectaron posibles duplicados; confirma la importación explícitamente.",
                "preview": preview.model_dump(mode="json"),
            },
        )

    records = [
        TanitaMeasurement(
            clinic_id=patient.clinic_id,
            patient_id=patient.id,
            measured_at=row.measured_at,
            source="csv",
            source_row_number=row.row_number,
            metrics=row.metrics,
            segmental_metrics=row.segmental_metrics,
            created_by_id=user.id,
        )
        for row in preview.rows
    ]
    db.add_all(records)
    db.flush()
    imported_ids = [record.id for record in records]
    db.commit()
    log_access(
        db,
        "IMPORT_TANITA_CSV",
        "TanitaMeasurement",
        imported_ids[0],
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=(
            f"Importadas {len(imported_ids)} mediciones desde CSV; "
            f"candidatos duplicados aceptados: {len(preview.duplicate_candidates)}."
        ),
        request=request,
    )
    imported = (
        db.query(TanitaMeasurement)
        .filter(TanitaMeasurement.id.in_(imported_ids))
        .order_by(TanitaMeasurement.measured_at, TanitaMeasurement.id)
        .all()
    )
    return TanitaImportResult(imported=imported, issues=preview.issues)


@router.post(
    "/patients/{patient_id}/tanita",
    response_model=TanitaMeasurementRead,
    status_code=status.HTTP_201_CREATED,
)
def create_patient_tanita_measurement(
    patient_id: int,
    payload: TanitaMeasurementCreate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    require_active_data_processing_consent(db, patient)
    measurement = TanitaMeasurement(
        clinic_id=patient.clinic_id,
        patient_id=patient.id,
        measured_at=payload.measured_at,
        source="manual",
        metrics=payload.metrics,
        segmental_metrics=payload.segmental_metrics,
        created_by_id=user.id,
    )
    db.add(measurement)
    db.commit()
    db.refresh(measurement)
    log_access(
        db,
        "CREATE_TANITA_MEASUREMENT",
        "TanitaMeasurement",
        measurement.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        request=request,
    )
    return measurement


@router.patch(
    "/patients/{patient_id}/tanita/{measurement_id}",
    response_model=TanitaMeasurementRead,
)
def correct_patient_tanita_measurement(
    patient_id: int,
    measurement_id: int,
    payload: TanitaMeasurementUpdate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    measurement = _measurement_for_patient(db, patient.id, measurement_id, user)
    require_active_data_processing_consent(db, patient)
    changes = payload.model_dump(
        exclude={"correction_reason"},
        exclude_unset=True,
        exclude_none=True,
    )
    updated_metrics = changes.get("metrics", measurement.metrics)
    updated_segments = changes.get("segmental_metrics", measurement.segmental_metrics)
    if not updated_metrics and not updated_segments:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La medición debe conservar al menos una métrica estándar o segmental.",
        )
    for field, value in changes.items():
        setattr(measurement, field, value)
    measurement.corrected_by_id = user.id
    measurement.corrected_at = datetime.now(timezone.utc)
    measurement.correction_reason = payload.correction_reason
    db.commit()
    db.refresh(measurement)
    log_access(
        db,
        "CORRECT_TANITA_MEASUREMENT",
        "TanitaMeasurement",
        measurement.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Campos corregidos: {', '.join(sorted(changes))}.",
        request=request,
    )
    return measurement


@router.get("/patients/{patient_id}/tanita/{measurement_id}/pdf")
def download_tanita_measurement_pdf(
    patient_id: int,
    measurement_id: int,
    request: Request,
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    measurement = _measurement_for_patient(db, patient.id, measurement_id, user)
    clinic = _clinic_for_patient(db, patient)
    pdf_bytes = render_tanita_measurement_pdf(measurement, patient, clinic)
    filename = f"tanita_ficha_{patient.id}_{measurement.measured_at:%Y%m%d}.pdf"
    log_access(
        db,
        "DOWNLOAD_TANITA_MEASUREMENT_PDF",
        "TanitaMeasurement",
        measurement.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        request=request,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/patients/{patient_id}/tanita/reports/trend.pdf")
def download_tanita_trend_pdf(
    patient_id: int,
    request: Request,
    metrics: list[str] | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    if start_date and end_date and end_date < start_date:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La fecha final no puede preceder a la inicial.",
        )
    query = db.query(TanitaMeasurement).filter(
        TanitaMeasurement.clinic_id == patient.clinic_id,
        TanitaMeasurement.patient_id == patient.id,
    )
    if start_date:
        query = query.filter(
            TanitaMeasurement.measured_at >= datetime.combine(
                start_date, time.min, tzinfo=timezone.utc
            )
        )
    if end_date:
        query = query.filter(
            TanitaMeasurement.measured_at < datetime.combine(
                end_date + timedelta(days=1), time.min, tzinfo=timezone.utc
            )
        )
    measurements = (
        query.order_by(TanitaMeasurement.measured_at.asc(), TanitaMeasurement.id.asc())
        .limit(MAX_TREND_MEASUREMENTS + 1)
        .all()
    )
    if len(measurements) > MAX_TREND_MEASUREMENTS:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                "El intervalo supera las 5.000 mediciones; especifica un rango de fechas "
                "más acotado."
            ),
        )
    if not measurements:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            detail="No hay mediciones Tanita en el intervalo solicitado.",
        )
    try:
        pdf_bytes = render_tanita_trend_pdf(measurements, patient, _clinic_for_patient(db, patient), metrics or [])
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    filename = f"tanita_evolucion_{patient.id}_{datetime.now():%Y%m%d_%H%M%S}.pdf"
    log_access(
        db,
        "DOWNLOAD_TANITA_TREND_PDF",
        "Patient",
        patient.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        request=request,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )