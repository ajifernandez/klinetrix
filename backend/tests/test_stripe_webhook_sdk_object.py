import asyncio
import uuid

from starlette.requests import Request

from app.api import webhooks


def test_stripe_saas_webhook_accepts_sdk_event_object(monkeypatch, db_session):
    event_id = f"evt_{uuid.uuid4().hex}"

    class StripeEventV17:
        def __init__(self, payload):
            self.payload = payload

        def to_dict(self):
            return self.payload

    event = StripeEventV17(
        {
            "id": event_id,
            "object": "event",
            "api_version": "2026-11-18.clover",
            "created": 1,
            "data": {
                "object": {
                    "id": f"pi_{uuid.uuid4().hex}",
                    "object": "payment_intent",
                    "metadata": {},
                }
            },
            "livemode": False,
            "pending_webhooks": 1,
            "type": "payment_intent.succeeded",
        }
    )
    monkeypatch.setenv("PAYMENTS_ENABLED", "1")
    monkeypatch.setattr(
        webhooks, "_verify_stripe_signature", lambda _body, _signature: event
    )

    async def receive():
        return {"type": "http.request", "body": b"{}", "more_body": False}

    request = Request({"type": "http", "headers": []}, receive)

    result = asyncio.run(
        webhooks.stripe_saas_webhook(request, "test-signature", db_session)
    )

    assert result == {"status": "ok", "event": "payment_intent.succeeded"}
