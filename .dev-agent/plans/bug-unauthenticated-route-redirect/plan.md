# Bug: Private routes do not consistently require login

**Status**: DONE
**Started**: 2026-11-25
**Last updated**: 2026-11-25
**Branch**: bug/PLTX-20261125145729/unauthenticated-route-redirect

## Symptom
Opening a protected application URL without an authenticated session can render its page instead of redirecting to `/login`.

## Root Cause
Authentication checks live in selected page hooks and API requests, but the root layout has no centralized route guard; pages such as `/change-password` can render before making an authenticated request.

## Affected Files
- `frontend/components/auth/RouteAuthGuard.tsx`: central client-side guard for private routes, with explicit public-route exceptions.
- `frontend/app/layout.tsx`: mount the guard around routed content.
- `frontend/cypress/e2e/07-private-routes.cy.ts`: cover unauthenticated private-route redirect and public route access.
- `frontend/components/ui/layout.tsx`: make each sidebar group collapsible and auto-collapse groups on short viewports.
- `.dev-agent/knowledge/service/frontend-route-auth.md`: document the explicit allowlist and why the patient portal is exempt from the staff token guard.

## Fix Plan
- [x] Add an isolated Cypress regression for a private URL and public-route exceptions.
- [x] Confirm the private-route regression fails before the fix.
- [x] Add a root-level guard that validates the session and prevents protected content rendering while checking.
- [x] Preserve public marketing, auth, patient portal, booking, and system-status routes.
- [x] Make sidebar groups collapsible and collapse them by default on short viewports without adding sidebar scrolling.
- [x] Run Cypress regression, frontend TypeScript check, production build, and `git diff --check`.

## Regression Test
- File: `frontend/cypress/e2e/07-private-routes.cy.ts`
- Assert `/change-password` redirects to `/login` without a session and `/signup` plus `/booking` remain reachable.

## Notes / Dead Ends
- The current authentication token is stored in browser `localStorage`, so Next.js server middleware cannot check it directly.
- Keep this as frontend navigation protection; backend API authorization remains the actual security boundary.
- Cypress reproduced the missing redirect, but its `after:run` cleanup could not find the Compose backend because the physical worktree name differs from the symlink-based Compose project name; no fixtures were created.
- Cypress passed 3/3 on the local Next.js dev server with `CYPRESS_BASE_URL=http://127.0.0.1:3001` and `COMPOSE_PROJECT_NAME=telemed`.
- `npm exec -- tsc --noEmit`, `npm run build`, and `git diff --check` passed. No commit, push, or deployment was requested or performed.