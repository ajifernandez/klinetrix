"""Dental clinical records, chair resources and treatment-plan workflow."""

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.clinic import _build_invoice
from app.core.permissions import require_clinic_module, require_perm
from app.core.clinic_config import clinic_has_module
from app.db.session import get_db
from app.models.clinic import Clinic
from app.models.dental import (
    ClinicLocation,
    DentalChair,
    DentalChartRevision,
    DentalInstallment,
    DentalTreatmentCatalog,
    DentalTreatmentItem,
    DentalTreatmentPhase,
    DentalTreatmentPlan,
)
from app.models.user import Patient, User
from app.schemas.dental import (
    ChairCreate,
    DentalChartUpdate,
    InstallmentCreate,
    InstallmentPayment,
    LocationCreate,
    TreatmentCatalogCreate,
    TreatmentPlanAccept,
    TreatmentPlanCreate,
    TreatmentPlanItemCreate,
    TreatmentPlanStatusUpdate,
    TreatmentPlanUpdate,
)
from app.services.audit import log_access


router = APIRouter()


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")


def _patient(db: Session, user: User, patient_id: int) -> Patient:
    patient = db.query(Patient).filter(
        Patient.id == patient_id,
        Patient.clinic_id == user.clinic_id,
    ).first()
    if not patient:
        raise _not_found()
    return patient


def _audit(db: Session, user: User, action: str, resource_type: str, resource_id: int, patient_id: int | None = None) -> None:
    log_access(
        db,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user.id,
        user_email=user.email,
        patient_id=patient_id,
        clinic_id=user.clinic_id,
        details=f"patient_id={patient_id}" if patient_id is not None else None,
    )


def _latest_chart(db: Session, user: User, patient_id: int) -> DentalChartRevision | None:
    return (
        db.query(DentalChartRevision)
        .filter(
            DentalChartRevision.clinic_id == user.clinic_id,
            DentalChartRevision.patient_id == patient_id,
        )
        .order_by(DentalChartRevision.id.desc())
        .first()
    )


def _chart_out(revision: DentalChartRevision | None, user: User) -> dict:
    return {
        "id": revision.id if revision else None,
        "odontogram": (
            revision.odontogram or {}
            if revision and clinic_has_module(user.clinic, "odontogram")
            else {}
        ),
        "periodontogram": (
            revision.periodontogram or {}
            if revision and clinic_has_module(user.clinic, "periodontogram")
            else {}
        ),
        "note": revision.note if revision else None,
        "recorded_by": revision.recorded_by.full_name if revision and revision.recorded_by else None,
        "created_at": revision.created_at.isoformat() if revision else None,
    }


def _catalog_out(item: DentalTreatmentCatalog) -> dict:
    return {
        "id": item.id,
        "code": item.code,
        "name": item.name,
        "specialty": item.specialty,
        "price": float(item.price),
        "tax_pct": float(item.tax_pct),
        "duration_minutes": item.duration_minutes,
        "is_active": item.is_active,
    }


