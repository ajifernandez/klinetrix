"""Regression tests for clinic collections, settlements, and cash reconciliation."""
import secrets
from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy.orm import object_session

from app.core.security import create_access_token
from app.models.clinic import Clinic
from app.models.clinic_ops import InsuranceCollection, InsuranceProvider, PatientInvoice
from app.models.consultation import Consultation, Payment
from app.models.documents import SelfInvoice
from app.models.user import Patient, User
from app.services.workstation_sessions import reserve_workstation_session


def headers(user):
    claims = {"sub": str(user.id)}
    db = object_session(user)
    workstation = reserve_workstation_session(db, user, secrets.token_hex(16))
    db.commit()
    claims["workstation_session"] = workstation.session_key
    return {"Authorization": f"Bearer {create_access_token(claims)}"}


@pytest.fixture
def finance_world(db_session):
    db = db_session
    clinic = Clinic(name="Finanzas", slug="finanzas", status="active", billable_workstations=1000)
    db.add(clinic)
    db.flush()
    owner = User(
        email="finanzas-owner@test.es", full_name="Propietaria", hashed_password="x",
        role="owner", clinic_id=clinic.id, is_active=True, is_first_login=False,
    )
    doctor = User(
        email="finanzas-doctor@test.es", full_name="Doctora", hashed_password="x",
        role="specialist", clinic_id=clinic.id, is_active=True, is_first_login=False,
        is_medical_professional=True, commission_pct=Decimal("50"),
    )
    patient = Patient(full_name="Paciente", email="paciente-finanzas@test.es", clinic_id=clinic.id)
    insurer = InsuranceProvider(clinic_id=clinic.id, name="Aseguradora")
    db.add_all([owner, doctor, patient, insurer])
    db.flush()
    consultation = Consultation(
        patient_id=patient.id, doctor_id=doctor.id, clinic_id=clinic.id, specialty="General",
        scheduled_at=datetime.utcnow(), status="completed", price=Decimal("100"),
    )
    db.add(consultation)
    db.flush()
    invoice = PatientInvoice(
        clinic_id=clinic.id, number="F-2026-0001", issue_date=date.today(), patient_id=patient.id,
        consultation_id=consultation.id, payer_type="insurer", insurer_id=insurer.id,
        subtotal=Decimal("100"), tax_total=Decimal("0"), total=Decimal("100"),
        status="issued", currency="EUR",
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return {
        "db": db, "clinic": clinic, "owner": owner, "doctor": doctor,
        "patient": patient, "insurer": insurer, "consultation": consultation,
        "invoice": invoice,
    }


def test_insurance_collections_reconcile_invoice_and_do_not_double_settle(client, finance_world):
    w = finance_world
    auth = headers(w["owner"])
    db = w["db"]
    # Legacy records may contain both a completed insurance Payment and the real bank collection.
    db.add(Payment(
        consultation_id=w["consultation"].id, clinic_id=w["clinic"].id,
        amount=Decimal("100"), currency="EUR", status="completed", method="insurance",
        completed_at=datetime.utcnow(),
    ))
    db.commit()

    first = client.post("/api/v1/clinic/insurance-collections", headers=auth, json={
        "invoice_id": w["invoice"].id, "consultation_id": w["consultation"].id,
        "insurer_id": w["insurer"].id, "collection_date": date.today().isoformat(), "amount": 60,
    })
    assert first.status_code == 200, first.text
    invoice = client.get(f"/api/v1/clinic/invoices/{w['invoice'].id}", headers=auth).json()
    assert invoice["status"] == "issued"
    assert invoice["collected_amount"] == 60
    assert invoice["balance_due"] == 40
    doctor_summary = client.get("/api/v1/financial/summary", headers=headers(w["doctor"])).json()
    assert doctor_summary["total_revenue"] == 60
    assert doctor_summary["pending_revenue"] == 40
    assert doctor_summary["completed_consultations"] == 1
    assert doctor_summary["pending_consultations"] == 1

    second = client.post("/api/v1/clinic/insurance-collections", headers=auth, json={
        "invoice_id": w["invoice"].id, "consultation_id": w["consultation"].id,
        "insurer_id": w["insurer"].id, "collection_date": date.today().isoformat(), "amount": 40,
    })
    assert second.status_code == 200, second.text
    invoice = client.get(f"/api/v1/clinic/invoices/{w['invoice'].id}", headers=auth).json()
    assert invoice["status"] == "paid"
    assert invoice["collected_amount"] == 100
    assert invoice["balance_due"] == 0
    doctor_summary = client.get("/api/v1/financial/summary", headers=headers(w["doctor"])).json()
    assert doctor_summary["total_revenue"] == 100
    assert doctor_summary["pending_revenue"] == 0
    assert doctor_summary["completed_consultations"] == 1
    assert doctor_summary["pending_consultations"] == 0

    month = date.today().strftime("%Y-%m")
    settlement = client.get(f"/api/v1/clinic/settlements?month={month}", headers=auth).json()
    row = next(r for r in settlement["rows"] if r["doctor_id"] == w["doctor"].id)
    assert row["collected"] == 100
    assert row["doctor_share"] == 50


def test_insurer_invoice_cannot_be_marked_paid_without_a_collection(client, finance_world):
    w = finance_world
    response = client.post(
        f"/api/v1/clinic/invoices/{w['invoice'].id}/pay", headers=headers(w["owner"]), json={"method": "transfer"}
    )
    assert response.status_code == 400


def test_ambiguous_legacy_insurance_receipts_are_not_assigned_automatically(client, finance_world):
    w = finance_world
    second_invoice = PatientInvoice(
        clinic_id=w["clinic"].id, number="F-2026-0002", issue_date=date.today(),
        patient_id=w["patient"].id, consultation_id=w["consultation"].id,
        payer_type="insurer", insurer_id=w["insurer"].id, subtotal=Decimal("100"),
        tax_total=Decimal("0"), total=Decimal("100"), status="issued", currency="EUR",
    )
    w["db"].add_all([
        second_invoice,
        InsuranceCollection(
            clinic_id=w["clinic"].id, consultation_id=w["consultation"].id,
            insurer_id=w["insurer"].id, collection_date=date.today(), amount=Decimal("20"),
        ),
    ])
    w["db"].commit()
    response = client.post("/api/v1/clinic/insurance-collections", headers=headers(w["owner"]), json={
        "invoice_id": w["invoice"].id, "consultation_id": w["consultation"].id,
        "insurer_id": w["insurer"].id, "collection_date": date.today().isoformat(), "amount": 10,
    })
    assert response.status_code == 409


def test_insurance_cannot_be_registered_as_a_direct_payment(client, finance_world):
    w = finance_world
    response = client.post(
        f"/api/v1/payments/consultations/{w['consultation'].id}/register-payment",
        headers=headers(w["owner"]), json={"method": "insurance", "invoice_id": w["invoice"].id, "amount": 100},
    )
    assert response.status_code == 400


def test_direct_payment_updates_an_existing_patient_invoice(client, finance_world):
    w = finance_world
    w["invoice"].payer_type = "patient"
    w["invoice"].insurer_id = None
    w["db"].commit()
    response = client.post(
        f"/api/v1/payments/consultations/{w['consultation'].id}/register-payment",
        headers=headers(w["owner"]), json={
            "method": "card", "invoice_id": w["invoice"].id, "amount": 100, "reference": "POS-123",
        },
    )
    assert response.status_code == 200, response.text
    invoice = client.get(f"/api/v1/clinic/invoices/{w['invoice'].id}", headers=headers(w["owner"])).json()
    assert invoice["status"] == "paid"
    assert invoice["payment_method"] == "card"
    assert invoice["payment_reference"] == "POS-123"


def test_direct_full_fee_is_rejected_when_insurer_invoice_is_pending(client, finance_world):
    w = finance_world
    response = client.post(
        f"/api/v1/payments/consultations/{w['consultation'].id}/register-payment",
        headers=headers(w["owner"]), json={
            "method": "cash", "invoice_id": w["invoice"].id, "amount": 100,
        },
    )
    assert response.status_code == 409


def test_cash_register_close_saves_expected_and_counted_balance(client, finance_world):
    w = finance_world
    db = w["db"]
    now = datetime.utcnow()
    db.add(Payment(
        consultation_id=w["consultation"].id, clinic_id=w["clinic"].id,
        amount=Decimal("40"), currency="EUR", status="completed", method="cash", completed_at=now,
    ))
    db.commit()
    response = client.post("/api/v1/clinic/cash-register/close", headers=headers(w["owner"]), json={
        "business_date": now.date().isoformat(), "opening_balance": 50,
        "withdrawals": 10, "counted_balance": 75, "notes": "Cierre de prueba",
    })
    assert response.status_code == 201, response.text
    close = response.json()
    assert close["cash_received"] == 40
    assert close["expected_balance"] == 80
    assert close["difference"] == -5


def test_doctor_payment_records_transfer_reference(client, finance_world):
    w = finance_world
    invoice = SelfInvoice(
        clinic_id=w["clinic"].id, doctor_id=w["doctor"].id, number="AF-2026-0001",
        month=date.today().strftime("%Y-%m"), issue_date=date.today(), concept="Servicios médicos",
        base=Decimal("50"), vat_pct=Decimal("0"), vat_total=Decimal("0"),
        irpf_pct=Decimal("0"), irpf_total=Decimal("0"), total=Decimal("50"), consultations=1,
        status="issued",
    )
    w["db"].add(invoice)
    w["db"].commit()
    response = client.post(
        f"/api/v1/clinic/self-invoices/{invoice.id}/pay", headers=headers(w["owner"]),
        json={"method": "transfer", "reference": "TR-12345"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["payment_method"] == "transfer"
    assert response.json()["payment_reference"] == "TR-12345"