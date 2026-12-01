# Superadmin support ticket details

- The Superadmin list endpoint is a summary; load `GET /support/tickets/{ticket_id}` when an operator expands a ticket rather than assuming the list contains its description or conversation.
- Render the ticket description and messages as plain text, preserve line breaks, and label internal notes explicitly. The API authorization determines which user can see internal notes; do not expose them in clinic-facing responses.
- Superadmin can continue the conversation with `POST /support/tickets/{ticket_id}/messages`: `is_internal=false` is a clinic-visible reply; `is_internal=true` is a Telemed-only note. Clinic users can reply through the same endpoint, but cannot create internal notes.
- After a successful reply, append the returned message to the expanded thread and reflect the server's status transition in the ticket row/statistics. Message replies currently do not send email notifications; clinics see them in their support-ticket panel.
- Keep the expansion keyboard-accessible with a button and `aria-expanded`/`aria-controls`. Show loading and retryable error states for detail requests.
- Regression coverage for public replies and internal-note visibility is in `backend/tests/test_support.py` and `frontend/cypress/e2e/09-superadmin-management.cy.ts`.