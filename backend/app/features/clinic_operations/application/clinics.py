"""Clinic lookup operations shared by clinic operations adapters."""

from sqlalchemy.orm import Session

from app.models.clinic import Clinic


class ClinicNotAssignedError(Exception):
    """Raised when an account has no assigned clinic record."""


def get_clinic(db: Session, clinic_id: int | None) -> Clinic:
    clinic = db.query(Clinic).filter(Clinic.id == clinic_id).first()
    if not clinic:
        raise ClinicNotAssignedError("No clinic assigned")
    return clinic