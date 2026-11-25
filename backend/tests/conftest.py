"""Shared test fixtures for the telemed backend."""
import os
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Set required env vars BEFORE importing any app modules
# Only set defaults if not already set (e.g., from .env loaded by uv)
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-testing-only-12345678901234567890")
os.environ["REMINDERS_ENABLED"] = "0"
os.environ["WHATSAPP_QUEUE_ENABLED"] = "0"
if "ENCRYPTION_KEY" not in os.environ:
    from cryptography.fernet import Fernet
    os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode()

# Clear lru_cache so settings picks up the env vars we just set
from app.core import config
config.get_settings.cache_clear()

from app.main import app  # noqa: E402
from app.db.session import Base, get_db  # noqa: E402
from app.models.user import User, Patient  # noqa: E402
from app.models.consultation import Consultation, Payment  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_telemed.db"
# Override DATABASE_URL BEFORE the app engine is created
os.environ["DATABASE_URL"] = SQLALCHEMY_DATABASE_URL

# Clear the lru_cache on _get_engine so it picks up the new DATABASE_URL
from app.db import session as db_session_module
db_session_module._get_engine.cache_clear()

# Now re-create the engine and session for tests
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Also update SessionLocal used by the app
db_session_module.SessionLocal = TestingSessionLocal


from typing import Generator

def override_get_db() -> Generator:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_tables():
    """Create all tables before each test and drop them after."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db_session() -> Session:
    """Provide a transactional database session."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client() -> TestClient:
    """Provide a test client."""
    return TestClient(app)


@pytest.fixture()
def test_doctor(db_session: Session) -> User:
    """Create a test doctor user."""
    doctor = User(
        email="doctor@test.com",
        full_name="Doctor Test",
        hashed_password=get_password_hash("password123"),
        is_active=True,
        is_medical_professional=True,
        role="specialist",
        specialty="Medicina de familia",
        is_first_login=False,
    )
    db_session.add(doctor)
    db_session.commit()
    db_session.refresh(doctor)
    return doctor


@pytest.fixture()
def test_admin(db_session: Session) -> User:
    """Create a test IT admin user."""
    admin = User(
        email="admin@test.com",
        full_name="Admin Test",
        hashed_password=get_password_hash("adminpass123"),
        is_active=True,
        is_superuser=True,
        role="it_admin",
        is_first_login=False,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


@pytest.fixture()
def test_patient(db_session: Session) -> Patient:
    """Create a test patient."""
    patient = Patient(
        full_name="Paciente Test",
        email="paciente@test.com",
        phone="612345678",
    )
    db_session.add(patient)
    db_session.commit()
    db_session.refresh(patient)
    return patient


@pytest.fixture()
def test_consultation(db_session: Session, test_doctor: User, test_patient: Patient) -> Consultation:
    """Create a test consultation."""
    consultation = Consultation(
        patient_id=test_patient.id,
        doctor_id=test_doctor.id,
        specialty="Medicina de familia",
        reason_for_visit="Consulta general",
        scheduled_at=datetime.utcnow(),
        status="confirmed",
    )
    db_session.add(consultation)
    db_session.commit()
    db_session.refresh(consultation)
    return consultation


@pytest.fixture()
def test_payment(db_session: Session, test_consultation: Consultation) -> Payment:
    """Create a test payment."""
    payment = Payment(
        consultation_id=test_consultation.id,
        amount=50.00,
        currency="EUR",
        status="completed",
        stripe_payment_intent_id="pi_test123",
        completed_at=datetime.utcnow(),
    )
    db_session.add(payment)
    db_session.commit()
    db_session.refresh(payment)
    return payment


@pytest.fixture()
def doctor_access_token(test_doctor: User) -> str:
    """Generate an access token for the test doctor."""
    from app.core.security import create_access_token
    return create_access_token(data={"sub": str(test_doctor.id)})


@pytest.fixture()
def admin_access_token(test_admin: User) -> str:
    """Generate an access token for the test admin."""
    from app.core.security import create_access_token
    return create_access_token(data={"sub": str(test_admin.id)})


@pytest.fixture()
def auth_headers(doctor_access_token: str) -> dict:
    """Return Authorization headers for the test doctor."""
    return {"Authorization": f"Bearer {doctor_access_token}"}


@pytest.fixture()
def superadmin_auth_headers(admin_access_token: str) -> dict:
    """Return Authorization headers for the test superadmin."""
    return {"Authorization": f"Bearer {admin_access_token}"}
