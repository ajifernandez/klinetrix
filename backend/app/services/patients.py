"""Patient lookups. Name/email/phone are Fernet-encrypted (non-deterministic), so SQL
equality/ILIKE can't see them: exact email uses the blind index, free-text search
filters decrypted rows in Python after tenant scoping.
ponytail: Python filter is O(patients per clinic); fine for a clinic, add a search index past ~50k rows.
"""
from sqlalchemy.orm import Session

from app.core.security import blind_index
from app.models.user import Patient


def find_by_email(db: Session, clinic_id: int | None, email: str) -> Patient | None:
    q = db.query(Patient).filter(Patient.email_hash == blind_index(email))
    if clinic_id is not None:
        q = q.filter(Patient.clinic_id == clinic_id)
    return q.first()


def find_all_by_email_hash(db: Session, email_hash: str | None) -> list[Patient]:
    if not email_hash:
        return []
    return db.query(Patient).filter(Patient.email_hash == email_hash).order_by(Patient.clinic_id, Patient.id).all()


def search(patients: list[Patient], q: str | None) -> list[Patient]:
    if not q or not q.strip():
        return patients
    term = q.strip().lower()
    return [
        p for p in patients
        if term in (p.full_name or "").lower()
        or term in (p.email or "").lower()
        or term in (p.phone or "")
        or term in (p.tax_id or "").lower()
    ]
