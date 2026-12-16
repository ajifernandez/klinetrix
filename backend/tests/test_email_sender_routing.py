import json
from datetime import datetime
from decimal import Decimal

import pytest

from app.models.plan import Invoice
from app.models.saas import ClinicBilling
from app.models.user import User
from app.services import postmark
from app.services.email import EmailService, PostmarkEmailError, email_provider_ready
from app.services.saas_billing import (
    get_billing,
    register_invoice,
    resolve_billing_contact,
)
from tests.test_clinic_ops import H, world  # noqa: F401


def test_platform_email_categories_use_separate_senders(monkeypatch):
    info_email = "noreply@klinetrix.es"
    billing_email = "facturacion@klinetrix.es"
    monkeypatch.setenv("PLATFORM_INFO_EMAIL", info_email)
    monkeypatch.setenv("PLATFORM_BILLING_EMAIL", billing_email)

    service = EmailService()
    service.provider = "postmark"
    service.postmark_server_token = "test-token"
    sent = []

    def capture_postmark(to_email, subject, html, pdf=None, sender_email=None, metadata=None):
        sent.append((subject, sender_email))

    monkeypatch.setattr(service, "_send_postmark", capture_postmark)

    service.send_clinic_invitation(
        "doctor@example.test",
        "Clinic",
        "Owner",
        "specialist",
        "https://example.test/invite",
    )
    service.send_invoice_email(
        "billing@example.test", "Clinic", {"invoice_number": "TM-1", "amount": 10}
    )
    service.send_dunning_email(
        "billing@example.test",
        "Clinic",
        {
            "stage": "retry",
            "invoice_number": "TM-1",
            "amount": 10,
            "reason": "declined",
            "attempts": 1,
        },
    )
    service.send_patient_invoice(
        "patient@example.test", "Patient", "Clinic", "P-1", 10, b"pdf"
    )
    service.send_trial_reminder_email("owner@example.test", "Owner", 4, "Clinic")

    assert [sender for _, sender in sent] == [
        info_email,
        billing_email,
        billing_email,
        billing_email,
        info_email,
    ]


def test_info_sender_defaults_to_klinetrix_not_legacy_sendgrid_sender(monkeypatch):
    monkeypatch.delenv("PLATFORM_INFO_EMAIL", raising=False)
    monkeypatch.setenv("SENDGRID_FROM_EMAIL", "facturacion@klinetrix.es")

    assert EmailService().from_email == "noreply@klinetrix.es"


def test_welcome_email_uses_klinetrix_brand(monkeypatch):
    monkeypatch.setenv("FROM_NAME", "Klinetrix")
    service = EmailService()
    service.provider = "postmark"
    service.postmark_server_token = "test-token"
    sent = []
    monkeypatch.setattr(
        service,
        "_send_postmark",
        lambda to_email, subject, html, pdf=None, **kwargs: sent.append((subject, html)),
    )

    service.send_welcome_email("owner@example.test", "Owner", "Clínica")

    assert sent[0][0] == "Bienvenido a Klinetrix"
    assert "Klinetrix" in sent[0][1]


def test_postmark_readiness_uses_platform_senders(monkeypatch):
    monkeypatch.setenv("EMAIL_PROVIDER", "postmark")
    monkeypatch.setenv("POSTMARK_SERVER_TOKEN", "server-token")
    monkeypatch.delenv("SENDGRID_FROM_EMAIL", raising=False)
    monkeypatch.setenv("PLATFORM_INFO_EMAIL", "noreply@klinetrix.es")
    monkeypatch.setenv(
        "PLATFORM_BILLING_EMAIL", "facturacion@klinetrix.es"
    )

    assert email_provider_ready()


def test_postmark_email_error_preserves_provider_code_without_message(monkeypatch):
    class Response:
        status_code = 200

        @staticmethod
        def raise_for_status():
            return None

        @staticmethod
        def json():
            return {"ErrorCode": 406, "Message": "Sensitive provider response text"}

    monkeypatch.setattr("app.services.email.httpx.post", lambda *args, **kwargs: Response())
    service = EmailService()
    service.postmark_server_token = "test-token"

    with pytest.raises(PostmarkEmailError) as error:
        service._send_postmark("doctor@example.test", "Subject", "<p>Body</p>")

    assert error.value.provider_code == 406
    assert str(error.value) == "Postmark rejected the email"


def test_postmark_http_error_preserves_provider_code_and_status(monkeypatch):
    import httpx

    response = httpx.Response(
        422,
        json={"ErrorCode": 406, "Message": "Sensitive provider response text"},
        request=httpx.Request("POST", "https://api.postmarkapp.com/email"),
    )
    monkeypatch.setattr("app.services.email.httpx.post", lambda *args, **kwargs: response)
    service = EmailService()
    service.postmark_server_token = "test-token"

    with pytest.raises(PostmarkEmailError) as error:
        service._send_postmark("doctor@example.test", "Subject", "<p>Body</p>")

    assert error.value.provider_code == 406
    assert error.value.provider_status == 422
    assert str(error.value) == "Postmark rejected the email"