def _plan_out(plan: DentalTreatmentPlan) -> dict:
    subtotal = Decimal("0.00")
    tax_total = Decimal("0.00")
    phases = []
    for phase in plan.phases:
        items = []
        for item in phase.items:
            line_subtotal = (Decimal(item.quantity) * Decimal(item.unit_price)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            line_tax = (line_subtotal * Decimal(item.tax_pct) / Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            subtotal += line_subtotal
            tax_total += line_tax
            items.append({
                "id": item.id,
                "catalog_item_id": item.catalog_item_id,
                "tooth_number": int(item.tooth_number) if item.tooth_number else None,
                "surface": item.surface,
                "name": item.name,
                "notes": item.notes,
                "quantity": float(item.quantity),
                "unit_price": float(item.unit_price),
                "tax_pct": float(item.tax_pct),
                "total": float(line_subtotal + line_tax),
            })
        phases.append({"id": phase.id, "name": phase.name, "position": phase.position, "items": items})
    installments = [
        {
            "id": installment.id,
            "amount": float(installment.amount),
            "due_date": installment.due_date.isoformat(),
            "paid_at": installment.paid_at.isoformat() if installment.paid_at else None,
            "status": installment.status,
            "payment_method": installment.payment_method,
            "invoice_id": installment.invoice_id,
        }
        for installment in plan.installments
    ]
    return {
        "id": plan.id,
        "patient_id": plan.patient_id,
        "title": plan.title,
        "status": plan.status,
        "notes": plan.notes,
        "accepted_at": plan.accepted_at.isoformat() if plan.accepted_at else None,
        "created_at": plan.created_at.isoformat(),
        "phases": phases,
        "installments": installments,
        "subtotal": float(subtotal),
        "tax_total": float(tax_total),
        "total": float(subtotal + tax_total),
    }


def _plan(db: Session, user: User, plan_id: int) -> DentalTreatmentPlan:
    plan = (
        db.query(DentalTreatmentPlan)
        .options(
            joinedload(DentalTreatmentPlan.phases).joinedload(DentalTreatmentPhase.items),
            joinedload(DentalTreatmentPlan.installments),
        )
        .filter(
            DentalTreatmentPlan.id == plan_id,
            DentalTreatmentPlan.clinic_id == user.clinic_id,
        )
        .first()
    )
    if not plan:
        raise _not_found()
    return plan


@router.get(
    "/dental/resources",
    dependencies=[Depends(require_clinic_module("multi_site", "agenda_by_chair"))],
)
def list_dental_resources(
    user: User = Depends(require_perm("consultations.manage", "consultations.own")),
    db: Session = Depends(get_db),
):
    locations = db.query(ClinicLocation).filter(
        ClinicLocation.clinic_id == user.clinic_id,
        ClinicLocation.is_active.is_(True),
    ).order_by(ClinicLocation.name).all()
    chairs = []
    if clinic_has_module(user.clinic, "agenda_by_chair"):
        chairs = db.query(DentalChair).options(joinedload(DentalChair.location)).filter(
            DentalChair.clinic_id == user.clinic_id,
            DentalChair.is_active.is_(True),
        ).order_by(DentalChair.name).all()
    result = {
        "locations": [{"id": row.id, "name": row.name, "address": row.address} for row in locations],
        "chairs": [
            {"id": row.id, "name": row.name, "location_id": row.location_id,
             "location_name": row.location.name if row.location else None}
            for row in chairs
        ],
    }
    _audit(db, user, "dental_resources_read", "dental_resources", user.clinic_id)
    return result


@router.post(
    "/dental/locations",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_clinic_module("multi_site", "agenda_by_chair"))],
)
def create_dental_location(
    payload: LocationCreate,
    user: User = Depends(require_perm("settings.manage")),
    db: Session = Depends(get_db),
):
    name = payload.name.strip()
    if db.query(ClinicLocation).filter(
        ClinicLocation.clinic_id == user.clinic_id,
        ClinicLocation.name == name,
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe una sede con ese nombre.")
    location = ClinicLocation(clinic_id=user.clinic_id, name=name, address=payload.address)
    db.add(location)
    db.commit()
    db.refresh(location)
    _audit(db, user, "dental_location_created", "clinic_location", location.id)
    return {"id": location.id, "name": location.name, "address": location.address}


@router.post(
    "/dental/chairs",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_clinic_module("agenda_by_chair"))],
)
def create_dental_chair(
    payload: ChairCreate,
    user: User = Depends(require_perm("settings.manage")),
    db: Session = Depends(get_db),
):
    location = db.query(ClinicLocation).filter(
        ClinicLocation.id == payload.location_id,
        ClinicLocation.clinic_id == user.clinic_id,
        ClinicLocation.is_active.is_(True),
    ).first()
    if not location:
        raise _not_found()
    name = payload.name.strip()
    if db.query(DentalChair).filter(
        DentalChair.clinic_id == user.clinic_id,
        DentalChair.location_id == location.id,
        DentalChair.name == name,
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe un sillón con ese nombre en la sede.")
    chair = DentalChair(clinic_id=user.clinic_id, location_id=location.id, name=name)
    db.add(chair)
    db.commit()
    db.refresh(chair)
    _audit(db, user, "dental_chair_created", "dental_chair", chair.id)
    return {"id": chair.id, "name": chair.name, "location_id": chair.location_id}


@router.get(
    "/dental/patients/{patient_id}/chart",
    dependencies=[Depends(require_clinic_module("odontogram", "periodontogram"))],
)
def get_dental_chart(
    patient_id: int,
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    _patient(db, user, patient_id)
    rows = db.query(DentalChartRevision).options(
        joinedload(DentalChartRevision.recorded_by),
    ).filter(
        DentalChartRevision.clinic_id == user.clinic_id,
        DentalChartRevision.patient_id == patient_id,
    ).order_by(DentalChartRevision.id.desc()).limit(20).all()
    current = rows[0] if rows else None
    result = {
        "current": _chart_out(current, user),
        "history": [_chart_out(row, user) for row in rows],
    }
    _audit(db, user, "dental_chart_read", "dental_chart", patient_id, patient_id)
    return result


@router.put(
    "/dental/patients/{patient_id}/chart",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_clinic_module("odontogram", "periodontogram"))],
)
def save_dental_chart(
    patient_id: int,
    payload: DentalChartUpdate,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    _patient(db, user, patient_id)
    chart_data = payload.model_dump(mode="json")
    if chart_data["odontogram"] and not clinic_has_module(user.clinic, "odontogram"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if chart_data["periodontogram"] and not clinic_has_module(user.clinic, "periodontogram"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    revision = DentalChartRevision(
        clinic_id=user.clinic_id,
        patient_id=patient_id,
        odontogram=chart_data["odontogram"],
        periodontogram=chart_data["periodontogram"],
        note=payload.note,
        recorded_by_id=user.id,
    )
    db.add(revision)
    db.commit()
    db.refresh(revision)
    _audit(db, user, "dental_chart_updated", "dental_chart_revision", revision.id, patient_id)
    return _chart_out(revision, user)


@router.get(
    "/dental/catalog",
    dependencies=[Depends(require_clinic_module("dental_treatment_plans"))],
)
def list_dental_catalog(
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    rows = db.query(DentalTreatmentCatalog).filter(
        DentalTreatmentCatalog.clinic_id == user.clinic_id,
        DentalTreatmentCatalog.is_active.is_(True),
    ).order_by(DentalTreatmentCatalog.name).all()
    result = [_catalog_out(row) for row in rows]
    _audit(db, user, "dental_catalog_read", "dental_treatment_catalog", user.clinic_id)
    return result


@router.post(
    "/dental/catalog",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_clinic_module("dental_treatment_plans"))],
)
def create_dental_catalog_item(
    payload: TreatmentCatalogCreate,
    user: User = Depends(require_perm("services.manage")),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(DentalTreatmentCatalog).filter(
        DentalTreatmentCatalog.clinic_id == user.clinic_id,
        DentalTreatmentCatalog.code == code,
    ).first():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe una prestación con ese código.")
    item = DentalTreatmentCatalog(
        clinic_id=user.clinic_id,
        code=code,
        name=payload.name.strip(),
        specialty=payload.specialty.strip(),
        price=payload.price,
        tax_pct=payload.tax_pct,
        duration_minutes=payload.duration_minutes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    result = _catalog_out(item)
    _audit(db, user, "dental_catalog_item_created", "dental_treatment_catalog", item.id)
    return result


@router.get(
    "/dental/patients/{patient_id}/plans",
    dependencies=[Depends(require_clinic_module("dental_treatment_plans"))],
)
def list_patient_treatment_plans(
    patient_id: int,
    user: User = Depends(require_perm("clinical.read")),
    db: Session = Depends(get_db),
):
    _patient(db, user, patient_id)
    rows = db.query(DentalTreatmentPlan).options(
        joinedload(DentalTreatmentPlan.phases).joinedload(DentalTreatmentPhase.items),
        joinedload(DentalTreatmentPlan.installments),
    ).filter(
        DentalTreatmentPlan.clinic_id == user.clinic_id,
        DentalTreatmentPlan.patient_id == patient_id,
    ).order_by(DentalTreatmentPlan.created_at.desc()).all()
    result = [_plan_out(row) for row in rows]
    _audit(db, user, "dental_treatment_plans_read", "dental_treatment_plan", patient_id, patient_id)
    return result


@router.post(
    "/dental/patients/{patient_id}/plans",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_clinic_module("dental_treatment_plans"))],
)
def create_treatment_plan(
    patient_id: int,
    payload: TreatmentPlanCreate,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    _patient(db, user, patient_id)
    plan = DentalTreatmentPlan(
        clinic_id=user.clinic_id,
        patient_id=patient_id,
        title=payload.title.strip(),
        notes=payload.notes,
        created_by_id=user.id,
    )
    plan.phases.append(DentalTreatmentPhase(
        clinic_id=user.clinic_id,
        name="Fase 1 · Planificación",
        position=1,
    ))
    db.add(plan)
    db.commit()
    result = _plan_out(_plan(db, user, plan.id))
    _audit(db, user, "dental_treatment_plan_created", "dental_treatment_plan", plan.id, patient_id)
    return result


@router.post(
    "/dental/plans/{plan_id}/items",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_clinic_module("dental_treatment_plans"))],
)
def add_treatment_plan_item(
    plan_id: int,
    payload: TreatmentPlanItemCreate,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    plan = _plan(db, user, plan_id)
    if plan.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Solo se pueden añadir prestaciones a un presupuesto en borrador.")
    phase = db.query(DentalTreatmentPhase).filter(
        DentalTreatmentPhase.id == payload.phase_id,
        DentalTreatmentPhase.plan_id == plan.id,
        DentalTreatmentPhase.clinic_id == user.clinic_id,
    ).first()
    catalog = db.query(DentalTreatmentCatalog).filter(
        DentalTreatmentCatalog.id == payload.catalog_item_id,
        DentalTreatmentCatalog.clinic_id == user.clinic_id,
        DentalTreatmentCatalog.is_active.is_(True),
    ).first()
    if not phase or not catalog:
        raise _not_found()
    item = DentalTreatmentItem(
        clinic_id=user.clinic_id,
        phase_id=phase.id,
        catalog_item_id=catalog.id,
        tooth_number=str(payload.tooth_number) if payload.tooth_number is not None else None,
        surface=payload.surface,
        name=catalog.name,
        notes=payload.notes,
        quantity=payload.quantity,
        unit_price=catalog.price,
        tax_pct=catalog.tax_pct,
    )
    db.add(item)
    db.commit()
    result = _plan_out(_plan(db, user, plan_id))
    _audit(db, user, "dental_treatment_plan_item_added", "dental_treatment_plan", plan.id, plan.patient_id)
    return result


@router.post(
    "/dental/patients/{patient_id}/plans/from-chart",
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_clinic_module("dental_treatment_plans")),
        Depends(require_clinic_module("odontogram")),
    ],
)
def create_plan_from_chart(
    patient_id: int,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    _patient(db, user, patient_id)
    revision = _latest_chart(db, user, patient_id)
    if not revision:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El paciente todavía no tiene un odontograma.")

    planned = []
    for tooth, surfaces in (revision.odontogram or {}).items():
        for surface, state_data in surfaces.items():
            if state_data.get("planned"):
                planned.append((int(tooth), surface, state_data.get("finding"), state_data.get("note")))
    categories = {
        "saneamiento": {"caries", "obturacion", "endodoncia"},
        "cirugia": {"extraccion_indicada", "implante"},
        "rehabilitacion": {"corona", "puente"},
    }
    phase_names = {
        "saneamiento": "Fase 1 · Saneamiento",
        "cirugia": "Fase 2 · Cirugía",
        "rehabilitacion": "Fase 3 · Rehabilitación",
    }
    planned = [
        row for row in planned
        if any(row[2] in findings for findings in categories.values())
    ]
    if not planned:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Marca un tratamiento dental reconocido en el odontograma antes de generar el presupuesto.")
    catalog_codes = {
        "caries": "od-004",
        "obturacion": "od-004",
        "endodoncia": "od-005",
        "extraccion_indicada": "od-006",
        "implante": "od-007",
        "corona": "od-008",
        "puente": "od-009",
    }
    catalog_items = db.query(DentalTreatmentCatalog).filter(
        DentalTreatmentCatalog.clinic_id == user.clinic_id,
        DentalTreatmentCatalog.is_active.is_(True),
    ).all()
    plan = DentalTreatmentPlan(
        clinic_id=user.clinic_id,
        patient_id=patient_id,
        title="Plan dental generado desde el odontograma",
        created_by_id=user.id,
    )
    for position, (category, findings) in enumerate(categories.items(), start=1):
        matching = [row for row in planned if row[2] in findings]
        if not matching:
            continue
        phase = DentalTreatmentPhase(
            clinic_id=user.clinic_id,
            name=phase_names[category],
            position=position,
        )
        for tooth, surface, finding, note in matching:
            treatment_name = {
                "caries": "Tratamiento de caries",
                "obturacion": "Obturación",
                "endodoncia": "Endodoncia",
                "extraccion_indicada": "Extracción indicada",
                "implante": "Implante",
                "corona": "Corona",
                "puente": "Puente",
            }.get(finding, "Tratamiento dental")
            catalog = next(
                (
                    entry for entry in catalog_items
                    if entry.code.lower() == finding
                    or entry.code.lower() == catalog_codes.get(finding)
                    or entry.name.casefold() == treatment_name.casefold()
                ),
                None,
            )
            phase.items.append(DentalTreatmentItem(
                clinic_id=user.clinic_id,
                catalog_item_id=catalog.id if catalog else None,
                tooth_number=str(tooth),
                surface=surface,
                name=f"{treatment_name} · pieza {tooth} ({surface})",
                notes=note,
                quantity=1,
                unit_price=catalog.price if catalog else Decimal("0"),
                tax_pct=catalog.tax_pct if catalog else Decimal("0"),
            ))
        plan.phases.append(phase)
    db.add(plan)
    db.commit()
    result = _plan_out(_plan(db, user, plan.id))
    _audit(db, user, "dental_plan_generated_from_chart", "dental_treatment_plan", plan.id, patient_id)
    return result


@router.patch(
    "/dental/plans/{plan_id}",
    dependencies=[Depends(require_clinic_module("dental_treatment_plans"))],
)
def update_treatment_plan(
    plan_id: int,
    payload: TreatmentPlanUpdate,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    plan = _plan(db, user, plan_id)
    if plan.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Solo se pueden editar presupuestos en borrador.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(plan, key, value.strip() if key == "title" and value else value)
    db.commit()
    result = _plan_out(_plan(db, user, plan_id))
    _audit(db, user, "dental_treatment_plan_updated", "dental_treatment_plan", plan_id, plan.patient_id)
    return result


@router.patch(
    "/dental/plans/{plan_id}/status",
    dependencies=[Depends(require_clinic_module("dental_treatment_plans"))],
)
def set_treatment_plan_status(
    plan_id: int,
    payload: TreatmentPlanStatusUpdate,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    plan = _plan(db, user, plan_id)
    allowed = (plan.status == "draft" and payload.status == "delivered") or (
        plan.status == "delivered" and payload.status == "rejected"
    )
    if not allowed:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Transición de estado no permitida.")
    if payload.status == "delivered" and not any(phase.items for phase in plan.phases):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Añade al menos una prestación antes de entregar el presupuesto.")
    plan.status = payload.status
    db.commit()
    result = _plan_out(_plan(db, user, plan_id))
    _audit(db, user, "dental_treatment_plan_status_changed", "dental_treatment_plan", plan_id, plan.patient_id)
    return result


@router.post(
    "/dental/plans/{plan_id}/accept",
    dependencies=[Depends(require_clinic_module("dental_treatment_plans"))],
)
def accept_treatment_plan(
    plan_id: int,
    payload: TreatmentPlanAccept,
    user: User = Depends(require_perm("clinical.write")),
    db: Session = Depends(get_db),
):
    plan = _plan(db, user, plan_id)
    if plan.status != "delivered":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El presupuesto debe entregarse antes de ser aceptado.")
    plan.status = "accepted"
    plan.acceptance_signature = payload.signature
    plan.accepted_at = datetime.utcnow()
    db.commit()
    result = _plan_out(_plan(db, user, plan_id))
    _audit(db, user, "dental_treatment_plan_accepted", "dental_treatment_plan", plan_id, plan.patient_id)
    return result


@router.post(
    "/dental/plans/{plan_id}/installments",
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_clinic_module("dental_treatment_plans")),
        Depends(require_clinic_module("installment_billing")),
    ],
)
def create_installment(
    plan_id: int,
    payload: InstallmentCreate,
    user: User = Depends(require_perm("billing.manage")),
    db: Session = Depends(get_db),
):
    plan = _plan(db, user, plan_id)
    if plan.status != "accepted":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Solo se pueden fraccionar presupuestos aceptados.")
    totals = _plan_out(plan)
    reserved = sum(
        (Decimal(row.amount) for row in plan.installments if row.status != "cancelled"),
        Decimal("0.00"),
    )
    if reserved + payload.amount > Decimal(str(totals["total"])):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="El importe acumulado supera el presupuesto aceptado.")
    installment = DentalInstallment(
        clinic_id=user.clinic_id,
        plan_id=plan.id,
        patient_id=plan.patient_id,
        amount=payload.amount,
        due_date=payload.due_date,
        created_by_id=user.id,
    )
    db.add(installment)
    db.commit()
    db.refresh(installment)
    result = {
        "id": installment.id,
        "amount": float(installment.amount),
        "due_date": installment.due_date.isoformat(),
        "status": installment.status,
        "invoice_id": None,
    }
    _audit(db, user, "dental_installment_scheduled", "dental_installment", installment.id, plan.patient_id)
    return result


