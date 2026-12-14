"""Platform -> clinic billing (what clinics pay US), modelled after the Plytix billing-service:
issuer snapshot, sequential registered numbers, payment attempts, card on file (Stripe)."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint

from app.core.config import (
    DEFAULT_APP_LEGAL_ADDRESS,
    DEFAULT_APP_LEGAL_CITY,
    DEFAULT_APP_LEGAL_NAME,
    DEFAULT_APP_LEGAL_POSTAL_CODE,
    DEFAULT_APP_LEGAL_TAX_ID,
    DEFAULT_PLATFORM_BILLING_EMAIL,
)
from app.db.session import Base


class InvoiceIssuer(Base):
    """Our legal entity: printed as seller on every invoice. Single row (id=1) for now."""
    __tablename__ = "invoice_issuers"

    id = Column(Integer, primary_key=True)
    company_name = Column(String, nullable=False, default=DEFAULT_APP_LEGAL_NAME)
    vat_name = Column(String, nullable=True, default=DEFAULT_APP_LEGAL_TAX_ID)
    address = Column(String, nullable=True, default=DEFAULT_APP_LEGAL_ADDRESS)
    city = Column(String, nullable=True, default=DEFAULT_APP_LEGAL_CITY)
    zip_code = Column(String, nullable=True, default=DEFAULT_APP_LEGAL_POSTAL_CODE)
    country = Column(String, nullable=True, default="ES")
    email = Column(String, nullable=True, default=DEFAULT_PLATFORM_BILLING_EMAIL)
    phone = Column(String, nullable=True)
    bank_details = Column(String, nullable=True)
    series_prefix = Column(String, nullable=False, default="TM")
    vat_rate = Column(Numeric(5, 2), nullable=False, default=21)
    grace_days = Column(Integer, nullable=False, default=15)  # days to pay before overdue


class ClinicBilling(Base):
    """Fiscal data of the clinic as CUSTOMER of the platform + card on file."""
    __tablename__ = "clinic_billing"
    __table_args__ = (UniqueConstraint("clinic_id", name="uq_clinic_billing_clinic"),)

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    company_name = Column(String, nullable=True)
    vat_name = Column(String, nullable=True)  # CIF
    address = Column(String, nullable=True)
    city = Column(String, nullable=True)
    zip_code = Column(String, nullable=True)
    country = Column(String, nullable=True, default="ES")
    email = Column(String, nullable=True)
    vat_excluded = Column(Boolean, default=False)  # e.g. intra-EU reverse charge

    stripe_customer_id = Column(String, nullable=True)
    payment_method_id = Column(String, nullable=True)
    card_brand = Column(String, nullable=True)
    card_last4 = Column(String, nullable=True)
    card_exp = Column(String, nullable=True)  # MM/YY
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class InvoicePaymentAttempt(Base):
    __tablename__ = "invoice_payment_attempts"

    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"), nullable=False, index=True)
    manual = Column(Boolean, default=False)
    success = Column(Boolean, default=False)
    amount = Column(Numeric(10, 2), nullable=True)
    gateway_id = Column(String, nullable=True)
    gateway_status = Column(Text, nullable=True)
    card_last4 = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ClinicPlanOverride(Base):
    """Per-clinic custom deal on top of its plan (e.g. a 'Pro' with more professionals, a negotiated price).
    Any NULL field falls back to the plan's value."""
    __tablename__ = "clinic_plan_overrides"
    __table_args__ = (UniqueConstraint("clinic_id", name="uq_plan_override_clinic"),)

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    monthly_price = Column(Numeric(10, 2), nullable=True)
    doctors_limit = Column(Integer, nullable=True)          # facultativos included in the price
    included_workstations = Column(Integer, nullable=True)
    included_users = Column(Integer, nullable=True)         # free administrative users
    excess_doctor_price = Column(Numeric(10, 2), nullable=True)
    excess_workstation_price = Column(Numeric(10, 2), nullable=True)
    excess_user_price = Column(Numeric(10, 2), nullable=True)
    notes = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ClinicDiscount(Base):
    """Discount / free months / goodwill credit applied automatically to upcoming invoices of ONE clinic.

    kind: percent (value = %) or fixed (value = EUR off). Limited by remaining_uses (number of invoices) and/or dates.
    remaining_uses = NULL means no limit (permanent until valid_to / deactivated)."""
    __tablename__ = "clinic_discounts"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    kind = Column(String(10), nullable=False, default="percent")  # percent | fixed
    value = Column(Numeric(10, 2), nullable=False)
    # discount = reduces the invoice; charge = extra line added (onboarding fee, custom service). Mirrors Plytix "Invoice set up".
    line_type = Column(String(10), nullable=True, default="discount")
    applies_to = Column(String(10), nullable=False, default="all")  # all | plan | addons
    reason = Column(String(200), nullable=False)
    remaining_uses = Column(Integer, nullable=True)
    valid_from = Column(DateTime, nullable=True)
    valid_to = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    created_by_email = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
