"""Add-on data: lab results, medical imaging, and agenda blocks (guardias, comidas...)."""
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text

from app.db.session import Base


class LabResult(Base):
    """One analytical parameter value (add-on lab_integration): entered by hand or pushed by a laboratory."""
    __tablename__ = "lab_results"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    parameter = Column(String(100), nullable=False, index=True)  # e.g. Glucosa
    value = Column(Float, nullable=False)
    unit = Column(String(30), nullable=True)
    ref_min = Column(Float, nullable=True)
    ref_max = Column(Float, nullable=True)
    taken_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    source = Column(String(30), default="manual")  # manual | lab
    lab_name = Column(String(100), nullable=True)
    external_id = Column(String(100), nullable=True, index=True)  # idempotent imports
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ImagingStudy(Base):
    """Medical image (add-on medical_imaging). Stored in the DB: fine for MVP sizes, move to object storage later."""
    __tablename__ = "imaging_studies"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    title = Column(String(150), nullable=False)
    modality = Column(String(30), nullable=True)  # Rx, Eco, Dermatoscopia, TAC, RM, Foto...
    notes = Column(Text, nullable=True)
    mime = Column(String(40), nullable=False)
    data = Column(LargeBinary, nullable=False)
    taken_at = Column(DateTime, default=datetime.utcnow)
    uploaded_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class AgendaBlock(Base):
    """Time the agenda cannot be booked: lunch, guardia, vacation. doctor_id NULL = whole clinic."""
    __tablename__ = "agenda_blocks"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    doctor_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    start = Column(DateTime, nullable=False, index=True)
    end = Column(DateTime, nullable=False)
    reason = Column(String(150), nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)


class WhatsappBroadcast(Base):
    """Audit of every bulk WhatsApp send: who sent a message to which shift, and how it went."""
    __tablename__ = "whatsapp_broadcasts"

    id = Column(Integer, primary_key=True)
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    user_name = Column(String, nullable=True)
    day = Column(String(10), nullable=False)          # YYYY-MM-DD of the appointments
    filters = Column(String(300), nullable=True)      # human readable: "Pediatría · tarde"
    total = Column(Integer, default=0)
    sent = Column(Integer, default=0)
    failed = Column(Integer, default=0)
    message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class StatusIncident(Base):
    """Public status page incident: records outages, maintenance, and resolved issues."""
    __tablename__ = "status_incidents"

    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    service = Column(String(50), nullable=False, index=True)  # backend, database, email, jitsi, stripe, all
    severity = Column(String(20), nullable=False, default="minor")  # minor, major, critical, maintenance
    status = Column(String(20), nullable=False, default="investigating", index=True)
    # investigating, identified, monitoring, resolved
    started_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
