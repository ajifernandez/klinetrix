"""Card gateway for platform->clinic billing (Stripe). Card-only, like Plytix with gateway=stripe.

* Card is saved through Stripe Checkout in `setup` mode (hosted page, no card data touches us).
* Invoices are charged off-session against the saved card; Stripe's answer is what marks them paid.
* FakeGateway is used when STRIPE_SECRET_KEY is not configured (dev/tests).
"""
import os
from dataclasses import dataclass

from app.core.config import get_settings


@dataclass
class ChargeResult:
    success: bool
    gateway_id: str | None = None
    status: str = ""
    card_last4: str | None = None


@dataclass
class CardInfo:
    payment_method_id: str
    brand: str | None
    last4: str | None
    exp: str | None


class StripeGateway:
    def __init__(self, api_key: str):
        import stripe

        self.stripe = stripe
        self.stripe.api_key = api_key

    def ensure_customer(self, existing_id: str | None, *, name: str, email: str | None, clinic_id: int) -> str:
        if existing_id:
            return existing_id
        c = self.stripe.Customer.create(name=name, email=email or None, metadata={"clinic_id": str(clinic_id)})
        return c.id

    def create_setup_session(self, customer_id: str, success_url: str, cancel_url: str) -> tuple[str, str]:
        s = self.stripe.checkout.Session.create(
            mode="setup",
            customer=customer_id,
            allowed_payment_method_types=["card"],
            success_url=success_url, cancel_url=cancel_url,
        )
        return s.id, s.url

    def card_from_session(self, session_id: str) -> CardInfo:
        s = self.stripe.checkout.Session.retrieve(session_id, expand=["setup_intent.payment_method"])
        pm = s.setup_intent.payment_method
        c = pm.card
        return CardInfo(pm.id, c.brand, c.last4, f"{c.exp_month:02d}/{str(c.exp_year)[-2:]}")

    def charge(self, *, customer_id: str, payment_method_id: str, amount: float, currency: str,
               description: str, idempotency_key: str, metadata: dict) -> ChargeResult:
        try:
            return_url = (
                f"{get_settings().PUBLIC_APP_URL.rstrip('/')}/admin/subscription"
            )
            pi = self.stripe.PaymentIntent.create(
                amount=int(round(amount * 100)),
                currency=currency.lower(),
                customer=customer_id,
                payment_method=payment_method_id,
                off_session=True,
                confirm=True,
                automatic_payment_methods={
                    "enabled": True,
                    "allow_redirects": "never",
                },
                return_url=return_url,
                description=description,
                metadata=metadata,
                idempotency_key=idempotency_key,
            )
        except self.stripe.error.CardError as e:
            payment_intent = e.error.payment_intent if e.error else None
            pi_id = (
                payment_intent.get("id")
                if isinstance(payment_intent, dict)
                else getattr(payment_intent, "id", None)
            )
            return ChargeResult(False, pi_id, e.user_message or str(e))
        except self.stripe.error.StripeError as e:
            return ChargeResult(False, None, f"Stripe error: {e}")
        ok = pi.status == "succeeded"
        return ChargeResult(ok, pi.id, pi.status)

    def refund(self, gateway_id: str, amount: float) -> bool:
        try:
            self.stripe.Refund.create(payment_intent=gateway_id, amount=int(round(amount * 100)))
            return True
        except self.stripe.error.StripeError:
            return False

    def create_payment_link(
        self,
        *,
        amount: float,
        currency: str,
        description: str,
        customer_email: str | None,
        metadata: dict,
    ) -> str:
        """Create a Stripe Payment Link and return the URL.

        The link allows a patient to pay without a platform account.
        On success the webhook marks the payment COMPLETED.
        """
        pl = self.stripe.PaymentLink.create(
            line_items=[
                {
                    "price_data": {
                        "currency": currency.lower(),
                        "product_data": {"name": description},
                        "unit_amount": int(round(amount * 100)),
                    },
                    "quantity": 1,
                }
            ],
            metadata=metadata,
            customer_email=customer_email,
        )
        return pl.short_url or (pl.url or "")


class FakeGateway:
    """Deterministic stand-in: cards ending 0002 are declined, everything else succeeds."""

    def ensure_customer(self, existing_id, *, name, email, clinic_id):
        return existing_id or f"cus_fake_{clinic_id}"

    def create_setup_session(self, customer_id, success_url, cancel_url):
        return "cs_fake", success_url.replace("{CHECKOUT_SESSION_ID}", "cs_fake")

    def card_from_session(self, session_id):
        return CardInfo("pm_fake_4242", "visa", "4242", "12/30")

    def charge(self, *, customer_id, payment_method_id, amount, currency, description, idempotency_key, metadata):
        if payment_method_id.endswith("0002"):
            return ChargeResult(False, "pi_fake_declined", "Your card was declined.", "0002")
        return ChargeResult(True, f"pi_fake_{idempotency_key}", "succeeded", payment_method_id[-4:])

    def refund(self, gateway_id, amount):
        return True

    def create_payment_link(self, *, amount, currency, description, customer_email, metadata):
        return f"https://fake.stripe.payment/link_{metadata.get('consultation_id', 'unknown')}"


_override = None


def set_gateway(gw) -> None:  # tests
    global _override
    _override = gw


def is_live() -> bool:
    """True when real Stripe keys are configured (otherwise cards are simulated and nothing is charged)."""
    key = os.getenv("STRIPE_SECRET_KEY", "")
    payments_enabled = os.getenv("PAYMENTS_ENABLED", "1") == "1"
    return payments_enabled and _override is None and key.startswith(("sk_live_", "sk_test_")) and "placeholder" not in key.lower()


def get_gateway():
    if _override is not None:
        return _override
    if os.getenv("PAYMENTS_ENABLED", "1") != "1":
        return FakeGateway()
    key = os.getenv("STRIPE_SECRET_KEY", "")
    if key.startswith(("sk_live_", "sk_test_")) and "placeholder" not in key.lower():
        return StripeGateway(key)
    return FakeGateway()
