# Bug: Stripe demo card setup returns HTTP 400

**Status**: DONE
**Started**: 2026-11-25
**Last updated**: 2026-11-25
**Branch**: bug/PLTX-20261125052702/cypress-e2e-blockers

## Symptom
Cypress' billing flow fails when `POST /clinic/billing/card/demo-setup` returns HTTP 400 while saving the demo Visa card.

## Root Cause
`card_demo_setup` passes raw card fields as `SetupIntent.confirm(payment_method=...)`, although Stripe expects a PaymentMethod ID, so Stripe rejects the request.

## Affected Files
- `backend/app/api/clinic.py`: create a tokenized test PaymentMethod before confirming its SetupIntent, and prevent this demo endpoint from using live Stripe credentials.
- `backend/tests/test_clinic_ops.py`: cover the Stripe test-mode request contract using a local Stripe stub.
- `frontend/cypress.config.ts`: ensure local Cypress uses the documented FakeGateway mode.

## Fix Plan
- [x] Step 1: add a regression test for the invalid Stripe request; the original Cypress run supplied the red reproduction (12/13 passed, billing returned 400).
- [x] Step 2: fix the demo card setup to use `tok_visa` → PaymentMethod → confirmed SetupIntent, and prohibit live keys.
- [x] Step 3: both focused backend regression tests pass. The full `test_clinic_ops.py` still has 13 unrelated fixture/environment failures (workstation-session 401s, SendGrid 401, and stale response expectations).
- [x] Step 4: run the complete Cypress suite using FakeGateway and verify isolated teardown (5 specs, 13/13 tests passed; database returned to 0 clinics and 1 pre-existing user).
- [x] Step 5: restore the configured Stripe test gateway and confirm backend health and the status endpoint.

## Regression Test
- File: `backend/tests/test_clinic_ops.py`
- Name: `test_demo_card_setup_uses_tokenized_test_payment_method`

## Notes / Dead Ends
- Cypress must use FakeGateway per `frontend/cypress/README.md`; do not make payment or email requests to external providers during E2E.
- The application has a second checkout path at `/home/user/personal_projects/telemed`; it shares the same changed files/inodes, so changes remain synchronized.
- `npx tsc --noEmit` could not run because TypeScript is not installed in this frontend; Cypress successfully transpiled and ran its TypeScript configuration/specs.
- No commits will be created unless explicitly requested.