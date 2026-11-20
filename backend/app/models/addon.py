"""Platform add-ons: catalog (managed by superadmin) and per-clinic activation."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.db.session import Base


class Addon(Base):
    """Catalog entry. Adding a row here is all it takes to sell a new add-on;
    code paths gate on `require_addon(code)` / `clinic_has_addon(db, clinic_id, code)`."""
    __tablename__ = "addons"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(60), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    monthly_price = Column(Numeric(10, 2), nullable=False, default=0)
    # flat: price per clinic/month; per_user: price x active users/month
    pricing_model = Column(String(20), nullable=False, default="flat")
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
    config = Column(Text, nullable=True)  # JSON, add-on specific settings
    activated_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)

    addon = relationship("Addon")
    clinic = relationship("Clinic")
