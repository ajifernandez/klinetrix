"""Query helpers for clinic membership context and legacy-account backfill."""

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.clinic import Clinic
from app.models.membership import ClinicMembership
from app.models.user import User


def clinical_membership_filter():
    return or_(
        ClinicMembership.role.in_(["specialist", "medical_admin"]),
        ClinicMembership.is_medical_professional.is_(True),
    )


def active_memberships(db: Session, user_id: int) -> list[ClinicMembership]:
    return (
        db.query(ClinicMembership)
        .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
        .filter(
            ClinicMembership.user_id == user_id,
            ClinicMembership.status == "active",
            Clinic.is_active.is_(True),
        )
        .order_by(Clinic.name.asc(), ClinicMembership.id.asc())
        .all()
    )


def resolve_active_membership(
    db: Session,
    user: User,
    membership_id: int | None = None,
    clinic_id: int | None = None,
) -> ClinicMembership | None:
    query = (
        db.query(ClinicMembership)
        .join(Clinic, Clinic.id == ClinicMembership.clinic_id)
        .filter(
            ClinicMembership.user_id == user.id,
            ClinicMembership.status == "active",
            Clinic.is_active.is_(True),
        )
    )
    if membership_id is not None:
        query = query.filter(ClinicMembership.id == membership_id)
    elif clinic_id is not None:
        query = query.filter(ClinicMembership.clinic_id == clinic_id)
    elif user.clinic_id is not None:
        query = query.filter(ClinicMembership.clinic_id == user.clinic_id)
    else:
        query = query.order_by(ClinicMembership.id.asc())
    membership = query.first()
    if membership and clinic_id is not None and membership.clinic_id != clinic_id:
        return None
    return membership


def ensure_legacy_memberships(db: Session) -> int:
    """Backfill an active membership for each legacy user with a clinic_id."""
    created = 0
    users = (
        db.query(User)
        .filter(User.clinic_id.isnot(None), User.is_superuser.isnot(True))
        .all()
    )
    for user in users:
        exists = (
            db.query(ClinicMembership.id)
            .filter(
                ClinicMembership.user_id == user.id,
                ClinicMembership.clinic_id == user.clinic_id,
            )
            .first()
        )
        if exists:
            continue
        db.add(
            ClinicMembership(
                user_id=user.id,
                clinic_id=user.clinic_id,
                role=user.role or "specialist",
                status="active",
                is_medical_professional=bool(user.is_medical_professional) or user.role in {"specialist", "medical_admin"},
                commission_pct=user.commission_pct,
                ical_token=user.ical_token,
            )
        )
        created += 1
    if created:
        db.commit()
    return created