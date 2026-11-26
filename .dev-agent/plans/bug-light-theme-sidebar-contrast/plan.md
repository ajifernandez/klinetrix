# Fix: Default light theme and sidebar contrast

**Status**: DONE
**Started**: 2026-11-26
**Last updated**: 2026-11-26
**Branch**: chore/telemed-light-theme-sidebar-contrast

## Symptom

First-time visitors could see dark mode when their operating system preferred it. Sidebar section labels such as “Atención” and “Recepción” were too small and low contrast.

## Root Cause

The theme provider used the OS preference when no user preference was stored, and sidebar section buttons used 10px regular text with a muted color on a dark background.

## Affected Files

- `frontend/lib/useTheme.tsx`: default to light unless the user explicitly saved dark mode.
- `frontend/components/ui/layout.tsx`: increase section label size, weight, and contrast.
- `frontend/cypress/e2e/08-theme.cy.ts`: cover default and persisted theme behavior.
- `frontend/cypress/e2e/02-auth-and-rbac.cy.ts`: cover sidebar label readability.

## Fix Plan

- [x] Add regression coverage for system-dark default and saved-dark preference.
- [x] Apply light as the default theme while preserving saved user choice.
- [x] Improve sidebar section label typography and contrast.
- [x] Run focused browser checks and TypeScript validation.

## Regression Test

- Cypress Cloud PR #21 run #53: 19 tests passed and the new sidebar test failed because it expected `rgb(203, 213, 225)`, while `text-surface-200` correctly computes to `rgb(226, 232, 240)`.
- Updated the sidebar regression to assert the computed color actually applied by the design token.
- Full local Cypress suite against an isolated Compose project: 8 specs, 20 passed, 0 failed, 0 pending, 0 skipped. The run did not use Cypress Cloud recording.

## Notes / Dead Ends

- The isolated test project used its own PostgreSQL volume and port 18080; cleanup verified 0 E2E users and 0 E2E clinics before removing it.
- The existing Telemed stack remained healthy and untouched. Cypress emitted only the non-blocking Electron deprecation warning.
- `npm exec -- tsc --noEmit` and the Next.js build passed for the implementation commit; the local Cypress run also compiled and exercised the updated spec.