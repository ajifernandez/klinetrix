# Clinic invitation acceptance

- An invitation may target an email with no account or an existing global account. New invitees create their identity while accepting; existing users retain their credentials and receive a membership for the invited clinic.
- For a newly created invitee, acceptance is where they choose their password. Set `User.is_first_login=False` when creating that account so the subsequent login does not require another password change; do not alter the credentials or first-login state of existing users accepting an invitation.
- In `backend/app/models/membership.py`, the `User.after_insert` listener creates the initial membership from `User.clinic_id`. In the new-account invitation flow, this membership exists immediately after `db.flush()` and is the intended membership, not a pre-existing duplicate.
- When checking for an active membership conflict in `backend/app/api/memberships.py`, distinguish a just-created invitee from an existing account. Continue rejecting an existing account that already has an active membership in the invited clinic; do not weaken that duplicate guard globally.
- Keep regression coverage for both new-account acceptance and existing-account cross-clinic acceptance in `backend/tests/test_memberships.py`.
- The new-account regression should accept the invitation, log in with the password supplied during acceptance, and assert `requires_password_change` is false.

## Pending invitation recovery

- Commit the invitation and its token hash before calling the email provider. If delivery fails, keep the invitation pending and return `email_sent: false` with the newly generated invite URL so an authorized clinic manager can share it through another channel.
- `POST /clinic/memberships/invitations/{id}/resend` and `/link` are clinic-scoped and manager-only. Both rotate the single-use token and reset its seven-day expiry; the previous link must stop working. Resend also attempts email, while link generation does not.
- Never store or log the raw invitation token. The authorized API response is the only place the generated link is returned; email failure logs may include exception type, HTTP status, and a provider error code, but not provider response text or credentials.
- Keep backend regressions for delivery failure, token rotation, expiry, no-email link generation, and cross-clinic access, plus Cypress coverage for resend/copy feedback in `frontend/cypress/e2e/09-clinic-invitations.cy.ts`.