# Bug: Stripe decline handler crashes on SDK PaymentIntent object

**Status**: IN PROGRESS
**Started**: 2026-12-02
**Last updated**: 2026-12-02
**Branch**: chore/telemed-stripe-decline-error-20261202194515

## Symptom
An official Stripe test PaymentMethod that declines when charged off-session returns HTTP/application failure instead of a recorded failed invoice attempt.

## Root Cause
`StripeGateway.charge()` assumes `CardError.error.payment_intent` is a dictionary and calls `.get("id")`, but Stripe Python SDK 17 returns a `PaymentIntent` object.

## Affected Files
- `backend/app/services/gateway.py`: extract the PaymentIntent ID from either a dictionary or Stripe SDK resource.
- `backend/tests/test_stripe_checkout_api_version.py`: cover the CardError with an SDK-style PaymentIntent object.

## Fix Plan
- [x] Step 1: add a failing regression test and confirm it fails before the fix.
- [ ] Step 2: read the ID safely from the SDK object while preserving dictionary compatibility.
- [ ] Step 3: run focused payment tests and full backend suite.
- [ ] Step 4: commit, push, and open a PR against `main`.
- [ ] Step 5: after merge, repeat the declined test using `pm_card_chargeCustomerFail` and verify invoice attempt state.

## Regression Test
- File: `backend/tests/test_stripe_checkout_api_version.py`
- Name: `test_saas_charge_handles_stripe_sdk_payment_intent_in_card_error`

## Notes / Dead Ends
- Tested with Stripe's documented `pm_card_chargeCustomerFail` PaymentMethod ID; attachment succeeded, then Stripe declined the off-session PaymentIntent as expected.
- No full card number or CVC was sent. The temporary test customer was deleted; no charge was created.