"""Role -> permission matrix, tenant scoping helpers and add-on gating.

One place decides who can do what. The same matrix is returned by /auth/me so the
frontend builds each role's menu from it (UI hides, API enforces).
"""
from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db

ALL_PERMS = {
    "patients.read", "patients.write",
    "clinical.read", "clinical.write",          # medical records
    "consultations.manage",                      # whole-clinic agenda
    "consultations.own",                         # own agenda
    "billing.view", "billing.manage",            # patient invoices / collections
    "settlements.view",                          # doctor settlements
    "insurance.manage", "services.manage",
    "staff.manage", "settings.manage", "subscription.view",
    "audit.view", "monitoring.view",
    "templates.manage", "earnings.own",
}

ROLE_PERMS: dict[str, set[str]] = {
    "owner": set(ALL_PERMS),
    "it_admin": {
        "staff.manage", "settings.manage", "subscription.view",
        "audit.view", "monitoring.view",
    },
    "medical_admin": {
        "patients.read", "patients.write", "clinical.read", "clinical.write",
        "consultations.manage", "consultations.own", "billing.view", "billing.manage",
        "insurance.manage", "services.manage", "staff.manage", "settings.manage",
        "subscription.view", "settlements.view", "audit.view", "monitoring.view", "templates.manage",
    },
    "administration": {
        "patients.read", "patients.write", "consultations.manage", "billing.view",
        "billing.manage", "settlements.view", "insurance.manage", "services.manage",
    },
    "reception": {
        "patients.read", "patients.write", "consultations.manage",
    },
    "specialist": {
        "patients.read", "clinical.read", "clinical.write", "consultations.own",
        "templates.manage", "earnings.own",  # doctors see only their own consultations/payments
    },
}
ROLE_PERMS["admin"] = ROLE_PERMS["medical_admin"]  # legacy alias

ROLES = [
    "owner", "it_admin", "medical_admin", "administration", "reception", "specialist",
]
DOCTOR_ROLES = {"specialist"}


def perms_for(user) -> set[str]:
    if user.is_superuser:
        return set(ALL_PERMS)
    perms = set(ROLE_PERMS.get(getattr(user, "role", None) or "", set()))
    if user.is_medical_professional:  # flagged doctors keep clinical access whatever their role
        perms |= ROLE_PERMS["specialist"]
    return perms


def has_perm(user, perm: str) -> bool:
    return perm in perms_for(user)


def can_access_internal_video(user) -> bool:
    """Video consultations are reserved for platform administrators and their support sessions."""
    return bool(user.is_superuser or getattr(user, "support_access", False))


def is_video_consultation_service(name: str | None) -> bool:
    value = (name or "").casefold()
    return "videoconsulta" in value or "teleconsulta" in value or (
        "video" in value and "consult" in value
    )


def home_for(user) -> str:
    if user.is_superuser:
        return "/superadmin"
    role = getattr(user, "role", None)
    if role in (
        "owner", "it_admin", "medical_admin", "admin",
        "administration", "reception",
    ):
        return "/admin"
    return "/doctor" if (role == "specialist" or user.is_medical_professional) else "/"


def require_role(allowed_roles: list[str]):
    """FastAPI dependency: user's role must be in the allowed list."""
    from app.features.identity.dependencies import get_current_user

    def dep(user=Depends(get_current_user)):
        role = getattr(user, "role", None) or ""
        if role not in allowed_roles and not user.is_superuser:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
        return user

    return dep


def require_perm(*perms: str):
    """FastAPI dependency: user must hold ANY of the given permissions."""
    from app.features.identity.dependencies import get_current_user

    def dep(user=Depends(get_current_user)):
        have = perms_for(user)
        if not any(p in have for p in perms):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Not authorized")
        return user

    return dep


def require_clinic_module(*modules: str):
    """FastAPI dependency requiring at least one enabled module for the active clinic."""
    from app.features.identity.dependencies import get_current_user

    def dep(user=Depends(get_current_user)):
        if user.is_superuser:
            return user
        clinic = getattr(user, "clinic", None)
        from app.core.clinic_config import clinic_has_module

        if not any(clinic_has_module(clinic, module) for module in modules):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
        return user

    return dep


