# Superadmin support ticket details

- The Superadmin list endpoint is a summary; load `GET /support/tickets/{ticket_id}` when an operator expands a ticket rather than assuming the list contains its description or conversation.
- Render the ticket description and messages as plain text, preserve line breaks, and label internal notes explicitly. The API authorization determines which user can see internal notes; do not expose them in clinic-facing responses.
- Keep the expansion keyboard-accessible with a button and `aria-expanded`/`aria-controls`. Show loading and retryable error states for detail requests.
- Regression coverage for the detail, conversation, and internal-note display is in `frontend/cypress/e2e/09-superadmin-management.cy.ts`.