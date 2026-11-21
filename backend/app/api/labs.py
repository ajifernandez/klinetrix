"""Laboratory results (add-on lab_integration): manual entry by the doctor and a push endpoint for laboratories."""
from datetime import datetime
import json

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.permissions import clinic_scoped, ensure_same_clinic, require_addon, require_perm
from app.db.session import get_db
from app.models.addon import ClinicAddon
from app.models.extras import LabResult
from app.models.user import Patient, User

router = APIRouter()
ADDON = "lab_integration"
_read = Depends(require_addon(ADDON))


class ResultIn(BaseModel):
    parameter: str = Field(min_length=1, max_length=100)
    value: float
    unit: str | None = None
    ref_min: float | None = None
    ref_max: float | None = None
    taken_at: datetime | None = None
    lab_name: str | None = None


def _out(r: LabResult) -> dict:
    flag = "low" if r.ref_min is not None and r.value < r.ref_min else "high" if r.ref_max is not None and r.value > r.ref_max else "ok"
    return {"id": r.id, "parameter": r.parameter, "value": r.value, "unit": r.unit, "ref_min": r.ref_min, "ref_max": r.ref_max,
            "taken_at": r.taken_at.isoformat(), "source": r.source, "lab_name": r.lab_name, "flag": flag}


@router.get("/patient/{patient_id}")
def patient_results(patient_id: int, user: User = Depends(require_perm("clinical.read")), _=_read, db: Session = Depends(get_db)):
    """All results, plus a per-parameter series (oldest first) ready for trend charts."""
    ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    rows = db.query(LabResult).filter(LabResult.patient_id == patient_id).order_by(LabResult.taken_at).all()
    series: dict[str, list] = {}
    for r in rows:
        series.setdefault(r.parameter, []).append(_out(r))
    return {"parameters": [{"parameter": p, "unit": v[-1]["unit"], "latest": v[-1], "points": v} for p, v in sorted(series.items())]}


@router.post("/patient/{patient_id}", status_code=201)
def add_result(patient_id: int, p: ResultIn, user: User = Depends(require_perm("clinical.write")), _=_read, db: Session = Depends(get_db)):
    patient = ensure_same_clinic(db.query(Patient).filter(Patient.id == patient_id).first(), user)
    r = LabResult(clinic_id=patient.clinic_id, patient_id=patient_id, created_by_id=user.id, source="manual",
                  **{**p.model_dump(), "taken_at": p.taken_at or datetime.utcnow()})
    db.add(r)
    db.commit()
    return _out(r)


@router.delete("/{result_id}")
def delete_result(result_id: int, user: User = Depends(require_perm("clinical.write")), _=_read, db: Session = Depends(get_db)):
    r = ensure_same_clinic(db.query(LabResult).filter(LabResult.id == result_id).first(), user)
    db.delete(r)
    db.commit()
    return {"detail": "deleted"}


# ─── Laboratory push (machine to machine, API key per clinic) ───────────────

class ImportItem(ResultIn):
    external_id: str | None = None


class ImportBody(BaseModel):
    patient_email: str | None = None
    patient_tax_id: str | None = None
    results: list[ImportItem] = Field(min_length=1, max_length=500)


@router.get("/api-key")
def api_key(user: User = Depends(require_perm("settings.manage")), _=_read, db: Session = Depends(get_db)):
    """Clinic's key for the lab to authenticate its push (created on first use)."""
    import secrets

    row = db.query(ClinicAddon).filter(ClinicAddon.clinic_id == user.clinic_id, ClinicAddon.addon_code == ADDON).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Add-on not configured")
    cfg = json.loads(row.config) if row.config else {}
    if not cfg.get("api_key"):
        cfg["api_key"] = "lab_" + secrets.token_urlsafe(24)
        row.config = json.dumps(cfg)
        db.commit()
    return {"api_key": cfg["api_key"], "endpoint": "/api/v1/labs/import"}


@router.post("/import")
def lab_import(body: ImportBody, x_lab_key: str = Header(...), db: Session = Depends(get_db)):
    """Lab -> platform. Identifies the clinic by API key and the patient by e-mail or NIF; idempotent on external_id."""
    from app.services import patients as patient_svc

    row = next((r for r in db.query(ClinicAddon).filter(ClinicAddon.addon_code == ADDON, ClinicAddon.enabled.is_(True)).all()
                if r.config and json.loads(r.config).get("api_key") == x_lab_key), None)
    if not row:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid key")
    patient = patient_svc.find_by_email(db, row.clinic_id, body.patient_email) if body.patient_email else None
    if not patient and body.patient_tax_id:
        patient = next((p for p in db.query(Patient).filter(Patient.clinic_id == row.clinic_id).all()
                        if (p.tax_id or "").lower() == body.patient_tax_id.lower()), None)
    if not patient:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Patient not found in this clinic")
    created = skipped = 0
    for it in body.results:
        if it.external_id and db.query(LabResult).filter(LabResult.clinic_id == row.clinic_id, LabResult.external_id == it.external_id).first():
            skipped += 1
            continue
        data = it.model_dump(exclude={"external_id"})
        db.add(LabResult(clinic_id=row.clinic_id, patient_id=patient.id, source="lab", external_id=it.external_id,
                         **{**data, "taken_at": it.taken_at or datetime.utcnow()}))
        created += 1
    db.commit()
    return {"created": created, "skipped": skipped}
