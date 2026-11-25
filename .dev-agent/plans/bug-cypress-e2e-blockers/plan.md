# Bug: Cypress E2E blockers

**Status**: DONE
**Started**: 2026-11-25
**Last updated**: 2026-11-25
**Branch**: bug/PLTX-20261125052702/cypress-e2e-blockers

## Symptom
Cypress cannot complete the public navigation and authenticated workflows: `/contact` returns 404, `/status` calls an unreachable hard-coded API host, signup/authentication can fail against a database schema missing `users.is_demo`, and later workflow fixtures exposed timezone, synthetic email, Stripe setup and Super Admin credential assumptions.

## Root Cause
The frontend route/API fallback, startup schema compatibility list, datetime boundary handling, and Cypress fixture assumptions are inconsistent with the local Docker stack and persisted model types.

## Affected Files
- `frontend/app/contact/page.tsx`: missing public route linked from the landing page.
- `frontend/public/docs/ONBOARDING.md`: add the static guide at the URL linked from the clinic navigation.
- `frontend/app/status/page.tsx`: uses an obsolete hard-coded API base URL.
- `backend/app/db/migrate.py`: does not add the model's `users.is_demo` column to older PostgreSQL schemas.
- `frontend/cypress/e2e/03-core-workflows-appointments.cy.ts`: fixture email suffix does not match the provisioning script.
- `frontend/cypress.config.ts`: ensure provisioning stays isolated and avoids unnecessary signup attempts.
- `backend/app/api/agenda.py`: mixes aware API datetimes with naive database datetimes.
- `backend/app/api/signup.py` and `backend/app/schemas/doctor.py`: synthetic or missing patient emails are rejected by the doctor-patient response schema.
- `frontend/cypress/support/provision_e2e_roles.py`: provision the Super Admin fixture without touching real admin accounts.

## Fix Plan
- [x] Step 1: add a migration regression test and confirm the pre-fix schema lacked `users.is_demo`.
- [x] Step 2: add the safe idempotent column migration and repair the public route/API base and fixture expectation.
- [x] Step 3: rebuild/restart only frontend and backend, apply the additive schema change, and use FakeGateway without clearing data or volumes.
- [x] Step 4: run targeted checks and the complete Cypress suite (13/13 passing).
- [x] Step 5: verify E2E teardown leaves existing records untouched and restore the configured test gateway.

## Regression Test
- File: `backend/tests/test_db_migrate.py`
- Name: `test_startup_migration_adds_is_demo_to_existing_users_table`

## Notes / Dead Ends
- The active database has no `alembic_version`; do not run the full historical Alembic chain against it.
- Cypress teardown left zero E2E clinics/accounts and preserved the one pre-existing user; no volumes or user data were deleted.
- The runtime image excludes `pytest` and the test source; the migration regression was verified directly against `NEW_COLUMNS` and the live schema. `frontend/cypress/README.md` documents the local FakeGateway startup and restoration commands.