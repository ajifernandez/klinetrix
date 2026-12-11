"""Tests for billing API endpoints (superadmin operations)."""
from datetime import datetime

from app.models.clinic import Clinic
from app.models.plan import Plan
from app.models.saas import ClinicBilling
from app.models.user import User


class TestListPlans:
    def test_list_plans_empty(self, client, superadmin_auth_headers):
        resp = client.get("/api/v1/billing/plans", headers=superadmin_auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_plans_returns_active(self, client, superadmin_auth_headers, db_session):
        p = Plan(name="Starter", monthly_price=29.99, currency="EUR", doctors_limit=3, rooms_limit=1, is_active=True)
        db_session.add(p)
        db_session.commit()

        resp = client.get("/api/v1/billing/plans", headers=superadmin_auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["name"] == "Starter"

    def test_list_plans_forbidden(self, client, auth_headers):
        """Non-superadmin cannot list plans."""
        resp = client.get("/api/v1/billing/plans", headers=auth_headers)
        assert resp.status_code == 403


class TestPublicPlanCatalog:
    def test_public_catalog_returns_active_plan_pricing_without_auth(self, client, db_session):
        db_session.add_all([
            Plan(
                name="Starter",
                description="Plan de entrada",
                monthly_price=29,
                currency="EUR",
                doctors_limit=2,
                included_workstations=1,
                included_users=2,
                excess_user_price=5,
                excess_doctor_price=8,
                excess_workstation_price=15,
                consultations_limit=0,
                storage_limit_gb=10,
                is_active=True,
            ),
            Plan(name="Oculto", monthly_price=1, is_active=False),
        ])
        db_session.commit()

        response = client.get("/api/v1/billing/catalog/plans")

        assert response.status_code == 200
        assert response.json() == [{
            "name": "Starter",
            "description": "Plan de entrada",
            "monthly_price": 29,
            "currency": "EUR",
            "doctors_limit": 2,
            "included_workstations": 1,
            "included_users": 2,
            "excess_user_price": 5,
            "excess_doctor_price": 8,
            "excess_workstation_price": 15,
            "consultations_limit": 0,
            "storage_limit_gb": 10,
            "is_free": False,
        }]


class TestCreatePlan:
    def test_create_plan_success(self, client, superadmin_auth_headers):
        payload = {
            "name": "Pro Plan",
            "monthly_price": 99.99,
            "currency": "EUR",
            "doctors_limit": 10,
            "rooms_limit": 5,
        }
        resp = client.post("/api/v1/billing/plans", headers=superadmin_auth_headers, json=payload)
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Pro Plan"
        assert data["id"] is not None

    def test_create_plan_forbidden(self, client, auth_headers):
        resp = client.post("/api/v1/billing/plans", headers=auth_headers, json={"name": "X"})
        assert resp.status_code == 403


class TestListClinics:
    def test_list_clinics_empty(self, client, superadmin_auth_headers):
        resp = client.get("/api/v1/billing/clinics", headers=superadmin_auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_clinics_forbidden(self, client, auth_headers):
        resp = client.get("/api/v1/billing/clinics", headers=auth_headers)
        assert resp.status_code == 403


class TestGetClinicDetail:
    def test_get_clinic_detail_not_found(self, client, superadmin_auth_headers):
        resp = client.get("/api/v1/billing/clinics/99999", headers=superadmin_auth_headers)
        assert resp.status_code == 404

    def test_get_clinic_detail_includes_owner_and_lifecycle_dates(
        self, client, superadmin_auth_headers, db_session, test_clinic
    ):
        owner = User(
            email="owner@test.com",
            full_name="Clinic Owner",
            hashed_password="hashed-test-password",
            is_active=True,
            role="owner",
            is_first_login=False,
            clinic_id=test_clinic.id,
        )
        db_session.add(owner)
        db_session.commit()
        db_session.refresh(test_clinic)

        response = client.get(
            f"/api/v1/billing/clinics/{test_clinic.id}",
            headers=superadmin_auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["owner_name"] == "Clinic Owner"
        assert data["owner_email"] == "owner@test.com"
        assert data["created_at"] is not None
        assert data["updated_at"] is not None


class TestSuspendClinic:
    def test_suspend_clinic_success(self, client, superadmin_auth_headers, db_session):
        c = Clinic(name="Test Clinic", status="active")
        db_session.add(c)
        db_session.commit()
        db_session.refresh(c)

        resp = client.post(
            f"/api/v1/billing/clinics/{c.id}/suspend",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200
        db_session.refresh(c)
        assert c.status == "suspended"

    def test_suspend_clinic_not_found(self, client, superadmin_auth_headers):
        resp = client.post("/api/v1/billing/clinics/99999/suspend", headers=superadmin_auth_headers)
        assert resp.status_code == 404

    def test_suspend_clinic_forbidden(self, client, auth_headers, db_session):
        c = Clinic(name="Test Clinic", status="active")
        db_session.add(c)
        db_session.commit()
        db_session.refresh(c)

        resp = client.post(f"/api/v1/billing/clinics/{c.id}/suspend", headers=auth_headers)
        assert resp.status_code == 403


class TestReactivateClinic:
    def test_reactivate_clinic_success(self, client, superadmin_auth_headers, db_session):
        c = Clinic(name="Suspended Clinic", status="suspended", suspended_at=datetime.utcnow())
        db_session.add(c)
        db_session.commit()
        db_session.refresh(c)

        resp = client.post(
            f"/api/v1/billing/clinics/{c.id}/reactivate",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200
        db_session.refresh(c)
        assert c.status == "active"


class TestAssignPlan:
    def test_assign_free_plan(self, client, superadmin_auth_headers, db_session):
        plan = Plan(name="Free", monthly_price=0, currency="EUR", doctors_limit=1, rooms_limit=1, is_active=True, is_free=True)
        clinic = Clinic(name="Test Clinic", status="active")
        db_session.add_all([plan, clinic])
        db_session.commit()
        db_session.refresh(plan)
        db_session.refresh(clinic)

        resp = client.post(
            f"/api/v1/billing/clinics/{clinic.id}/assign-plan?plan_id={plan.id}",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200

    def test_assign_paid_plan_without_fiscal_data(self, client, superadmin_auth_headers, db_session):
        plan = Plan(name="Paid", monthly_price=49.99, currency="EUR", doctors_limit=5, rooms_limit=3, is_active=True)
        clinic = Clinic(name="Test Clinic", status="active")
        db_session.add_all([plan, clinic])
        db_session.commit()
        db_session.refresh(plan)
        db_session.refresh(clinic)

        resp = client.post(
            f"/api/v1/billing/clinics/{clinic.id}/assign-plan?plan_id={plan.id}",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 422

    def test_assign_paid_plan_with_fiscal_data(self, client, superadmin_auth_headers, db_session):
        plan = Plan(name="Paid", monthly_price=49.99, currency="EUR", doctors_limit=5, rooms_limit=3, is_active=True)
        clinic = Clinic(
            name="Test Clinic",
            status="active",
            legal_name="Test SL",
            tax_id="B12345678",
            address="Calle 1",
        )
        db_session.add_all([plan, clinic])
        db_session.commit()
        db_session.refresh(plan)
        db_session.refresh(clinic)
        db_session.add(ClinicBilling(clinic_id=clinic.id, email="facturacion@test.example"))
        db_session.commit()

        resp = client.post(
            f"/api/v1/billing/clinics/{clinic.id}/assign-plan?plan_id={plan.id}",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200

    def test_assign_paid_plan_requires_billing_contact(
        self, client, superadmin_auth_headers, db_session
    ):
        plan = Plan(
            name="Paid", monthly_price=49.99, currency="EUR", doctors_limit=5,
            rooms_limit=3, is_active=True,
        )
        clinic = Clinic(
            name="Test Clinic",
            status="active",
            legal_name="Test SL",
            tax_id="B12345678",
            address="Calle 1",
        )
        db_session.add_all([plan, clinic])
        db_session.commit()
        db_session.refresh(plan)
        db_session.refresh(clinic)

        response = client.post(
            f"/api/v1/billing/clinics/{clinic.id}/assign-plan?plan_id={plan.id}",
            headers=superadmin_auth_headers,
        )

        assert response.status_code == 422
        assert "correo corporativo o email del owner" in response.json()["detail"]


class TestListInvoices:
    def test_list_invoices_empty(self, client, superadmin_auth_headers):
        resp = client.get("/api/v1/billing/invoices", headers=superadmin_auth_headers)
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_invoices_forbidden(self, client, auth_headers):
        resp = client.get("/api/v1/billing/invoices", headers=auth_headers)
        assert resp.status_code == 403


class TestLimitChecks:
    def test_check_consultation_limit(self, client, superadmin_auth_headers, db_session):
        clinic = Clinic(name="Test Clinic", status="active")
        db_session.add(clinic)
        db_session.commit()
        db_session.refresh(clinic)

        resp = client.get(
            f"/api/v1/billing/clinics/{clinic.id}/limits/consultations",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200

    def test_check_doctor_limit(self, client, superadmin_auth_headers, db_session):
        clinic = Clinic(name="Test Clinic", status="active")
        db_session.add(clinic)
        db_session.commit()
        db_session.refresh(clinic)

        resp = client.get(
            f"/api/v1/billing/clinics/{clinic.id}/limits/doctors",
            headers=superadmin_auth_headers,
        )
        assert resp.status_code == 200


class TestMyPlan:
    def test_my_plan_no_clinic(self, client, auth_headers):
        """User without clinic gets 404."""
        resp = client.get("/api/v1/billing/my-plan", headers=auth_headers)
        assert resp.status_code == 404
