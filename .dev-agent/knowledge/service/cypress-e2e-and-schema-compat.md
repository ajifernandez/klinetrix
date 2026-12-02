# Cypress E2E and database compatibility

## Safe local E2E runs

- Run Cypress only against `localhost` or a private LAN URL; never target a public deployment.
- Every run uses a unique `qa_e2e_<run-id>_` prefix. Provision fixtures with `provision_e2e_roles.py` and clean up only rows reachable from accounts/clinics with that exact prefix. Never use the global Super Admin reset endpoint for test teardown.
- The Super Admin test account is a prefixed fixture with no clinic. Do not use or alter the real IT Admin account to test privileged flows.
- Do not make payment or email calls to external providers in E2E. For local Cypress, start the backend with an empty `STRIPE_SECRET_KEY` so `get_gateway()` chooses `FakeGateway`; the E2E fixtures are inserted directly rather than invited by email. Restore the configured test key after the suite.
- After a run, verify the prefixed clinics/accounts are gone and that pre-existing user and clinic counts are unchanged.

## Stripe demo-card setup

- `POST /clinic/billing/card/demo-setup` is a demo-only endpoint: use it only with `FakeGateway` or an `sk_test_` key. It rejects live keys before creating a Stripe customer.
- The Stripe test path creates a PaymentMethod from Stripe's `tok_visa` test token, then creates and confirms an off-session SetupIntent with that PaymentMethod ID. Never send raw card numbers or CVC values through the backend.
- Cypress should exercise this route through `FakeGateway`; the Stripe test path belongs in an isolated unit test with a Stripe stub, not a live provider call.

## Existing PostgreSQL schemas

- Some deployed/demo databases do not have an `alembic_version` table. Do not run the full historical Alembic chain against such a database without first reconciling its schema history.
- `app.db.migrate.ensure_columns()` is the idempotent startup compatibility path for additive columns on existing tables. When startup/authentication reveals a missing legacy column, add it there and verify both that the startup path applies it and that SQLAlchemy inspection sees the column afterwards.
- Keep the corresponding migration entry in `backend/tests/test_db_migrate.py`; the production backend image may omit pytest and the tests directory, so run the test in a test environment or verify the actual startup migration directly.

## Appointment timestamps

- Consultation and agenda-block database columns use naive `DateTime` values representing UTC. API timestamps may include offsets; normalize aware values to UTC-naive at the API boundary before conflict checks and persistence.
- Apply the same normalization on appointment create, move, and block creation. Serialize stored naive timestamps with an explicit UTC offset for the frontend.
- Keep a regression flow that creates a timezone-aware appointment, attempts an overlapping slot, and moves the appointment; this catches naive/aware comparison errors.

## Appointment payment method

- In the agenda appointment detail, selecting a payment method is a pending form change; do not register the payment until the user clicks `Guardar cambios`.
- The selected method should remain visibly selected, enable the save button, and be included in the dirty-state comparison. E2E coverage should assert no payment request occurs before saving and exactly one request follows a successful save.

## Superadmin clinic emulation

- Stub `/auth/me` and clinic data in Cypress, then assert clinic-emulation requests include the stable `X-Workstation-ID` header.
- Exercise a structured `400` response with a `{code, message}` detail and verify the message is shown as text while the page remains mounted; never rely on rendering the detail object directly.

## Cypress waits for stateful reads

- When one endpoint returns different valid states during a flow (for example, `preferences: null` before saving and persisted preferences afterwards), give requests distinct dynamic aliases based on the state at interception time. Wait for the post-save alias after reload so an unconsumed initial request cannot satisfy the assertion with stale data.
- Keep assertions on the post-save response and rendered UI; do not make a flaky wait appear green by removing the persistence check.