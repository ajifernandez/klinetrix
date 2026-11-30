# Bug: Clinic emulation fails on workstation reservation

**Status**: PR OPEN (CI passed)
**Started**: 2026-11-30
**Last updated**: 2026-11-30
**Branch**: chore/telemed-impersonation-session-errors

## Symptom
The Superadmin clinic-emulation request returns HTTP 400, then React crashes while rendering the structured error detail.

## Root Cause
Both clinic-emulation screens use raw `fetch` without the required `X-Workstation-ID`; the backend returns a `{code, message}` detail object, which the screens put directly into React children.

## Affected Files
- `frontend/app/superadmin/impersonate/page.tsx`: manual request omits the browser workstation ID and renders structured errors directly.
- `frontend/app/superadmin/clinics/[id]/page.tsx`: same request and error handling defect.
- `frontend/cypress/e2e/11-clinic-impersonation.cy.ts`: add regression coverage for workstation header and structured error rendering.
- `.dev-agent/knowledge/service/security-boundaries.md` and `cypress-e2e-and-schema-compat.md`: document the shared API-helper requirement and regression expectations.

## Fix Plan
- [x] Add Cypress regression coverage and confirm it fails before the fix.
- [x] Commit the failing regression test.
- [x] Use the shared authenticated API helper for both clinic-emulation requests.
- [x] Run targeted Cypress, TypeScript, and frontend build checks.
- [x] Update this plan and publish the fix in a PR against `main`.

## Regression Test
- File: `frontend/cypress/e2e/11-clinic-impersonation.cy.ts`
- Names: `sends the workstation ID when emulating a clinic`; `renders structured API errors without crashing`.

## Notes / Dead Ends
- No server, database, or clinic data will be touched; Cypress will intercept API calls and use synthetic fixtures.
- Against the unmodified handlers, both regressions failed: the request lacked the workstation ID and React threw for the structured detail object.
- PR #55: https://github.com/ajifernandez/telemed/pull/55 (open, mergeable; latest CI passed pytest, Cypress, typecheck, and Gitleaks).
- Engineering knowledge files referenced by the fix-bug workflow are absent in this checkout; service security guidance and branch/PR rules are present and were reviewed.