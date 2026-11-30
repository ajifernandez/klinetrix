import httpx
import pytest

from app.services.email import EmailService


def test_postmark_email_uses_sync_api_and_includes_attachment(monkeypatch):
    captured = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"ErrorCode": 0, "MessageID": "postmark-message-id"}

    def fake_post(url, *, json, headers, timeout):
        captured.update(url=url, payload=json, headers=headers, timeout=timeout)
        return Response()

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setenv("FROM_NAME", "Telemed Beta")
    service = EmailService()
    service.postmark_server_token = "server-token"

    message_id = service._send_postmark(
        "info@telemed.familia-jimenez.es",
        "Prueba de correo",
        "<p>Mensaje de prueba</p>",
        pdf=b"synthetic-pdf",
        sender_email="facturacion@telemed.familia-jimenez.es",
    )

    assert captured["url"] == "https://api.postmarkapp.com/email"
    assert captured["headers"]["X-Postmark-Server-Token"] == "server-token"
    assert captured["payload"]["From"] == (
        "Telemed Beta <facturacion@telemed.familia-jimenez.es>"
    )
    assert captured["payload"]["To"] == "info@telemed.familia-jimenez.es"
    assert captured["payload"]["HtmlBody"] == "<p>Mensaje de prueba</p>"
    assert captured["payload"]["Attachments"] == [
        {
            "Name": "correo.pdf",
            "Content": "c3ludGhldGljLXBkZg==",
            "ContentType": "application/pdf",
        }
    ]
    assert captured["timeout"] == 15
    assert message_id == "postmark-message-id"


def test_postmark_http_errors_are_not_reported_as_success(monkeypatch):
    request = httpx.Request("POST", "https://api.postmarkapp.com/email")
    response = httpx.Response(401, request=request)

    class ErrorResponse:
        def raise_for_status(self):
            raise httpx.HTTPStatusError(
                "Postmark rejected the request", request=request, response=response
            )

    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: ErrorResponse(),
    )
    service = EmailService()
    service.postmark_server_token = "server-token"

    with pytest.raises(httpx.HTTPStatusError):
        service._send_postmark("recipient@example.test", "Test", "<p>test</p>")


def test_postmark_api_error_code_is_not_reported_as_success(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"ErrorCode": 300, "Message": "Sender signature is not verified"}

    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: Response())
    service = EmailService()
    service.postmark_server_token = "server-token"

    with pytest.raises(RuntimeError, match="Sender signature is not verified"):
        service._send_postmark("recipient@example.test", "Test", "<p>test</p>")