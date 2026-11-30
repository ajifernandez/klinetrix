# Temporary clinic support access

## Behavior

- The default Superadmin action opens a temporary support context for one clinic; it does not replace the operator with the clinic owner and does not create a persistent `ClinicMembership`.
- The JWT subject, audit `user_id`, and audit email remain those of the Superadmin. The request-scoped user gets role `owner` and the selected clinic ID, but `is_superuser` is false so platform-wide permissions and tenant bypasses do not carry into the clinic.
- The server resolves the clinic from an active support-session record on every authenticated request. `X-Clinic-ID` cannot switch that context. The grant is workstation-bound, expires after eight hours, and is revoked by `POST /api/v1/impersonation/stop-impersonation`.
- Explicit user impersonation remains a separate, opt-in mode for debugging a specific account.

## Attribution and scope

- Start, stop, and successful write requests are recorded in `audit_logs` with the actual Superadmin ID/email and the support session ID. Endpoint-specific audit events continue to include their usual resource/patient information.
- The audit screen displays the actor, action, resource, session ID, and request path/details. Read access is recorded where an endpoint already emits an access audit event; this feature's automatic middleware entry is for successful writes.
- Clinic metrics are scoped to the active clinic. Platform-wide billing triggers remain Superadmin-only; support access must not expose or execute platform-wide operations.
- `impersonation_sessions.mode` and `expires_at`, plus `audit_logs.support_access_session_id`, are added by Alembic revision `add_support_access_audit`. Startup column compatibility is maintained in `app/db/migrate.py`.

## Regression coverage

- `backend/tests/test_impersonation.py` verifies identity preservation, owner-level permissions, absence of a persistent membership, tenant-header isolation, tenant-only metrics, denial of platform-wide billing, audit attribution, expiry metadata, and revocation.
- `frontend/cypress/e2e/11-clinic-impersonation.cy.ts` verifies the support banner/stop action and that the audit UI identifies the Superadmin and support session.