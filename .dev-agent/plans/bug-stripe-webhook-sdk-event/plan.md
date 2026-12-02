# Bug: Stripe SaaS webhook rejects Stripe SDK Event objects

**Status**: IN PROGRESS
**Started**: 2026-12-02
**Last updated**: 2026-12-02
**Branch**: chore/telemed-stripe-webhook-object

## Symptom
A valid signed Stripe test-mode event reaches the SaaS webhook, but the endpoint returns HTTP 500 while reading the event.

## Root Cause
`stripe.Webhook.construct_event()` returns a Stripe SDK `Event` object that has no dictionary `.get()` method; the handler calls `.get()` before converting the event with `.to_dict()`.

## Affected Files
- `backend/app/api/webhooks.py`: normalize the verified event to plain dictionaries before dispatch.
- `backend/tests/test_stripe_webhook_sdk_object.py`: exercise the handler using an SDK-compatible event object exposing `to_dict()` but not `.get()`.

## Fix Plan
- [x] Step 1: add a failing regression test for the SDK Event object; verified it failed with `AttributeError` before the fix.
- [x] Step 2: convert the verified event to a dictionary before processing.
- [x] Step 3: focused webhook/billing/security tests passed (24/24); full backend suite passed (487/487).
- [x] Step 4: commit, push, and open PR #87 against `main`.
- [ ] Step 5: after merge, verify a signed Stripe test event is acknowledged and recorded as processed.

## Regression Test
- File: `backend/tests/test_stripe_webhook_sdk_object.py`
- Name: `test_stripe_saas_webhook_accepts_sdk_event_object`

## Notes / Dead Ends
- Confirmed on the deployed container with Stripe Python SDK 17.1.0: accessing `event.get` raises `AttributeError` and Stripe explicitly recommends `Event.to_dict()`.
- The webhook endpoint and test-mode subscription exist; the failure is local event normalization, not signature configuration.
- An isolated charge test must be cleaned up and no live Stripe keys may be used.
- Stripe's test guidance and repository scans confirm that tests must use `tok_visa`/test `PaymentMethod` IDs; no full PAN or CVC is present in the new webhook regression.
- Local flake8 passes for the new regression. `webhooks.py` has existing unused imports and line-length lint findings; this focused fix introduces none.
- Commits: `8806fdb` (regression), `cfba2f4` (fix), and plan update to follow. PR: https://github.com/ajifernandez/telemed/pull/87.