def clinic_scoped(query, model, user):
    """Restrict a query to the user's clinic. Superadmin sees everything."""
    if user.is_superuser:
        return query
    from sqlalchemy import or_

    from app.models.clinic_ops import ClinicService, InsuranceCollection, PatientInvoice
    from app.models.consultation import Consultation
    from app.models.consultation import Payment

    if model is Consultation and not can_access_internal_video(user):
        query = query.filter(Consultation.consultation_type != "video")
    elif model is ClinicService and not can_access_internal_video(user):
        query = query.filter(
            ~or_(
                ClinicService.name.ilike("%videoconsulta%"),
                ClinicService.name.ilike("%teleconsulta%"),
                ClinicService.name.ilike("%video%") & ClinicService.name.ilike("%consult%"),
            )
        )
    elif model is Payment:
        query = query.filter(Payment.consultation.has(Consultation.consultation_type != "video"))
    elif model is PatientInvoice:
        query = query.filter(
            or_(
                PatientInvoice.consultation_id.is_(None),
                PatientInvoice.consultation.has(Consultation.consultation_type != "video"),
            )
        )
    elif model is InsuranceCollection:
        query = query.filter(
            or_(
                InsuranceCollection.consultation_id.is_(None),
                InsuranceCollection.consultation.has(Consultation.consultation_type != "video"),
            )
        )
    from app.models.user import User

    if model is User:
        from app.models.membership import ClinicMembership

        return query.join(ClinicMembership, ClinicMembership.user_id == User.id).filter(
            ClinicMembership.clinic_id == user.clinic_id,
            ClinicMembership.status == "active",
        )
    return query.filter(model.clinic_id == user.clinic_id)


def ensure_same_clinic(obj, user):
    """404 (not 403, don't leak existence) when obj belongs to another clinic."""
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    from app.models.clinic_ops import ClinicService, InsuranceCollection, PatientInvoice
    from app.models.consultation import Consultation, Payment

    if isinstance(obj, Consultation) and obj.consultation_type == "video" and not can_access_internal_video(user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if isinstance(obj, ClinicService) and is_video_consultation_service(obj.name) and not can_access_internal_video(user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if isinstance(obj, (InsuranceCollection, PatientInvoice, Payment)) and not can_access_internal_video(user):
        consultation = getattr(obj, "consultation", None)
        if consultation and consultation.consultation_type == "video":
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if not user.is_superuser:
        from app.models.user import User

        if isinstance(obj, User):
            belongs = any(
                membership.clinic_id == user.clinic_id and membership.status == "active"
                for membership in obj.memberships
            )
            if not belongs:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
        elif getattr(obj, "clinic_id", None) != user.clinic_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return obj


def _clinic_is_in_trial(db: Session, clinic_id: int | None) -> bool:
    """Return whether the clinic is currently in trial status."""
    if not clinic_id:
        return False
    from app.models.clinic import Clinic

    clinic = db.query(Clinic.id, Clinic.status).filter(Clinic.id == clinic_id).first()
    return bool(clinic and clinic.status == "trial")


def clinic_has_addon(db: Session, clinic_id: int | None, code: str) -> bool:
    from datetime import datetime

    from app.core.addon_catalog import BLOCKED_ADDON_CODES
    from app.models.addon import Addon, ClinicAddon

    if not clinic_id or code in BLOCKED_ADDON_CODES:
        return False
    addon = db.query(Addon).filter(Addon.code == code).first()
    if not addon or not addon.is_active or addon.released is False:
        return False
    # Trial clinics get access to all active, released add-ons without subscribing.
    if _clinic_is_in_trial(db, clinic_id):
        return True
    row = (
        db.query(ClinicAddon)
        .join(Addon, Addon.code == ClinicAddon.addon_code)
        .filter(
            ClinicAddon.clinic_id == clinic_id,
            ClinicAddon.addon_code == code,
            ClinicAddon.enabled.is_(True),
            Addon.is_active.is_(True),
        )
        .first()
    )
    return bool(row and (row.expires_at is None or row.expires_at > datetime.utcnow()))


def enabled_addons(db: Session, clinic_id: int | None) -> list[str]:
    from app.core.addon_catalog import BLOCKED_ADDON_CODES
    from app.models.addon import Addon

    if not clinic_id:
        return []
    # Trial clinics see all sellable add-ons as enabled.
    if _clinic_is_in_trial(db, clinic_id):
        return [a.code for a in db.query(Addon).filter(
            Addon.is_active.is_(True), Addon.released.is_not(False),
            Addon.code.notin_(BLOCKED_ADDON_CODES),
        ).all()]
    return [a.code for a in db.query(Addon).filter(
        Addon.is_active.is_(True), Addon.released.is_not(False),
        Addon.code.notin_(BLOCKED_ADDON_CODES),
    ).all()
            if clinic_has_addon(db, clinic_id, a.code)]


def require_addon(code: str):
    """Dependency factory: 402 unless the caller's clinic has the add-on enabled.
    Trial clinics may use active, released add-ons; roadmap and retired entries stay gated."""
    from app.features.identity.dependencies import get_current_user

    def dep(user=Depends(get_current_user), db: Session = Depends(get_db)):
        if user.is_superuser:
            return user
        if not clinic_has_addon(db, user.clinic_id, code):
            raise HTTPException(
                status.HTTP_402_PAYMENT_REQUIRED,
                detail=f"Add-on '{code}' is not enabled for your clinic",
            )
        return user

    return dep