@router.post(
    "/dental/installments/{installment_id}/pay",
    dependencies=[
        Depends(require_clinic_module("dental_treatment_plans")),
        Depends(require_clinic_module("installment_billing")),
    ],
)
def pay_installment(
    installment_id: int,
    payload: InstallmentPayment,
    user: User = Depends(require_perm("billing.manage")),
    db: Session = Depends(get_db),
):
    installment = db.query(DentalInstallment).filter(
        DentalInstallment.id == installment_id,
        DentalInstallment.clinic_id == user.clinic_id,
    ).first()
    if not installment:
        raise _not_found()
    if installment.status != "scheduled" or installment.invoice_id:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Esta cuota ya fue abonada o no está disponible.")
    patient = _patient(db, user, installment.patient_id)
    _plan(db, user, installment.plan_id)
    clinic = db.query(Clinic).filter(Clinic.id == user.clinic_id).first()
    if not clinic:
        raise _not_found()

    amount = Decimal(installment.amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tax_pct = Decimal(clinic.default_tax_pct or 0)
    divisor = Decimal("1") + tax_pct / Decimal("100")
    base_amount = (amount / divisor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    invoice = _build_invoice(
        db,
        clinic,
        user,
        patient_id=patient.id,
        payer_type="patient",
        insurer_id=None,
        consultation_id=None,
        lines=[{
            "description": f"Pago a cuenta del plan dental #{installment.plan_id}",
            "quantity": Decimal("1"),
            "unit_price": base_amount,
            "tax_pct": tax_pct,
        }],
        due_date=date.today(),
        notes=f"Pago fraccionado de plan dental #{installment.plan_id}",
    )
    invoice.status = "paid"
    invoice.paid_at = datetime.utcnow()
    invoice.payment_method = payload.method
    invoice.payment_reference = payload.reference
    installment.invoice_id = invoice.id
    installment.amount = invoice.total
    installment.status = "paid"
    installment.paid_at = datetime.utcnow()
    installment.payment_method = payload.method
    db.commit()
    db.refresh(installment)
    result = {
        "id": installment.id,
        "amount": float(installment.amount),
        "due_date": installment.due_date.isoformat(),
        "paid_at": installment.paid_at.isoformat(),
        "status": installment.status,
        "payment_method": installment.payment_method,
        "invoice_id": installment.invoice_id,
    }
    _audit(db, user, "dental_installment_paid", "dental_installment", installment.id, patient.id)
    return result