"""Platform add-ons: catalog (managed by superadmin) and per-clinic activation."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.db.session import Base

RETIRED_ADDON_CODES = frozenset({
    "insurer_gateway", "signature_pad", "patient_invoicing", "video_consultation", "e_signature",
    "medical_imaging", "calendar_sync", "lab_integration", "waiting_room",
})


class Addon(Base):
    """Catalog entry. An add-on is sellable only when active and released;
    code paths gate on `require_addon(code)` / `clinic_has_addon(db, clinic_id, code)`."""
    __tablename__ = "addons"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(60), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    monthly_price = Column(Numeric(10, 2), nullable=False, default=0)
    # flat: price per clinic/month; per_user: price x administrative users;
    # per_unit: price x licensed quantity (e.g. signature tablets);
    # metered: monthly price includes `included_units`; extra units cost `unit_price` each (WhatsApp messages, video minutes)
    pricing_model = Column(String(20), nullable=False, default="flat")
    included_units = Column(Integer, nullable=True, default=0)
    unit_price = Column(Numeric(10, 4), nullable=True, default=0)
    unit_label = Column(String(30), nullable=True)
    is_active = Column(Boolean, default=True)
    # False = roadmap item ("próximamente"): can be pre-sold/enabled but is flagged as in development
    released = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ClinicAddon(Base):
    """Add-on activated for a specific clinic (only these clinics see the feature)."""
    __tablename__ = "clinic_addons"
    __table_args__ = (UniqueConstraint("clinic_id", "addon_code", name="uq_clinic_addon"),)

    id = Column(Integer, primary_key=True, index=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    addon_code = Column(String(60), ForeignKey("addons.code"), nullable=False, index=True)
    enabled = Column(Boolean, default=True, nullable=False)
    custom_price = Column(Numeric(10, 2), nullable=True)  # negotiated price overrides catalog
    quantity = Column(Integer, nullable=True, default=1)  # licensed units for per_unit add-ons
    config = Column(Text, nullable=True)  # JSON, add-on specific settings
    activated_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)

    addon = relationship("Addon")
    clinic = relationship("Clinic")


class AddonUsage(Base):
    """Metered consumption per clinic, add-on and month (WhatsApp messages sent, video minutes...)."""
    __tablename__ = "addon_usage"
    __table_args__ = (UniqueConstraint("clinic_id", "addon_code", "month", name="uq_addon_usage"),)

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    addon_code = Column(String(60), nullable=False, index=True)
    month = Column(String(7), nullable=False)
    units = Column(Integer, nullable=False, default=0)


class PlanChangeLog(Base):
    """Audit trail of commercial changes per clinic (plan, add-ons, status): who changed what and when."""
    __tablename__ = "plan_change_log"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_email = Column(String, nullable=True)
    action = Column(String(40), nullable=False)  # plan_assigned | addon_enabled | addon_disabled | clinic_suspended ...
    detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
