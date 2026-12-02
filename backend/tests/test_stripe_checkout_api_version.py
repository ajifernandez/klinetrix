import sys
from types import SimpleNamespace

from app.services.gateway import StripeGateway


def test_saas_card_setup_uses_supported_checkout_payment_method_parameter(
    monkeypatch,
):
    calls = {}

    class CheckoutSession:
        @staticmethod
        def create(**kwargs):
            calls.update(kwargs)
            return SimpleNamespace(
                id="cs_test_setup", url="https://checkout.stripe.com/setup"
            )

    stripe_stub = SimpleNamespace(checkout=SimpleNamespace(Session=CheckoutSession))
    monkeypatch.setitem(sys.modules, "stripe", stripe_stub)

    session_id, url = StripeGateway("sk_test_unit").create_setup_session(
        "cus_test",
        "https://telemed.example/success",
        "https://telemed.example/cancel",
    )

    assert session_id == "cs_test_setup"
    assert url == "https://checkout.stripe.com/setup"
    assert calls["allowed_payment_method_types"] == ["card"]
    assert "payment_method_types" not in calls


def test_patient_checkout_uses_supported_checkout_payment_method_parameter(
    client, monkeypatch, auth_headers, test_consultation
):
    from app.api import payments

    calls = {}

    class StripeError(Exception):
        pass

    class CheckoutSession:
        @staticmethod
        def create(**kwargs):
            calls.update(kwargs)
            return SimpleNamespace(
                id="cs_test_patient", url="https://checkout.stripe.com/patient"
            )

    stripe_stub = SimpleNamespace(
        checkout=SimpleNamespace(Session=CheckoutSession),
        error=SimpleNamespace(StripeError=StripeError),
    )
    monkeypatch.setattr(payments, "stripe", stripe_stub)
    monkeypatch.setattr(payments, "_is_frontend_return_url", lambda _url: True)
    monkeypatch.setenv("PAYMENTS_ENABLED", "1")

    response = client.post(
        "/api/v1/payments/checkout-session",
        headers=auth_headers,
        json={
            "consultation_id": test_consultation.id,
            "success_url": "https://telemed.example/success",
            "cancel_url": "https://telemed.example/cancel",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["session_id"] == "cs_test_patient"
    assert calls["allowed_payment_method_types"] == ["card"]
    assert "payment_method_types" not in calls
