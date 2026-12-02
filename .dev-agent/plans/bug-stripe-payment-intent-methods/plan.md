# Bug: SaaS PaymentIntent rejects Dashboard redirect methods

**Status**: IN PROGRESS
**Started**: 2026-12-02
**Last updated**: 2026-12-02
**Branch**: chore/telemed-stripe-payment-intent-20261202-1520

## Symptom
Stripe rejects an off-session SaaS PaymentIntent confirmation because Dashboard-enabled payment methods may redirect and the request has no `return_url`.

## Root Cause
`StripeGateway.charge()` confirms a PaymentIntent server-side without `automatic_payment_methods.allow_redirects=never` or a return URL, so the current Stripe API refuses the request before charging.

## Affected Files
- `backend/app/services/gateway.py`: configure the SaaS PaymentIntent for non-redirect methods and supply the platform subscription return URL.
- `backend/tests/test_stripe_checkout_api_version.py`: assert the exact Stripe request fields with a fake SDK client.

## Fix Plan
- [x] Step 1: add a failing regression test and confirm it fails before the fix.
- [x] Step 2: add `automatic_payment_methods` with redirects disabled and a configured `return_url`.
- [x] Step 3: Stripe/billing focused tests passed (32/32), new test flake8 and `git diff --check` passed; full suite timed out at 59% after 20 minutes without reported failures.
- [ ] Step 4: commit, push, and open a PR against `main`.
- [ ] Step 5: after merge, repeat one `sk_test` SaaS charge and refund using only Stripe test tokens; verify webhook delivery.

## Regression Test
- File: `backend/tests/test_stripe_checkout_api_version.py`
- Name: `test_saas_charge_uses_redirect_free_payment_methods_and_return_url`

## Notes / Dead Ends
- Stripe's official guide says server-side confirmation requires `return_url`, unless `automatic_payment_methods.allow_redirects=never` disables redirect-based methods.
- Request `req_W9Nb74JHrG2rdu` failed before charge; no PaymentIntent was created by this failed attempt.
- Tests must use tokenized test sources such as `tok_visa`; never submit a full card number or CVC to the backend/API.
- Full suite timeout: collected 488 tests and reached 59%; this is incomplete validation, not a pass.