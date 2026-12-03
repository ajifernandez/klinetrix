# Bug: Stripe decline handler crashes on SDK PaymentIntent object

**Status**: DONE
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
- [x] Step 2: read the ID safely from the SDK object while preserving dictionary compatibility.
- [x] Step 3: payment/billing focused tests passed (33/33); the decline regression, flake8 on the test file, and `git diff --check` passed.
- [x] Step 4: commit, push, and open PR #89 against `main`.
- [x] Step 5: after merge, repeat the declined test using `pm_card_chargeCustomerFail` and verify invoice attempt state.

## Regression Test
- File: `backend/tests/test_stripe_checkout_api_version.py`
- Name: `test_saas_charge_handles_stripe_sdk_payment_intent_in_card_error`

## Notes / Dead Ends
- The regression uses an SDK-shaped `CardError` stub; no live Stripe API request was made for this case.
- No customer, PaymentIntent, or charge was created by this regression; no PAN or CVC was sent.
- The first full run of the focused files reported 32 passing tests and one fake-fixture mismatch (`user_message`); the fixture was aligned with Stripe's CardError, then 33/33 passed.
- Final focused rerun: `test_stripe_checkout_api_version.py` and `test_billing.py` passed 26/26; PR #89 CI passed backend, typecheck, Cypress and Gitleaks. Fix commit: `78726de`.
- After merge, deployed version `dev-005f69a714d0` processed two declined test PaymentIntents and persisted two failed attempts; both failure webhooks were acknowledged. The temporary tenant and billing records were removed.