# Service knowledge index

Last validated: 2026-12-03

- `../branch_and_MR_name_generation.md` — Branch/PR naming and the default commit, push, and pull request delivery workflow.
- `api-routing.md` — Trailing-slash compatibility for API endpoints behind Nginx and public-path middleware.
- `cypress-e2e-and-schema-compat.md` — Local Cypress safety, isolated fixtures/cleanup, FakeGateway, and compatibility guidance for existing PostgreSQL schemas and appointment timestamps.
- `payment-failure-access.md` — SaaS billing retries, the 48-hour read-only grace period, suspension, recovery, and user-facing notices.
- `saas-invoice-emails.md` — SaaS invoice PDF generation/attachment, truthful fallback copy, and regression coverage.
- `security-boundaries.md` — Clinic-role grants, temporary-password login, Checkout return URL validation, Postmark webhook secrets, email-preview isolation, and Superadmin route/API boundaries.
- `clinic-invitations.md` — Invitation acceptance for new and existing accounts, including the automatically-created initial membership edge case.
- `clinic-support-access.md` — Temporary owner-level clinic support access that preserves the Superadmin identity and links successful writes to an auditable, expiring session.
- `frontend-route-auth.md` — Root-level frontend route guard, explicit public routes, patient portal exception, and regression coverage.
- `frontend-theme-and-sidebar.md` — Light theme as the first-visit default, persisted user preference, and readable sidebar section headings.
- `superadmin-layout.md` — Shared sidebar shell requirements and regression coverage for Super Admin pages.
- `superadmin-fiscal-data.md` — Fiscal-data groups and upgrade-required fields in the Superadmin clinic record.
- `superadmin-support-tickets.md` — Lazy-loaded Superadmin ticket details, conversation rendering, and internal-note visibility.
- `video-provider-options.md` — Jitsi replacement options, Zoom Meeting SDK vs Video SDK, managed video APIs, and evaluation criteria for Telemed.
- `whatsapp-link-state.md` — WhatsApp QR pairing lifecycle: `authenticated` hides the QR, `ready` enables the session, and both connection phases remain bounded by timeouts.