"""Tenant-scoped diagnostic request, result and report-linking workflow."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import ensure_same_clinic, require_perm
from app.db.session import get_db
from app.features.clinical_management.application.consent import (
    require_active_data_processing_consent,
)
from app.core.clinic_config import ClinicType
from app.models.diagnostics import DiagnosticOrder, DiagnosticResult
from app.models.documents import ClinicalDocument
from app.models.user import Patient, User
from app.schemas.diagnostics import (
    DiagnosticOrderCreate,
    DiagnosticOrderRead,
    DiagnosticOrderUpdate,
    DiagnosticResultCreate,
)
from app.services.audit import log_access


router = APIRouter()


def _patient_for_current_clinic(db: Session, patient_id: int, user: User) -> Patient:
    patient = ensure_same_clinic(
        db.query(Patient).filter(Patient.id == patient_id).first(), user
    )
    if user.clinic_id is None or patient.clinic_id != user.clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return patient


def _require_diagnostics_profile(user: User) -> None:
    clinic = user.clinic
    specialties = list(getattr(clinic, "clinic_specialties", None) or [])
    if not specialties:
        specialties = [getattr(clinic, "clinic_type", None) or ClinicType.GENERAL_MEDICINE.value]
    if ClinicType.AMBULATORY_DIAGNOSTICS.value not in specialties:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")


def _order_for_patient(db: Session, patient: Patient, order_id: int) -> DiagnosticOrder:
    order = (
        db.query(DiagnosticOrder)
        .filter(
            DiagnosticOrder.id == order_id,
            DiagnosticOrder.clinic_id == patient.clinic_id,
            DiagnosticOrder.patient_id == patient.id,
        )
        .first()
    )
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return order


def _order_response(db: Session, order: DiagnosticOrder) -> dict:
    result = (
        db.query(DiagnosticResult)
        .filter(
            DiagnosticResult.clinic_id == order.clinic_id,
            DiagnosticResult.patient_id == order.patient_id,
            DiagnosticResult.order_id == order.id,
        )
        .first()
    )
    return {
        "id": order.id,
        "clinic_id": order.clinic_id,
        "patient_id": order.patient_id,
        "test_code": order.test_code,
        "test_name": order.test_name,
        "indication": order.indication,
        "status": order.status,
        "requested_at": order.requested_at,
        "scheduled_at": order.scheduled_at,
        "created_by_id": order.created_by_id,
        "created_at": order.created_at,
        "result": result,
    }


@router.get(
    "/patients/{patient_id}/diagnostics/orders",
    response_model=list[DiagnosticOrderRead],
)
def list_diagnostic_orders(
    patient_id: int,
    request: Request,
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    _require_diagnostics_profile(user)
    orders = (
        db.query(DiagnosticOrder)
        .filter(
            DiagnosticOrder.clinic_id == patient.clinic_id,
            DiagnosticOrder.patient_id == patient.id,
        )
        .order_by(DiagnosticOrder.requested_at.desc(), DiagnosticOrder.id.desc())
        .all()
    )
    log_access(
        db,
        "VIEW_DIAGNOSTIC_ORDERS",
        "Patient",
        patient.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Solicitudes devueltas={len(orders)}",
        request=request,
    )
    return [_order_response(db, order) for order in orders]


@router.post(
    "/patients/{patient_id}/diagnostics/orders",
    response_model=DiagnosticOrderRead,
    status_code=status.HTTP_201_CREATED,
)
def create_diagnostic_order(
    patient_id: int,
    payload: DiagnosticOrderCreate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    _require_diagnostics_profile(user)
    require_active_data_processing_consent(db, patient)
    order = DiagnosticOrder(
        clinic_id=patient.clinic_id,
        patient_id=patient.id,
        test_code=payload.test_code,
        test_name=payload.test_name,
        indication=payload.indication,
        status="requested",
        created_by_id=user.id,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    log_access(
        db,
        "CREATE_DIAGNOSTIC_ORDER",
        "DiagnosticOrder",
        order.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Prueba={order.test_code or 'sin código'}; estado={order.status}",
        request=request,
    )
    return _order_response(db, order)


@router.patch(
    "/patients/{patient_id}/diagnostics/orders/{order_id}",
    response_model=DiagnosticOrderRead,
)
def update_diagnostic_order(
    patient_id: int,
    order_id: int,
    payload: DiagnosticOrderUpdate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    _require_diagnostics_profile(user)
    require_active_data_processing_consent(db, patient)
    order = _order_for_patient(db, patient, order_id)
    if order.status not in {"requested", "scheduled"}:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="La solicitud ya no se puede programar o cancelar.")
    previous_status = order.status
    order.status = payload.status
    order.scheduled_at = payload.scheduled_at if payload.status == "scheduled" else None
    db.commit()
    db.refresh(order)
    log_access(
        db,
        "UPDATE_DIAGNOSTIC_ORDER",
        "DiagnosticOrder",
        order.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Estado={previous_status}->{order.status}",
        request=request,
    )
    return _order_response(db, order)


@router.post(
    "/patients/{patient_id}/diagnostics/orders/{order_id}/results",
    response_model=DiagnosticOrderRead,
    status_code=status.HTTP_201_CREATED,
)
def create_diagnostic_result(
    patient_id: int,
    order_id: int,
    payload: DiagnosticResultCreate,
    request: Request,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    patient = _patient_for_current_clinic(db, patient_id, user)
    _require_diagnostics_profile(user)
    require_active_data_processing_consent(db, patient)
    order = _order_for_patient(db, patient, order_id)
    if order.status not in {"requested", "scheduled"}:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="La solicitud ya tiene un resultado o fue cancelada.")

    document = None
    if payload.clinical_document_id is not None:
        document = (
            db.query(ClinicalDocument)
            .filter(
                ClinicalDocument.id == payload.clinical_document_id,
                ClinicalDocument.clinic_id == patient.clinic_id,
                ClinicalDocument.patient_id == patient.id,
                ClinicalDocument.status == "issued",
            )
            .first()
        )
        if document is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")

    result = DiagnosticResult(
        clinic_id=patient.clinic_id,
        patient_id=patient.id,
        order_id=order.id,
        clinical_document_id=document.id if document else None,
        performed_at=payload.performed_at,
        result_summary=payload.result_summary,
        structured_values=[value.model_dump() for value in payload.structured_values],
        source=payload.source,
        provenance=payload.provenance,
        created_by_id=user.id,
    )
    order.status = "completed"
    try:
        db.add(result)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="La solicitud ya tiene un resultado registrado.",
        ) from exc
    db.refresh(order)
    log_access(
        db,
        "CREATE_DIAGNOSTIC_RESULT",
        "DiagnosticOrder",
        order.id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient.id,
        clinic_id=patient.clinic_id,
        details=f"Resultado registrado; documento={result.clinical_document_id or 'ninguno'}",
        request=request,
    )
    return _order_response(db, order)