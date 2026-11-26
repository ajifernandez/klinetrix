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

- `frontend/cypress/e2e/08-theme.cy.ts`: 2 assertions passed; Cypress's global `after:run` cleanup returned an error because the local Compose backend was not running.
- `frontend/cypress/e2e/02-auth-and-rbac.cy.ts`: checks computed sidebar label size, weight, and color; not run because it requires the E2E backend.

## Notes / Dead Ends

- No production or database services were started or modified.
- `npm exec -- tsc --noEmit` passed.