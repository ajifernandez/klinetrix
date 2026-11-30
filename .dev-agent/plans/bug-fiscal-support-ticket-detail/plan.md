# Bug: Improve Superadmin fiscal data and support ticket details

**Status**: DONE
**Started**: 2026-11-30
**Last updated**: 2026-11-30
**Branch**: chore/telemed-fiscal-support-ticket-details

## Symptom
- Fiscal data in the clinic backoffice is presented as a flat set of fields, making required data and billing contact information hard to scan.
- The Superadmin support ticket panel shows ticket titles and status actions but not the ticket description or message history.

## Root Cause
The Superadmin ticket list uses a summary response and its expansion only renders status buttons; unlike the clinic support view, it never fetches the ticket detail endpoint. Fiscal data is rendered without grouping or a clear completion summary.

## Affected Files
- `frontend/components/superadmin/ClinicFiscal.tsx`: reorganize fiscal data for scanability and editing.
- `frontend/app/superadmin/support/page.tsx`: fetch and display ticket details and messages on demand.
- `frontend/cypress/e2e/09-superadmin-management.cy.ts`: add UI regressions for both changes.

## Fix Plan
- [x] Add failing Cypress regressions for fiscal sections and expanded ticket details.
- [x] Confirm the regressions fail against current UI.
- [x] Improve the fiscal summary and edit form without changing the backend contract.
- [x] Load and render ticket detail/messages from the existing authorized API.
- [x] Run focused Cypress, TypeScript, and diff checks; avoid a local production build that would conflict with the active Next.js dev server.

## Regression Test
- File: `frontend/cypress/e2e/09-superadmin-management.cy.ts`
- Tests: grouped fiscal summary/edit form; expanded support ticket description and messages.

## Notes / Dead Ends
- No related plan existed before this change.
- Engineering standards/testing-patterns/git-workflow documents referenced by the fix-bug skill are absent; follow the repository's available `.dev-agent/knowledge/branch_and_MR_name_generation.md`.
- A production build was not run locally because a Next.js dev server is already active against this checkout and both use the same `.next` output directory.
- Superadmin fiscal-data and ticket-detail conventions were added to `.dev-agent/knowledge/service/` after user confirmation.