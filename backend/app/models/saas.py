"""Platform -> clinic billing (what clinics pay US), modelled after the Plytix billing-service:
issuer snapshot, sequential registered numbers, payment attempts, card on file (Stripe)."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint

from app.db.session import Base


class InvoiceIssuer(Base):
    """Our legal entity: printed as seller on every invoice. Single row (id=1) for now."""
    __tablename__ = "invoice_issuers"

    id = Column(Integer, primary_key=True)
    company_name = Column(String, nullable=False, default="Telemed S.L.")
    vat_name = Column(String, nullable=True)  # CIF
    address = Column(String, nullable=True)
    city = Column(String, nullable=True)
    zip_code = Column(String, nullable=True)
    country = Column(String, nullable=True, default="ES")
    email = Column(String, nullable=True)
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
