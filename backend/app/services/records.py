"""Append-only clinical notes: authorship + SHA-256 hash chain per patient (tamper evidence)."""
import hashlib
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.history import ClinicalRecord

FIELDS = ("chief_complaint", "background", "assessment", "plan", "allergies", "medications", "custom_fields")


def record_hash(r: ClinicalRecord) -> str:
    raw = "|".join(str(x) for x in (
        r.patient_id, r.clinic_id, r.author_id, r.amends_id, r.created_at.strftime("%Y%m%d%H%M%S"),
        *[(getattr(r, f) or "") for f in FIELDS], r.prev_hash or ""))
    return hashlib.sha256(raw.encode()).hexdigest()


def _last_hash(db: Session, patient_id: int) -> str:
    last = (db.query(ClinicalRecord.record_hash)
            .filter(ClinicalRecord.patient_id == patient_id, ClinicalRecord.record_hash.isnot(None))
            .order_by(ClinicalRecord.id.desc()).first())
    return last[0] if last else ""


def add_record(db: Session, patient, author_id: int | None, data: dict, amends_id: int | None = None,
               created_at: datetime | None = None) -> ClinicalRecord:
    """The ONLY way a clinical note is created. Corrections are new notes pointing at the original (amends_id)."""
    r = ClinicalRecord(patient_id=patient.id, clinic_id=patient.clinic_id, author_id=author_id, amends_id=amends_id,
                       created_at=created_at or datetime.utcnow(), **{f: data.get(f) for f in FIELDS})
    r.prev_hash = _last_hash(db, patient.id)
    r.record_hash = record_hash(r)
    db.add(r)
    db.flush()
    return r


def verify_chain(db: Session, patient_id: int) -> dict:
    rows = (db.query(ClinicalRecord).filter(ClinicalRecord.patient_id == patient_id, ClinicalRecord.record_hash.isnot(None))
            .order_by(ClinicalRecord.id).all())
    prev, broken = "", []
    for r in rows:
        if (r.prev_hash or "") != prev or record_hash(r) != r.record_hash:
            broken.append(r.id)
        prev = r.record_hash
    legacy = db.query(ClinicalRecord).filter(ClinicalRecord.patient_id == patient_id, ClinicalRecord.record_hash.is_(None)).count()
    return {"checked": len(rows), "valid": not broken, "broken": broken, "legacy_unsigned": legacy}


def rehash_patient(db: Session, patient_id: int) -> None:
    """Only for the legal right-to-be-forgotten anonymisation (a logged system action): re-seal the chain."""
    prev = ""
    for r in db.query(ClinicalRecord).filter(ClinicalRecord.patient_id == patient_id, ClinicalRecord.record_hash.isnot(None)).order_by(ClinicalRecord.id):
        r.prev_hash = prev
        r.record_hash = record_hash(r)
        prev = r.record_hash
