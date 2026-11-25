"""Tests for SaaS billing, plans, limits, and tenant middleware."""
import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from unittest.mock import patch, MagicMock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.session import Base
from app.models.plan import Plan, ClinicUsage, ClinicLimitOverride, Invoice
from app.models.clinic import Clinic
from app.models.user import User
from app.core.security import get_password_hash
from app.services.limit_checker import (
    check_consultation_limit,
    check_doctor_limit,
    get_warning_level,
    get_effective_limit,
    should_send_alert,
    mark_alert_sent,
)
from app.services.usage_tracker import (
    get_or_create_monthly_usage,
    track_consultation,
    update_active_doctors,
)
from app.services.billing import (
    calculate_monthly_bill,
    generate_invoice,
    check_overdue_invoices,
    mark_invoice_paid,
)


# Test database setup
engine = create_engine("sqlite:///:memory:", echo=False)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_test_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
    """Create tables before each test."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db():
    """Provide a database session."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def test_clinic(db):
    """Create a test clinic."""
    clinic = Clinic(
        name="Test Clinic",
        domain="test.clinic.com",
        status="active",
    )
    db.add(clinic)
    db.commit()
    db.refresh(clinic)
    return clinic


@pytest.fixture
def test_plan(db):
    """Create a test plan."""
    plan = Plan(
        name="Test Plan",
        monthly_price=Decimal("99.00"),
        consultations_limit=50,
        doctors_limit=5,
        rooms_limit=3,
        storage_limit_gb=10,
        excess_consultation_price=Decimal("2.00"),
        excess_doctor_price=Decimal("15.00"),
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


@pytest.fixture
def clinic_with_plan(db, test_clinic, test_plan):
    """Create a clinic with a plan assigned."""
    test_clinic.plan_id = test_plan.id
    db.commit()
    db.refresh(test_clinic)
    return test_clinic


@pytest.fixture
def test_doctor(db, test_clinic):
    """Create a test doctor."""
    doctor = User(
        email="doctor@test.com",
        hashed_password=get_password_hash("password123"),
        is_active=True,
        is_medical_professional=True,
        role="specialist",
        full_name="Test Doctor",
        clinic_id=test_clinic.id,
    )
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    return doctor


# ─── Warning Level Tests ────────────────────────────────────────────────────

class TestWarningLevel:
    def test_green_level(self):
        assert get_warning_level(10, 100) == "green"

    def test_yellow_at_75_percent(self):
        assert get_warning_level(75, 100) == "yellow"

    def test_yellow_at_80_percent(self):
        assert get_warning_level(80, 100) == "yellow"

    def test_red_at_90_percent(self):
        assert get_warning_level(90, 100) == "red"

    def test_red_at_95_percent(self):
        assert get_warning_level(95, 100) == "red"

    def test_red_over_limit(self):
        assert get_warning_level(110, 100) == "red"

    def test_green_when_no_limit(self):
        assert get_warning_level(100, 0) == "green"


# ─── Plan CRUD Tests ────────────────────────────────────────────────────────

class TestPlanCRUD:
    def test_create_plan(self, db):
        plan = Plan(
            name="Starter",
            monthly_price=Decimal("99.00"),
            consultations_limit=50,
            doctors_limit=3,
        )
        db.add(plan)
        db.commit()
        db.refresh(plan)

        assert plan.id is not None
        assert plan.name == "Starter"
        assert plan.consultations_limit == 50

    def test_update_plan(self, db, test_plan):
        test_plan.monthly_price = Decimal("149.00")
        test_plan.consultations_limit = 100
        db.commit()
        db.refresh(test_plan)

        assert test_plan.monthly_price == Decimal("149.00")
        assert test_plan.consultations_limit == 100

    def test_list_plans(self, db):
        for name in ["Starter", "Professional", "Enterprise"]:
            db.add(Plan(name=name, monthly_price=Decimal("99.00")))
        db.commit()

        plans = db.query(Plan).filter(Plan.is_active == True).all()
        assert len(plans) == 3


# ─── Limit Checker Tests ────────────────────────────────────────────────────

class TestLimitChecker:
    def test_consultation_limit_allowed(self, db, clinic_with_plan):
        result = check_consultation_limit(clinic_with_plan.id, db)
        assert result.allowed is True
        assert result.warning_level == "green"

    def test_consultations_are_unlimited(self, db, clinic_with_plan, test_plan):
        # however many consultations a clinic has, creating more is never blocked or warned
        usage = ClinicUsage(
            clinic_id=clinic_with_plan.id,
            month=datetime.utcnow().strftime("%Y-%m"),
            consultations_count=test_plan.consultations_limit * 10,
        )
        db.add(usage)
        db.commit()

        result = check_consultation_limit(clinic_with_plan.id, db)
        assert result.allowed is True
        assert result.warning_level == "green"

    def test_no_plan_allows_by_default(self, db, test_clinic):
        result = check_consultation_limit(test_clinic.id, db)
        assert result.allowed is True

    def test_doctor_limit(self, db, clinic_with_plan, test_plan):
        now = datetime.utcnow()
        month_str = now.strftime("%Y-%m")
        usage = ClinicUsage(
            clinic_id=clinic_with_plan.id,
            month=month_str,
            active_doctors=test_plan.doctors_limit + 1,
        )
        db.add(usage)
        db.commit()

        result = check_doctor_limit(clinic_with_plan.id, db)
        assert result.allowed is True
        assert result.warning_level == "yellow"

    def test_doctor_overage_is_blocked_when_not_billable(self, db, clinic_with_plan, test_plan):
        test_plan.excess_doctor_price = Decimal("0")
        db.commit()
        usage = ClinicUsage(
            clinic_id=clinic_with_plan.id,
            month=datetime.utcnow().strftime("%Y-%m"),
            active_doctors=test_plan.doctors_limit + 1,
        )
        db.add(usage)
        db.commit()

        assert check_doctor_limit(clinic_with_plan.id, db).allowed is False

    def test_override_increases_limit(self, db, clinic_with_plan, test_plan):
        now = datetime.utcnow()
        future = now + timedelta(days=30)
        override = ClinicLimitOverride(
            clinic_id=clinic_with_plan.id,
            override_type="consultations",
            extra_limit=20,
            expires_at=future,
            reason="Test override",
        )
        db.add(override)
        db.commit()

        effective = get_effective_limit(clinic_with_plan, "consultations", db)
        assert effective == test_plan.consultations_limit + 20

    def test_expired_override_not_counted(self, db, clinic_with_plan, test_plan):
        past = datetime.utcnow() - timedelta(days=1)
        override = ClinicLimitOverride(
            clinic_id=clinic_with_plan.id,
            override_type="consultations",
            extra_limit=20,
            expires_at=past,
        )
        db.add(override)
        db.commit()

        effective = get_effective_limit(clinic_with_plan, "consultations", db)
        assert effective == test_plan.consultations_limit


# ─── Usage Tracker Tests ────────────────────────────────────────────────────

class TestUsageTracker:
    def test_track_consultation(self, db, test_clinic):
        track_consultation(test_clinic.id, db)

        usage = get_or_create_monthly_usage(test_clinic.id, db)
        assert usage.consultations_count == 1

    def test_multiple_consultations(self, db, test_clinic):
        for _ in range(5):
            track_consultation(test_clinic.id, db)

        usage = get_or_create_monthly_usage(test_clinic.id, db)
        assert usage.consultations_count == 5

    def test_update_active_doctors(self, db, test_clinic, test_doctor):
        count = update_active_doctors(test_clinic.id, db)
        assert count >= 1


# ─── Billing Service Tests ──────────────────────────────────────────────────

class TestBillingService:
    def test_calculate_bill_no_usage(self, db, clinic_with_plan, test_plan):
        now = datetime.utcnow()
        month_str = now.strftime("%Y-%m")
        bill = calculate_monthly_bill(clinic_with_plan.id, month_str, db)

        assert bill["plan_base_price"] == float(test_plan.monthly_price)
        assert bill["excess_consultations"] == 0
        assert bill["total_amount"] == float(test_plan.monthly_price)

    def test_consultations_never_add_charges(self, db, clinic_with_plan, test_plan):
        month_str = datetime.utcnow().strftime("%Y-%m")
        db.add(ClinicUsage(clinic_id=clinic_with_plan.id, month=month_str, consultations_count=100000, active_doctors=1))
        db.commit()

        bill = calculate_monthly_bill(clinic_with_plan.id, month_str, db)
        assert bill["excess_consultations"] == 0
        assert bill["total_amount"] == float(test_plan.monthly_price)

    def test_generate_invoice(self, db, clinic_with_plan):
        now = datetime.utcnow()
        month_str = now.strftime("%Y-%m")
        invoice = generate_invoice(clinic_with_plan.id, month_str, db)

        assert invoice is not None
        assert invoice.clinic_id == clinic_with_plan.id
        assert invoice.status == "draft"

    def test_invoice_idempotent(self, db, clinic_with_plan):
        now = datetime.utcnow()
        month_str = now.strftime("%Y-%m")
        invoice1 = generate_invoice(clinic_with_plan.id, month_str, db)
        invoice2 = generate_invoice(clinic_with_plan.id, month_str, db)

        assert invoice1.id == invoice2.id

    def test_mark_invoice_paid(self, db, clinic_with_plan):
        now = datetime.utcnow()
        month_str = now.strftime("%Y-%m")
        invoice = generate_invoice(clinic_with_plan.id, month_str, db)

        paid = mark_invoice_paid(invoice.id, db)
        assert paid.status == "paid"
        assert paid.paid_at is not None

    def test_check_overdue_invoices(self, db, clinic_with_plan):
        now = datetime.utcnow()
        past_month = (now - timedelta(days=45)).strftime("%Y-%m")
        invoice = generate_invoice(clinic_with_plan.id, past_month, db)
        invoice.status = "sent"
        invoice.due_date = now - timedelta(days=30)
        db.commit()

        clinic_with_plan.payment_failures = 2
        db.commit()

        suspended = check_overdue_invoices(db, max_failures=3)
        db.refresh(clinic_with_plan)
        db.refresh(invoice)
        assert suspended == []
        assert invoice.status == "overdue"
        assert clinic_with_plan.status == "active"
        assert clinic_with_plan.read_only_until is None


# ─── Alert Tests ────────────────────────────────────────────────────────────

class TestAlerts:
    def test_should_send_alert_first_time(self, db, test_clinic):
        assert should_send_alert(test_clinic.id, "yellow", db) is True

    def test_should_not_send_after_marked(self, db, test_clinic):
        now = datetime.utcnow()
        month_str = now.strftime("%Y-%m")
        usage = ClinicUsage(
            clinic_id=test_clinic.id,
            month=month_str,
        )
        db.add(usage)
        db.commit()

        mark_alert_sent(test_clinic.id, "yellow", db)
        assert should_send_alert(test_clinic.id, "yellow", db) is False
