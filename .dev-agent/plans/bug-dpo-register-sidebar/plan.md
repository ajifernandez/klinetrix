# Bug: DPO register omits the Super Admin sidebar

**Status**: IN PROGRESS
**Started**: 2026-11-25
**Last updated**: 2026-11-25
**Branch**: bug/PLTX-20261125114005/dpo-register-sidebar

## Symptom
`/superadmin/dpo-register` renders without the shared Super Admin navigation shell.

## Root Cause
`frontend/app/superadmin/dpo-register/page.tsx` renders its loading and content states directly instead of wrapping them in `SidebarLayout`.

## Affected Files
- `frontend/app/superadmin/dpo-register/page.tsx`: add the shared shell and move the page title/actions into its header.
- `frontend/cypress/e2e/05-superadmin-and-cleanup.cy.ts`: add an assertion that the DPO route renders the sidebar.

## Fix Plan
- [x] Add a Cypress regression assertion for the Super Admin sidebar on the DPO route.
- [x] Confirm the regression against the current UI (Cypress failed because `aside` was absent).
- [x] Wrap loading and loaded page states in `SidebarLayout` and use its title/subtitle/actions.
- [x] Run frontend typecheck/build.
- [ ] Pass the focused E2E test and required GitHub Actions checks.
- [ ] Push the branch, wait for required CI checks, and merge into `main`.

## Regression Test
- File: `frontend/cypress/e2e/05-superadmin-and-cleanup.cy.ts`
- Assertion: `cy.get('aside').should('exist')` after navigating to `/superadmin/dpo-register` as the isolated E2E superadmin.

## Notes
- The existing Cypress harness creates a uniquely prefixed tenant and restricts cleanup to that prefix. Avoid using the public deployment as the test target.
- The pre-existing worktree contains unrelated dirty changes; this fix is isolated in a fresh worktree based on `origin/main`.
- The active local Compose stack has fixed container names; run post-fix Cypress in the isolated GitHub Actions runner rather than competing with the local services.