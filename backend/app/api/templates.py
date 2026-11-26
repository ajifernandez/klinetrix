from datetime import datetime
from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.permissions import clinic_scoped, ensure_same_clinic, has_perm
from app.db.session import get_db
from app.models.template import ClinicalTemplate as ClinicalTemplateModel
from app.models.user import User
from app.schemas.template import (
    ClinicalTemplate as ClinicalTemplateSchema,
    ClinicalTemplateCreate,
    ClinicalTemplateUpdate,
)

router = APIRouter()

# Default layout config used when no specialty profile exists
DEFAULT_LAYOUT_CONFIG: dict[str, Any] = {
    "summary_sections": [
        {"type": "alerts", "label": "Alertas"},
        {"type": "antecedentes", "label": "Antecedentes clínicos"},
        {"type": "allergies", "label": "Alergias"},
        {"type": "medications", "label": "Medicación actual"},
        {"type": "stats", "label": "Estadísticas"},
    ],
    "note_fields": [
        {"field": "chief_complaint", "label": "Motivo de consulta", "required": True, "type": "textarea", "layout": "full"},
        {"field": "vitals", "label": "Signos vitales", "required": False, "type": "input", "layout": "half"},
        {"field": "allergies", "label": "Alergias", "required": False, "type": "input", "layout": "half"},
        {"field": "medications", "label": "Medicación", "required": False, "type": "textarea", "layout": "half"},
        {"field": "background", "label": "Antecedentes", "required": False, "type": "textarea", "layout": "full"},
        {"field": "assessment", "label": "Valoración", "required": False, "type": "textarea", "layout": "full"},
        {"field": "plan", "label": "Plan de tratamiento", "required": False, "type": "textarea", "layout": "full"},
    ],
}


def _require_medical_user(current_user: User):
    if not has_perm(current_user, "templates.manage"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")


def _get_specialty_profile(specialty: str, clinic_id: int, db: Session) -> Optional[dict[str, Any]]:
    """Return the layout_config for a specialty profile template, or None."""
    if not specialty:
        return None
    template = (
        db.query(ClinicalTemplateModel)
        .filter(ClinicalTemplateModel.specialty == specialty)
        .filter(ClinicalTemplateModel.layout_config.isnot(None))
        .filter(ClinicalTemplateModel.clinic_id == clinic_id)
        .first()
    )
    return template.layout_config if template else None


@router.get("/", response_model=list[ClinicalTemplateSchema])
def list_templates(
    specialty: Optional[str] = Query(None, description="Filter by specialty"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_medical_user(current_user)
    q = db.query(ClinicalTemplateModel).filter(ClinicalTemplateModel.clinic_id == current_user.clinic_id)
    if specialty:
        # Return templates for this specialty + templates without specialty (backward compat)
        q = q.filter(
            (ClinicalTemplateModel.specialty == specialty) | (ClinicalTemplateModel.specialty.is_(None))
        )
    return q.order_by(ClinicalTemplateModel.name.asc()).all()


@router.get("/specialty-profiles", response_model=dict[str, Any])
def list_specialty_profiles(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return layout configs for all specialties that have a profile defined."""
    _require_medical_user(current_user)
    profiles: dict[str, dict[str, Any]] = {}
    templates = (
        db.query(ClinicalTemplateModel)
        .filter(ClinicalTemplateModel.clinic_id == current_user.clinic_id)
        .filter(ClinicalTemplateModel.specialty.isnot(None))
        .filter(ClinicalTemplateModel.layout_config.isnot(None))
        .all()
    )
    for t in templates:
        if t.specialty:
            profiles[t.specialty] = {
                "specialty": t.specialty,
                "layout_config": t.layout_config,
                "template_id": t.id,
            }
    return profiles


@router.get("/specialty-profiles/{specialty}", response_model=dict[str, Any])
def get_specialty_profile(
    specialty: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the layout config for a specific specialty, or the default layout."""
    _require_medical_user(current_user)
    config = _get_specialty_profile(specialty, current_user.clinic_id, db)
    if config is None:
        return {
            "specialty": specialty,
            "layout_config": DEFAULT_LAYOUT_CONFIG,
            "is_default": True,
        }
    return {
        "specialty": specialty,
        "layout_config": config,
        "is_default": False,
    }


@router.put("/specialty-profiles/{specialty}", response_model=dict[str, Any])
def save_specialty_profile(
    specialty: str,
    payload: dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save or update the layout config for a specialty profile."""
    if not has_perm(current_user, "templates.manage"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    layout_config = payload.get("layout_config")
    if not layout_config:
        raise HTTPException(status_code=400, detail="layout_config is required")

    # Find existing specialty profile template
    template = (
        db.query(ClinicalTemplateModel)
        .filter(ClinicalTemplateModel.specialty == specialty)
        .filter(ClinicalTemplateModel.layout_config.isnot(None))
        .filter(ClinicalTemplateModel.clinic_id == current_user.clinic_id)
        .first()
    )

    if template:
        # Update existing
        template.layout_config = layout_config
        template.name = f"Perfil: {specialty}"
    else:
        # Create new specialty profile template
        template = ClinicalTemplateModel(
            name=f"Perfil: {specialty}",
            description=f"Perfil visual para especialidad {specialty}",
            specialty=specialty,
            layout_config=layout_config,
            created_at=datetime.utcnow(),
            created_by_id=current_user.id,
            clinic_id=current_user.clinic_id,
        )
        db.add(template)

    db.commit()
    db.refresh(template)
    return {
        "specialty": specialty,
        "layout_config": template.layout_config,
        "template_id": template.id,
    }


@router.post("/", response_model=ClinicalTemplateSchema)
def create_template(
    payload: ClinicalTemplateCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_medical_user(current_user)
    template = ClinicalTemplateModel(
        name=payload.name,
        description=payload.description,
        specialty=payload.specialty,
        layout_config=payload.layout_config,
        chief_complaint=payload.chief_complaint,
        background=payload.background,
        assessment=payload.assessment,
        plan=payload.plan,
        allergies=payload.allergies,
        medications=payload.medications,
        created_at=datetime.utcnow(),
        created_by_id=current_user.id,
        clinic_id=current_user.clinic_id,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


@router.get("/{template_id}", response_model=ClinicalTemplateSchema)
def get_template(
    template_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_medical_user(current_user)
    template = ensure_same_clinic(
        db.query(ClinicalTemplateModel).filter(ClinicalTemplateModel.id == template_id).first(), current_user
    )
    return template


@router.put("/{template_id}", response_model=ClinicalTemplateSchema)
def update_template(
    template_id: int,
    payload: ClinicalTemplateUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_medical_user(current_user)
    template = ensure_same_clinic(
        db.query(ClinicalTemplateModel).filter(ClinicalTemplateModel.id == template_id).first(), current_user
    )
    update_data = payload.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(template, field, value)
    db.commit()
    db.refresh(template)
    return template


@router.delete("/{template_id}")
def delete_template(
    template_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_medical_user(current_user)
    template = ensure_same_clinic(
        db.query(ClinicalTemplateModel).filter(ClinicalTemplateModel.id == template_id).first(), current_user
    )
    db.delete(template)
    db.commit()
    return {"detail": "Template deleted"}
