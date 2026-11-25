# SaaS payment failure and access lifecycle

Last validated: 2026-11-25

## Payment model

Telemed creates and charges its own SaaS invoices. It uses off-session Stripe `PaymentIntent`s through `charge_invoice()`; it does not rely on Stripe Billing subscription retry rules. `run_billing()` owns the retry schedule, and Stripe's response is recorded as an `InvoicePaymentAttempt`.

## Retry and access policy

1. A due invoice is charged automatically when no prior attempt exists or at least one day has elapsed since the previous attempt.
2. The policy makes up to three attempts. A missing saved payment method is recorded as a failed attempt too, so it does not create an indefinite retry-free state.
3. After the third failure, the invoice becomes `lost` and `Clinic.read_only_until` is set to two days after that attempt. The persisted clinic status remains `active` during this grace period; the effective access mode is `read_only`.
4. During grace, safe reads and authentication/payment routes continue to work. The tenant middleware blocks other write requests. The clinic UI displays a warning banner, deadline, and payment link for owners; staff see the same warning without the owner-only payment action.
5. After the deadline, the billing worker or the next tenant API request changes the clinic to `suspended`. The tenant middleware denies regular access but permits authentication and billing so the clinic can settle the debt.
6. Paying/crediting all outstanding invoices clears the deadline and restores full access. The superadmin manual reactivation endpoint returns HTTP 409 while invoices remain `sent`, `overdue`, or `lost`.

## Stripe webhooks and admin actions

- `invoice.payment_failed` must include the local invoice ID metadata to update that invoice's diagnostic gateway status; it must not mark the invoice `lost` or suspend a clinic by itself. Unmatched Stripe invoices are ignored.
- `payment_intent.payment_failed` records diagnostics; the synchronous charge result and attempt counter remain authoritative.
- Payment success paths call `reactivate_if_clear()` after updating the local invoice. This includes scheduled, clinic-initiated, superadmin-initiated, webhook, manual settlement, and fully credited invoices.
- The legacy overdue-check endpoint only marks invoices overdue; it cannot bypass the retry/grace policy. Superadmin overview debt totals include `lost` invoices.

## Schema and UI

- `clinics.read_only_until` is nullable and additive. Existing databases receive it through `ensure_columns()`; Alembic revision `add_payment_read_only_grace` is chained after `add_whatsapp_background_jobs`.
- `/auth/me` exposes the effective `clinic.access_mode` and deadline. Clinic sessions refresh this data periodically so a grace transition appears without a logout.
- Superadmin clinic overview and detail distinguish `read_only` from `active` and show the deadline.
- The public terms describe three daily Stripe charge attempts, 48 hours of read-only access, then suspension while debt remains.

## Tests and operational checks

- `backend/tests/test_saas_billing_grace.py` covers attempts with and without a saved card, webhook behavior, middleware enforcement/expiry, recovery after payment, and guarded manual reactivation.
- `backend/tests/test_db_migrate.py` checks the startup schema compatibility column.
- When changing this policy, validate the API middleware allowlist carefully: `/api/v1/auth/` and `/api/v1/clinic/billing/` must remain available during read-only/suspended states.