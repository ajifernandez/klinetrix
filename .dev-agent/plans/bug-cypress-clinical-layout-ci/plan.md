# Bug: Cypress clinical layout reload assertion

**Status**: DONE
**Started**: 2026-12-02
**Last updated**: 2026-12-02
**Branch**: chore/telemed-clinical-layout-customization

## Symptom
The Cypress CI job fails in `14-clinical-layout.cy.ts` because the preference response inspected after a reload has `preferences: null`, while backend tests, typecheck, and other Cypress tests pass.

## Root Cause
The test used one static alias for both initial reads (which correctly return `null`) and the post-save reload, so Cypress could satisfy the later wait with an earlier initial response instead of the persisted read.

## Affected Files
- `frontend/cypress/e2e/14-clinical-layout.cy.ts`: distinguish initial preference reads from reads after save.

## Fix Plan
- [x] Step 1: reproduce and inspect the failing CI assertion.
- [x] Step 2: make the Cypress wait target the persisted-preferences response specifically.
- [x] Step 3: run the focused test and full mock Cypress suite locally.
- [x] Step 4: commit and push the fix to the existing PR branch; confirm the new CI run.

## Regression Test
- File: `frontend/cypress/e2e/14-clinical-layout.cy.ts`
- Name: `guarda el orden, la visibilidad y la anchura sin permitir ocultar campos protegidos`

## Notes / Dead Ends
- The CI run failed once at the post-reload response assertion; the same full suite passed against the local production server (11 specs, 41 tests).
- Added dynamic request aliases for initial and saved preference reads; focused test (1/1), full mock suite (41/41), TypeScript, and `git diff --check` pass locally.
- Commit `b15066b` was pushed to PR #83; CI run `46829238293` passed all four checks.
- Local `next dev` could not start because Turbopack panicked with `Too many open files`; no application files were changed by that attempt.