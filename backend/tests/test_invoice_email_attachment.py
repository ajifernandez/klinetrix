import base64
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from app.services import email, saas_billing, saas_pdf


def test_saas_invoice_notification_passes_generated_pdf(
    monkeypatch, db_session
):
    pdf_bytes = b"%PDF-1.4 synthetic SaaS invoice"
    sent = []
    invoice = SimpleNamespace(
        id=7,
        clinic_id=7,
        name="TM-2026-000007",
        total_amount=Decimal("35.09"),
        billing_date=datetime(2026, 12, 3),
    )
    billing = SimpleNamespace(company_name="Synthetic Clinic SL")

    class EmailCapture:
        def send_invoice_email(self, to_email, full_name, invoice_data):
            sent.append((to_email, full_name, invoice_data))

    monkeypatch.setattr(
        saas_billing, "get_billing", lambda _db, _clinic_id: billing
    )

    def resolve_billing_contact(_db, _clinic_id, _billing):
        return "billing@example.test", "corporate"

    monkeypatch.setattr(
        saas_billing,
        "resolve_billing_contact",
        resolve_billing_contact,
    )
    monkeypatch.setattr(
        saas_pdf,
        "saas_invoice_pdf",
        lambda _invoice, language="es": pdf_bytes,
    )
    monkeypatch.setattr(email, "get_email_service", lambda: EmailCapture())

    saas_billing._notify(db_session, invoice)

    assert len(sent) == 1
    assert sent[0][0:2] == ("billing@example.test", "Synthetic Clinic SL")
    assert sent[0][2]["pdf"] == pdf_bytes


def test_saas_invoice_notification_sends_without_attachment_when_pdf_fails(
    monkeypatch, db_session
):
    sent = []
    invoice = SimpleNamespace(
        id=7,
        clinic_id=7,
        name="TM-2026-000007",
        total_amount=Decimal("35.09"),
        billing_date=datetime(2026, 12, 3),
    )
    billing = SimpleNamespace(company_name="Synthetic Clinic SL")

    class EmailCapture:
        def send_invoice_email(self, to_email, full_name, invoice_data):
            sent.append((to_email, full_name, invoice_data))

    def fail_pdf_render(_invoice, language="es"):
        raise RuntimeError("PDF renderer unavailable")

    monkeypatch.setattr(
        saas_billing, "get_billing", lambda _db, _clinic_id: billing
    )

    def resolve_billing_contact(_db, _clinic_id, _billing):
        return "billing@example.test", "corporate"

    monkeypatch.setattr(
        saas_billing,
        "resolve_billing_contact",
        resolve_billing_contact,
    )
    monkeypatch.setattr(saas_pdf, "saas_invoice_pdf", fail_pdf_render)
    monkeypatch.setattr(email, "get_email_service", lambda: EmailCapture())

    saas_billing._notify(db_session, invoice)

    assert len(sent) == 1
    assert sent[0][2]["pdf"] is None


def test_saas_invoice_email_serializes_pdf_as_postmark_attachment(monkeypatch):
    pdf_bytes = b"%PDF-1.4 synthetic SaaS invoice"
    captured = {}

    class Response:
        status_code = 200

        @staticmethod
        def raise_for_status():
            return None

        @staticmethod
        def json():
            return {"ErrorCode": 0, "MessageID": "postmark-message-id"}

    def postmark_post(_url, *, json, **_kwargs):
        captured.update(json)
        return Response()

    monkeypatch.setattr(email.httpx, "post", postmark_post)
    service = email.EmailService()
    service.provider = "postmark"
    service.postmark_server_token = "test-token"

    service.send_invoice_email(
        "billing@example.test",
        "Synthetic Clinic SL",
        {
            "invoice_number": "TM-2026-000007",
            "amount": 35.09,
            "pdf": pdf_bytes,
        },
    )

    assert captured["HtmlBody"].find("El PDF de la factura está adjunto") >= 0
    assert captured["Attachments"] == [
        {
            "Name": "TM-2026-000007.pdf",
            "Content": base64.b64encode(pdf_bytes).decode(),
            "ContentType": "application/pdf",
        }
    ]


def test_saas_invoice_email_without_pdf_does_not_claim_attachment(monkeypatch):
    captured = {}

    class Response:
        status_code = 200

        @staticmethod
        def raise_for_status():
            return None

        @staticmethod
        def json():
            return {"ErrorCode": 0, "MessageID": "postmark-message-id"}

    def postmark_post(_url, *, json, **_kwargs):
        captured.update(json)
        return Response()

    monkeypatch.setattr(email.httpx, "post", postmark_post)
    service = email.EmailService()
    service.provider = "postmark"
    service.postmark_server_token = "test-token"

    service.send_invoice_email(
        "billing@example.test",
        "Synthetic Clinic SL",
        {"invoice_number": "TM-2026-000007", "amount": 35.09},
    )

    assert "El PDF de la factura está adjunto" not in captured["HtmlBody"]
    assert "descargar la factura" in captured["HtmlBody"]
    assert "Attachments" not in captured
