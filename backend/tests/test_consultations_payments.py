"""Integration tests for consultations and payments endpoints."""
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.consultation import Consultation, Payment


class TestConsultations:
    """Tests for consultation CRUD endpoints."""

    def test_list_consultations(
        self,
        client: TestClient,
        doctor_access_token: str,
        test_consultation: Consultation,
    ):
        """Doctor should see their consultations via /me endpoint."""
        response = client.get(
            "/api/v1/consultations/me",
            headers={"Authorization": f"Bearer {doctor_access_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_list_consultations_contains_doctor_data(
        self,
        client: TestClient,
        doctor_access_token: str,
        test_consultation: Consultation,
    ):
        """Consultations list should contain the created consultation."""
        response = client.get(
            "/api/v1/consultations/me",
            headers={"Authorization": f"Bearer {doctor_access_token}"},
        )
        assert response.status_code == 200
        data = response.json()
        ids = [c["id"] for c in data]
        assert test_consultation.id in ids

    def test_create_consultation(
        self,
        client: TestClient,
        doctor_access_token: str,
        test_patient: "Patient",  # noqa: F821
        test_doctor: User,
    ):
        """Doctor should create a new consultation."""
        response = client.post(
            "/api/v1/consultations",
            headers={"Authorization": f"Bearer {doctor_access_token}"},
            json={
                "patient_id": test_patient.id,
                "doctor_id": test_doctor.id,
                "specialty": "Medicina de familia",
                "reason_for_visit": "Consulta de seguimiento",
                "scheduled_at": (datetime.utcnow() + timedelta(hours=2)).isoformat(),
            },
        )
        assert response.status_code in (200, 201)

    def test_unauthorized_access(self, client: TestClient):
        """Unauthenticated user should not access consultations."""
        response = client.get("/api/v1/consultations/me")
        assert response.status_code in (401, 403)


class TestPayments:
    """Tests for payment model and data integrity."""

    def test_payment_amount_positive(self, test_payment: Payment):
        """Payment amount should be positive."""
        assert float(test_payment.amount) > 0

    def test_payment_status_completed(
        self,
        test_payment: Payment,
    ):
        """Completed payment should have correct status."""
        assert test_payment.status == "completed"
        assert float(test_payment.amount) == 50.00
        assert test_payment.currency == "EUR"
