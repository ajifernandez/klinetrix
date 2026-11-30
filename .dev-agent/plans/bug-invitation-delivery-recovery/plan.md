# Bug: recover clinic invitations when email delivery fails

**Status**: IN PROGRESS
**Started**: 2026-11-30
**Last updated**: 2026-11-30
**Branch**: chore/telemed-invitation-resend-copy

## Symptom

Creating a clinic staff invitation returns HTTP 502 when the email provider rejects or cannot deliver the message. The pending invitation is then rolled back, so the clinic cannot resend it or share its link.

## Root Cause

`create_clinic_invitation` sends email before committing the invitation and rolls back the database transaction for every provider exception, discarding the invitation and its hashed token.

## Affected Files

- `backend/app/api/memberships.py`: persist invitations independently of email delivery and add authorized token-rotation endpoints for resend and link copy.
- `backend/tests/test_memberships.py`: cover provider failure, token rotation, link generation, and clinic scoping.
- `frontend/app/admin/personal/page.tsx`: expose resend/copy actions and show accurate delivery feedback.
- `frontend/cypress/e2e/`: cover the invitation action UI and error recovery.

## Fix Plan

- [x] Add failing backend regressions for initial email failure, resend, and link generation.
- [x] Commit the failing regressions separately (`005efc8`).
- [x] Persist invitations before attempting email; keep a valid single-use token and return a safe copy link if delivery fails.
- [x] Add resend and copy-link actions that rotate the token and invalidate older links; enforce active clinic-manager scope.
- [x] Add Cypress coverage for resend/copy feedback and run focused backend/frontend checks.
- [ ] Review the diff, update this plan, commit, push, and open a PR against `main`.

## Regression Tests

- File: `backend/tests/test_memberships.py`
- Names: `test_invitation_email_failure_keeps_invitation_and_returns_copyable_link`, `test_resending_invitation_rotates_token_and_reports_delivery`, `test_copy_link_rotates_token_without_sending_email`, and clinic-scope authorization coverage.

## Notes / Dead Ends

- `ClinicInvitation` stores only a SHA-256 token hash, intentionally preventing recovery of the original bearer link. Copying an existing invitation must therefore mint a new token and invalidate the old link.
- The current endpoint masks all email-provider errors behind HTTP 502; the exact Postmark rejection cannot be identified from the browser response alone. Log only non-secret diagnostic metadata and preserve a manual-link recovery path.
- Focused verification: `backend/tests/test_memberships.py` and `backend/tests/test_email_sender_routing.py` (19 passed), Cypress `09-clinic-invitations.cy.ts` (3 passed), frontend TypeScript, Python compilation, and `git diff --check`.
- The public-demo rollout plan remains in progress; this bug work does not resolve its outstanding legal/contact review.