def test_postmark_patient_invoice_uses_billing_sender_and_respects_clinic_override(
    monkeypatch,
):
    billing_sender = "facturacion@klinetrix.es"
    monkeypatch.setenv("PLATFORM_BILLING_EMAIL", billing_sender)
    monkeypatch.setattr(postmark, "GLOBAL_POSTMARK_TOKEN", "server-token")
    sent_payloads = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"MessageID": "test-message"}

    class Client:
        def __init__(self, timeout):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def post(self, url, json, headers):
            sent_payloads.append(json)
            return Response()

    monkeypatch.setattr(postmark.httpx, "Client", Client)
    args = {
        "invoice_id": 1,
        "invoice_number": "P-1",
        "clinic_id": 1,
        "patient_email": "patient@example.test",
        "patient_name": "Patient",
        "total": "10.00",
        "currency": "EUR",
        "pdf_bytes": b"pdf",
    }

    postmark.send_invoice_email(**args)
    postmark.send_invoice_email(**args, from_email="billing@clinic.example")

    assert sent_payloads[0]["From"].endswith(f"<{billing_sender}>")
    assert sent_payloads[1]["From"].endswith("<billing@clinic.example>")


def test_get_billing_uses_clinic_corporate_email_before_owner(db_session, test_clinic):
    test_clinic.email = "contacto@clinic.example"
    owner = User(
        email="owner@clinic.example",
        full_name="Clinic Owner",
        hashed_password="hashed",
        role="owner",
        is_active=True,
        clinic_id=test_clinic.id,
    )
    db_session.add(owner)
    db_session.add(
        ClinicBilling(clinic_id=test_clinic.id, email="billing@clinic.example")
    )
    db_session.commit()

    billing = get_billing(db_session, test_clinic.id)

    assert billing.email == "billing@clinic.example"
    assert resolve_billing_contact(db_session, test_clinic.id, billing) == (
        "billing@clinic.example",
        "corporate",
    )


def test_get_billing_falls_back_to_owner_email(db_session, test_clinic):
    owner = User(
        email="owner@clinic.example",
        full_name="Clinic Owner",
        hashed_password="hashed",
        role="owner",
        is_active=True,
        clinic_id=test_clinic.id,
    )
    db_session.add(owner)
    db_session.commit()

    billing = get_billing(db_session, test_clinic.id)

    assert resolve_billing_contact(db_session, test_clinic.id, billing) == (
        owner.email,
        "owner",
    )


def test_existing_billing_without_email_uses_owner_email(db_session, test_clinic):
    owner = User(
        email="owner@clinic.example",
        full_name="Clinic Owner",
        hashed_password="hashed",
        role="owner",
        is_active=True,
        clinic_id=test_clinic.id,
    )
    billing = ClinicBilling(clinic_id=test_clinic.id, email=None)
    db_session.add_all([owner, billing])
    db_session.commit()

    billing = get_billing(db_session, test_clinic.id)

    assert resolve_billing_contact(db_session, test_clinic.id, billing) == (
        owner.email,
        "owner",
    )


def test_clinic_contact_email_is_not_used_for_saas_billing(db_session, test_clinic):
    test_clinic.email = "general@clinic.example"
    owner = User(
        email="owner@clinic.example",
        full_name="Clinic Owner",
        hashed_password="hashed",
        role="owner",
        is_active=True,
        clinic_id=test_clinic.id,
    )
    db_session.add(owner)
    db_session.commit()

    billing = get_billing(db_session, test_clinic.id)

    assert billing.email is None
    assert resolve_billing_contact(db_session, test_clinic.id, billing) == (
        owner.email,
        "owner",
    )


def test_clinic_billing_contact_can_be_updated(client, world):
    headers = H(world["owner_a"])

    before = client.get("/api/v1/clinic/billing/info", headers=headers)
    assert before.status_code == 200
    assert before.json()["email_source"] == "owner"
    assert before.json()["effective_email"] == world["owner_a"].email

    response = client.put(
        "/api/v1/clinic/billing/info",
        headers=headers,
        json={"email": "billing@clinic.example"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "billing@clinic.example"
    assert response.json()["effective_email"] == "billing@clinic.example"
    assert response.json()["email_source"] == "corporate"


def test_saas_invoice_snapshot_and_email_use_owner_fallback(
    db_session, world, monkeypatch
):
    sent_to = []

    class EmailCapture:
        def send_invoice_email(self, to_email, full_name, invoice_data):
            sent_to.append(to_email)

    monkeypatch.setattr("app.services.email.get_email_service", lambda: EmailCapture())
    invoice = Invoice(
        clinic_id=world["a"].id,
        month="2026-11",
        plan_base_price=Decimal("100"),
        excess_charges=Decimal("0"),
        addons_charges=Decimal("0"),
        total_amount=Decimal("100"),
        status="draft",
        due_date=datetime.utcnow(),
    )
    db_session.add(invoice)
    db_session.commit()

    register_invoice(db_session, invoice)

    assert json.loads(invoice.buyer_info)["email"] == world["owner_a"].email
    assert sent_to == [world["owner_a"].email]
