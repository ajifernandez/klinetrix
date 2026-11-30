# Security boundaries

Last validated: 2026-11-30

## Clinic staff roles

- `update_medical_professional` is tenant-scoped and requires `staff.manage`, but that permission alone does not authorize granting clinical or administrative access.
- Only a clinic `owner`, `medical_admin`, or platform `superuser` may set `is_medical_professional=true` or assign `specialist`, `administration`, `medical_admin`, or `owner` roles. Keep backend authorization tests for both the role and independent clinical-access flag; hiding controls in the UI is not sufficient.
- Continue validating requested clinic roles against the allowed clinic-role set. Do not allow platform-only roles such as `it_admin` to be assigned as clinic membership roles.

## Temporary-password login

- Reject inactive accounts, missing/expired temporary credentials, and incorrect credentials with the same `401` response; do not reveal whether an email exists or has a temporary password.
- For each attempt that passes rate limiting, execute one password-hash verification. Use a dummy hash when the account or temporary hash does not exist so the obvious timing difference does not reveal account state.
- Successful temporary-password login responses must include `dashboard_url`, as required by the login response contract, and must still reserve a workstation session.

## Payment return URLs and Postmark webhook

- Checkout requires an authenticated user and verifies the consultation belongs to that user's active clinic. Validate `success_url` and `cancel_url` against the exact normalized origin of `PUBLIC_APP_URL`; do not use string-prefix checks or trust arbitrary client-provided origins.
- The Postmark webhook must reject requests if `POSTMARK_WEBHOOK_SECRET` is empty and compare supplied/configured secrets with `hmac.compare_digest`.

## Email preview and frontend route boundaries

- Pending email content is untrusted HTML. Render it only in an iframe with an empty `sandbox` attribute and a restrictive Content Security Policy; never pass it to `dangerouslySetInnerHTML` in the application document.
- `RouteAuthGuard` should redirect authenticated non-superusers away from `/superadmin` before rendering the privileged shell. This client-side check complements, but never replaces, backend authorization.
- Superadmin pages should use the shared API base helper (`getApiBase()`), whose default is relative `/api/v1` behind Nginx. Avoid hard-coded LAN backend addresses and unused `NEXT_PUBLIC_API_URL` settings.

## Superadmin clinic emulation

- Use the shared `api()` helper for authenticated clinic-emulation requests. It attaches the access token and required `X-Workstation-ID`; raw `fetch` calls can be rejected by workstation reservation.
- Treat API error details as untrusted structured data. Render a string message (for example, `Error.message` from `api()`), never the `{code, message}` object itself as a React child.
- Default clinic access is a temporary `support_access` context, not user impersonation: preserve the Superadmin's user ID/email, set tenant role to `owner`, force `is_superuser=False`, and derive the clinic only from the active server-side grant. Never create a persistent membership or trust `X-Clinic-ID` for this context.
- Successful write requests in support access must create an audit row with the real actor and `support_access_session_id`; expire grants, provide explicit revocation, and keep platform-wide actions unavailable. Clinic metrics must be tenant-scoped.

## Regression coverage

- `backend/tests/test_security_hardening.py` covers privilege grants, inactive and ambiguous temporary login, timing-equivalent password verification, Postmark secret comparison, tenant suspension, and Checkout origin parsing.
- `frontend/cypress/e2e/10-security-boundaries.cy.ts` covers Superadmin role redirection, same-origin API requests from Superadmin status/DPO pages, and sandboxed email preview.
- `frontend/cypress/e2e/11-clinic-impersonation.cy.ts` checks both support-access entry points, workstation IDs, structured errors, session revocation, and the actor/session details in the clinic audit log.