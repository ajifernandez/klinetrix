import os
from uuid import uuid4

import pytest
import stripe

from app.services.gateway import StripeGateway


pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    not os.getenv("STRIPE_SECRET_KEY"),
    reason="Stripe sandbox secret key is not configured",
)
def test_stripe_sandbox_payment_through_gateway():
    api_key = os.getenv("STRIPE_SECRET_KEY", "")
    if not api_key.startswith("sk_test_") or "placeholder" in api_key.lower():
        pytest.fail("This integration test requires a Stripe test-mode secret key.")

    gateway = StripeGateway(api_key)
    customer_id = gateway.ensure_customer(
        None,
        name="Klinetrix integration test",
        email="stripe-sandbox@example.test",
        clinic_id=0,
    )

    try:
        payment_method = stripe.PaymentMethod.create(
            type="card",
            card={"token": "tok_visa"},
        )
        stripe.PaymentMethod.attach(payment_method.id, customer=customer_id)
        result = gateway.charge(
            customer_id=customer_id,
            payment_method_id=payment_method.id,
            amount=1.00,
            currency="eur",
            description="Klinetrix Stripe sandbox integration test",
            idempotency_key=f"klinetrix-integration-{uuid4().hex}",
            metadata={"test": "stripe-sandbox-integration"},
        )
    finally:
        stripe.Customer.delete(customer_id)

    assert result.success, result.status
    assert result.gateway_id
    payment_intent = stripe.PaymentIntent.retrieve(result.gateway_id)
    assert payment_intent.status == "succeeded"
    assert payment_intent.livemode is False