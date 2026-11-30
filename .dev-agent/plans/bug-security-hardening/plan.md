# Security findings: access control and configuration

**Status**: DONE
**Started**: 2026-11-30
**Last updated**: 2026-11-30
**Branch**: chore/telemed-security-hardening

## Symptom

A review lists authorization, payment, webhook, session, stored-XSS, reset, and deployment-configuration risks. Several claims are already fixed in the current `main` snapshot; this work addresses only remaining defects and adds regression coverage for important existing controls.

## Root Cause

`update_medical_professional` lets a staff manager grant the independent clinical-access flag, temporary-password login accepts inactive accounts and discloses account state, and the pending-email UI inserts email HTML into the admin DOM without isolation.

## Affected Files

- `backend/app/api/admin.py`: clinical access flag can be granted without a clinic clinical-manager role.
- `backend/app/api/auth.py`: temporary-password login omits the active-account check and returns distinguishable errors.
- `backend/app/api/webhooks.py`: Postmark secret is compared with ordinary equality.
- `backend/app/api/payments.py`: allowlisted return URLs are validated by string prefix rather than parsed origin.
- `frontend/app/admin/pending-emails/page.tsx`: email HTML is inserted unsandboxed.
- `frontend/components/auth/RouteAuthGuard.tsx`: authenticated users can render Superadmin pages without a Superadmin role.
- Compose files and Superadmin status/DPO pages: API base configuration was inconsistent and could fall back to a LAN address.
- `backend/tests/` and `frontend/cypress/e2e/`: regression coverage.

## Fix Plan

- [x] Add regression tests for inactive/ambiguous temporary login, clinical-role escalation, URL origin matching, Postmark comparison, suspended-tenant header spoofing, and protected Superadmin UI.
- [x] Commit failing regression tests before the implementation.
- [x] Apply minimal backend/frontend and Compose fixes for confirmed defects.
- [x] Run targeted backend tests, frontend typecheck/build, relevant Cypress coverage, Compose validation, and `git diff --check`.
- [x] Review the final diff and update this plan with verification and remaining limitations.

## Verification

- Backend: 23 focused security/auth/payment tests and 25 configuration/beta-hardening tests passed.
- Frontend: TypeScript and production build passed; Cypress security-boundary spec passed 4/4.
- Deployment configuration: all three Compose files rendered successfully; `git diff --check` passed.
- Cypress emitted only its existing Electron deprecation warning. Compose rendering without a local `.env` reports unset-variable warnings; no stack was launched or deployed.

## Remaining considerations

- Findings already fixed in the starting `main` snapshot were left unchanged: tenant-header bypass, Checkout authentication/consultation scope, fail-closed Postmark secret, active-user checks for standard JWTs, no persistent trial cache, development-only destructive reset, and reset-password rate limiting/uniform response.
- No production environment, Postmark account, Stripe Dashboard, or external server was accessed. The changes are not deployed.

## Already corrected in the audited snapshot

- Tenant middleware derives authenticated tenant context from the signed token and active membership before considering the header; the header does not switch clinic context.
- Checkout requires an authenticated user and checks consultation clinic ownership.
- Postmark webhook fails closed when its secret is absent; the Compose stack passes the variable.
- Normal access-token validation and refresh reject inactive users.
- Trial add-on access is queried directly; there is no process-lifetime `_trial_cache`.
- The destructive route is `/platform/dev-reset`, gated to development and implemented with SQLAlchemy table expressions; no `/platform/reset-all` route exists.
- Password reset has per-IP/per-email limits and a uniform response.
- Compose defaults to production and disables global demo seeding.

## Notes / Dead Ends

- The source of truth is the clean branch based on `origin/main` at `29852e0`; the open email-routing PR #53 is on a different branch and must remain untouched.
- Superadmin status/DPO pages now use the shared `getApiBase()` helper, whose default is the relative `/api/v1` path. The unused `NEXT_PUBLIC_API_URL` Compose setting was removed; README documents only the optional local-dev override.