"""Query whether a patient's current address has a permanent bounce/complaint."""

import re

from app.core.security import blind_index
from app.db.session import SessionLocal
from app.models.user import Patient


def is_patient_email_suppressed(email: str, clinic_id: str | int | None = None) -> bool:
    if not email:
        return False
    email_hash = blind_index(email)
    session = SessionLocal()
    try:
        query = session.query(Patient.id).filter(
            Patient.email_hash == email_hash,
            Patient.email_suppression_email_hash == email_hash,
        )
        if clinic_id is not None:
            value = str(clinic_id).strip()
            if not value.isdigit():
                match = re.fullmatch(r"clinic(?:-opaque)?[-:_](\d+)", value, re.IGNORECASE)
                value = match.group(1) if match else ""
            if value:
                query = query.filter(Patient.clinic_id == int(value))
        return query.first() is not None
    finally:
        session.close()