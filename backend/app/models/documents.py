"""Clinical documents (sick leave, attendance certificates, reports) and doctor self-invoices."""
from datetime import datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint

from app.core.encrypted_type import EncryptedText
from app.db.session import Base


class DocumentTemplate(Base):
    __tablename__ = "document_templates"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    doc_type = Column(String(20), nullable=False)  # sick_leave | attendance | report | other
    name = Column(String(150), nullable=False)
    body = Column(Text, nullable=False)  # placeholders: {paciente} {nif} {fecha} {medico} {colegiado} {clinica}
    created_at = Column(DateTime, default=datetime.utcnow)


class ClinicalDocument(Base):
    __tablename__ = "clinical_documents"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    doctor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    consultation_id = Column(Integer, ForeignKey("consultations.id"), nullable=True)
    number = Column(String(30), nullable=False)  # DOC-2026-0001
    doc_type = Column(String(20), nullable=False)
    title = Column(String(200), nullable=False)
    body = Column(EncryptedText, nullable=False)  # final text (placeholders already resolved)
    valid_from = Column(Date, nullable=True)  # sick leave / certificate period
    valid_to = Column(Date, nullable=True)
    status = Column(String(12), default="issued")  # issued | cancelled
    patient_signature = Column(EncryptedText, nullable=True)  # PNG data URL (optional)
    created_at = Column(DateTime, default=datetime.utcnow)


class SelfInvoice(Base):
    """Autofactura: invoice a professional would issue to the clinic, issued BY the clinic on their behalf."""
    __tablename__ = "self_invoices"
    __table_args__ = (UniqueConstraint("clinic_id", "doctor_id", "month", name="uq_self_invoice_month"),)

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    doctor_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    number = Column(String(30), nullable=False)  # AF-2026-0001
    month = Column(String(7), nullable=False)
    issue_date = Column(Date, nullable=False)
    concept = Column(String(300), nullable=False)
    base = Column(Numeric(10, 2), nullable=False, default=0)  # doctor share
    vat_pct = Column(Numeric(5, 2), nullable=False, default=0)
    vat_total = Column(Numeric(10, 2), nullable=False, default=0)
    irpf_pct = Column(Numeric(5, 2), nullable=False, default=0)  # withholding
    irpf_total = Column(Numeric(10, 2), nullable=False, default=0)
    total = Column(Numeric(10, 2), nullable=False, default=0)  # base + vat - irpf = to pay the doctor
    consultations = Column(Integer, default=0)
    status = Column(String(12), default="issued")  # issued | paid | cancelled
    paid_at = Column(DateTime, nullable=True)
    payment_method = Column(String(20), nullable=True)
    payment_reference = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
