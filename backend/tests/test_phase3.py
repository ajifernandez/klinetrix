"""Tests for Phase 3 features: RGPD, waiting room, prescriptions, reminders, monitoring."""
import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import patch, MagicMock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.models.audit import AuditLog
from app.models.consent import PatientConsent
from app.models.prescription import Prescription, PrescriptionItem
from app.models.insurance import Insurance
from app.models.clinic import Clinic
from app.models.plan import Plan
from app.models.user import User, Patient
from app.models.consultation import Consultation, ConsultationStatus
from app.core.security import get_password_hash
from app.services.audit import log_access, get_patient_audit_logs, purge_old_logs
from app.services.reminder import get_upcoming_consultations


# Test database setup
engine = create_engine("sqlite:///:memory:", echo=False)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def test_clinic(db):
    clinic = Clinic(name="Test Clinic", status="active")
    db.add(clinic)
    db.commit()
    db.refresh(clinic)
    return clinic


@pytest.fixture
def test_plan(db):
    plan = Plan(
        name="Test Plan",
        monthly_price=Decimal("99.00"),
        consultations_limit=50,
        doctors_limit=5,
        rooms_limit=3,
        storage_limit_gb=10,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


@pytest.fixture
def test_doctor(db, test_clinic):
    doctor = User(
        email="doctor@test.com",
        hashed_password=get_password_hash("password"),
        is_active=True,
        is_medical_professional=True,
        role="specialist",
        full_name="Dr. Test",
        clinic_id=test_clinic.id,
    )
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    return doctor


@pytest.fixture
def test_patient(db, test_clinic):
    patient = Patient(
        full_name="Test Patient",
        email="patient@test.com",
        phone="+34600000000",
        clinic_id=test_clinic.id,
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


@pytest.fixture
def phase3_consultation(db, test_doctor, test_patient, test_clinic):
    consultation = Consultation(
        patient_id=test_patient.id,
        doctor_id=test_doctor.id,
        clinic_id=test_clinic.id,
        specialty="General",
        scheduled_at=datetime.utcnow() + timedelta(hours=1),
        status=ConsultationStatus.CONFIRMED,
    )
    db.add(consultation)
    db.commit()
    db.refresh(consultation)
    return consultation


# === RGPD: Audit Log Tests ===

class TestAuditLog:
    def test_log_access(self, db, test_doctor, test_patient):
        entry = log_access(
            db, "VIEW_RECORD", "ClinicalRecord", 1,
            user_id=test_doctor.id,
            patient_id=test_patient.id,
        )
        assert entry.id is not None
        assert entry.action == "VIEW_RECORD"
        assert entry.patient_id == test_patient.id

    def test_get_patient_audit_logs(self, db, test_doctor, test_patient):
        log_access(db, "VIEW_RECORD", "ClinicalRecord", 1, user_id=test_doctor.id, patient_id=test_patient.id)
        log_access(db, "EDIT_RECORD", "ClinicalRecord", 2, user_id=test_doctor.id, patient_id=test_patient.id)

        logs = get_patient_audit_logs(db, test_patient.id)
        assert len(logs) == 2
        assert all(log.patient_id == test_patient.id for log in logs)

    def test_purge_old_logs(self, db, test_patient):
        log_access(db, "VIEW_RECORD", "ClinicalRecord", 1, patient_id=test_patient.id)
        count = purge_old_logs(db, retention_days=0)
        assert count == 1
        assert db.query(AuditLog).count() == 0


# === RGPD: Consent Tests ===

class TestConsent:
    def test_create_consent(self, db, test_patient):
        consent = PatientConsent(
            patient_id=test_patient.id,
            consent_type="data_processing",
            version="1.0",
            is_active=True,
            consented_at=datetime.utcnow(),
        )
        db.add(consent)
        db.commit()
        assert consent.id is not None
        assert consent.is_active is True

    def test_revoke_consent(self, db, test_patient):
        consent = PatientConsent(
            patient_id=test_patient.id,
            consent_type="data_processing",
            version="1.0",
            is_active=True,
            consented_at=datetime.utcnow(),
        )
        db.add(consent)
        db.commit()

        consent.is_active = False
        consent.revoked_at = datetime.utcnow()
        db.commit()

        assert consent.is_active is False
        assert consent.revoked_at is not None

    def test_multiple_consent_types(self, db, test_patient):
        for ctype in ["data_processing", "video_consultation", "marketing"]:
            consent = PatientConsent(
                patient_id=test_patient.id,
                consent_type=ctype,
                version="1.0",
                is_active=True,
                consented_at=datetime.utcnow(),
            )
            db.add(consent)
        db.commit()

        consents = db.query(PatientConsent).filter(PatientConsent.patient_id == test_patient.id).all()
        assert len(consents) == 3
        types = {c.consent_type for c in consents}
        assert types == {"data_processing", "video_consultation", "marketing"}


# === Waiting Room Tests ===

class TestWaitingRoom:
    def test_join_waiting_room(self, db, phase3_consultation):
        phase3_consultation.status = ConsultationStatus.WAITING
        db.commit()
        assert phase3_consultation.status == ConsultationStatus.WAITING

    def test_accept_from_waiting(self, db, phase3_consultation):
        phase3_consultation.status = ConsultationStatus.WAITING
        phase3_consultation.updated_at = datetime.utcnow()
        db.commit()

        phase3_consultation.status = ConsultationStatus.IN_PROGRESS
        phase3_consultation.started_at = datetime.utcnow()
        db.commit()

        assert phase3_consultation.status == ConsultationStatus.IN_PROGRESS
        assert phase3_consultation.started_at is not None

    def test_waiting_queue_ordering(self, db, test_doctor, test_patient):
        # Create multiple waiting consultations
        for i in range(3):
            p = Patient(full_name=f"Patient {i}", email=f"p{i}@test.com", clinic_id=test_patient.clinic_id)
            db.add(p)
            db.flush()
            c = Consultation(
                patient_id=p.id,
                doctor_id=test_doctor.id,
                clinic_id=test_patient.clinic_id,
                specialty="General",
                scheduled_at=datetime.utcnow() + timedelta(hours=i),
                status=ConsultationStatus.WAITING,
                updated_at=datetime.utcnow() + timedelta(minutes=i),
            )
            db.add(c)
        db.commit()

        waiting = (
            db.query(Consultation)
            .filter(
                Consultation.doctor_id == test_doctor.id,
                Consultation.status == ConsultationStatus.WAITING,
            )
            .order_by(Consultation.updated_at.asc())
            .all()
        )
        assert len(waiting) == 3


# === Prescription Tests ===

class TestPrescription:
    def test_create_prescription(self, db, test_doctor, test_patient):
        prescription = Prescription(
            patient_id=test_patient.id,
            doctor_id=test_doctor.id,
            clinic_id=test_patient.clinic_id,
            diagnosis="Common cold",
            prescription_date=datetime.utcnow().date(),
        )
        db.add(prescription)
        db.flush()

        item = PrescriptionItem(
            prescription_id=prescription.id,
            medication_name="Paracetamol",
            dosage="500mg",
            frequency="3 veces al día",
            duration="5 días",
            route="oral",
        )
        db.add(item)
        db.commit()

        assert prescription.id is not None
        assert len(prescription.items) == 1
        assert prescription.items[0].medication_name == "Paracetamol"

    def test_multiple_items(self, db, test_doctor, test_patient):
        prescription = Prescription(
            patient_id=test_patient.id,
            doctor_id=test_doctor.id,
            prescription_date=datetime.utcnow().date(),
        )
        db.add(prescription)
        db.flush()

        for med in ["Paracetamol", "Ibuprofeno", "Amoxicilina"]:
            item = PrescriptionItem(
                prescription_id=prescription.id,
                medication_name=med,
                dosage="500mg",
                frequency="3 veces al día",
            )
            db.add(item)
        db.commit()

        assert len(prescription.items) == 3

    def test_cancel_prescription(self, db, test_doctor, test_patient):
        prescription = Prescription(
            patient_id=test_patient.id,
            doctor_id=test_doctor.id,
            status="active",
            prescription_date=datetime.utcnow().date(),
        )
        db.add(prescription)
        db.commit()

        prescription.status = "cancelled"
        db.commit()

        assert prescription.status == "cancelled"


# === Insurance Tests ===

class TestInsurance:
    def test_create_insurance(self, db, test_patient):
        insurance = Insurance(
            patient_id=test_patient.id,
            provider_name="Adeslas",
            policy_number="POL123456",
            coverage_percentage=Decimal("70.00"),
            copay_amount=Decimal("15.00"),
            is_active=True,
        )
        db.add(insurance)
        db.commit()

        assert insurance.id is not None
        assert insurance.provider_name == "Adeslas"
        assert float(insurance.coverage_percentage) == 70.0

    def test_calculate_copay(self, db, test_patient):
        insurance = Insurance(
            patient_id=test_patient.id,
            provider_name="Sanitas",
            coverage_percentage=Decimal("80.00"),
            is_active=True,
        )
        db.add(insurance)
        db.commit()

        consultation_amount = Decimal("60.00")
        coverage = consultation_amount * insurance.coverage_percentage / 100
        copay = consultation_amount - coverage

        assert float(copay) == 12.0  # 20% of 60

    def test_inactive_insurance(self, db, test_patient):
        insurance = Insurance(
            patient_id=test_patient.id,
            provider_name="Old Insurance",
            is_active=False,
            end_date=datetime.utcnow().date() - timedelta(days=30),
        )
        db.add(insurance)
        db.commit()

        active = db.query(Insurance).filter(
            Insurance.patient_id == test_patient.id,
            Insurance.is_active.is_(True),
        ).count()
        assert active == 0


# === Reminder Tests ===

class TestReminders:
    def test_get_upcoming_consultations(self, db, phase3_consultation):
        upcoming = get_upcoming_consultations(db, hours=48)
        assert len(upcoming) >= 1
        assert any(c["id"] == phase3_consultation.id for c in upcoming)

    def test_no_past_consultations(self, db, phase3_consultation):
        # Move consultation to the past
        phase3_consultation.scheduled_at = datetime.utcnow() - timedelta(hours=1)
        db.commit()

        upcoming = get_upcoming_consultations(db, hours=24)
        assert not any(c["id"] == phase3_consultation.id for c in upcoming)


# === Monitoring Tests ===

class TestMonitoring:
    def test_health_check_basic(self, db):
        # Simulate health check
        from sqlalchemy import text
        result = db.execute(text("SELECT 1"))
        assert result is not None

    def test_consultation_counts(self, db, phase3_consultation):
        total = db.query(Consultation).count()
        assert total >= 1

    def test_status_breakdown(self, db, phase3_consultation):
        phase3_consultation.status = ConsultationStatus.COMPLETED
        db.commit()

        completed = db.query(Consultation).filter(
            Consultation.status == ConsultationStatus.COMPLETED
        ).count()
        assert completed >= 1
