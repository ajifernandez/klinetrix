# Bug: Superadmin status page omits the sidebar

**Status**: IN PROGRESS
**Started**: 2026-11-25
**Last updated**: 2026-11-25
**Branch**: bug/PLTX-20261125143003/superadmin-status-sidebar

## Symptom
`/superadmin/status` renders without the Superadmin sidebar.

## Root Cause
`frontend/app/superadmin/status/page.tsx` renders its content directly and never wraps it in the shared `SidebarLayout`.

## Affected Files
- `frontend/app/superadmin/status/page.tsx`: integrate the shared shell and move the title, subtitle, and action button into its header.
- `frontend/cypress/e2e/05-superadmin-and-cleanup.cy.ts`: assert that the Superadmin status route renders the sidebar.

## Fix Plan
- [x] Add a Cypress regression assertion for the status route.
- [ ] Confirm the regression fails specifically on the missing sidebar before the fix (the previous Cypress attempt stopped in the auth hook).
- [x] Wrap the status page content in `SidebarLayout`.
- [x] Run frontend typecheck and production build locally.
- [ ] Pass the Cypress regression in the isolated GitHub Actions environment.
- [ ] Merge to `main` and rebuild the frontend on the demo server.
- [x] Update this plan with final verification.

## Regression Test
- File: `frontend/cypress/e2e/05-superadmin-and-cleanup.cy.ts`
- Assertion: after navigating to `/superadmin/status` as the isolated Superadmin, `cy.get('aside').should('exist')`.

## Notes / Dead Ends
- The change was moved onto a fresh branch based on `origin/main`; unrelated dependency-hardening commits are excluded.
- Cypress runs in CI against an isolated Compose stack; do not run E2E against the public demo server.
- The previous local Cypress attempt stopped before the sidebar assertion because `/auth/me` returned HTTP 500. CI must validate the updated route.
- Local `npm exec -- tsc --noEmit` and `npm run build` pass. The server remains on `9ebb985` until this branch merges and is deployed.