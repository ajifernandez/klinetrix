# SaaS payment failure and access lifecycle

Last validated: 2026-12-03

## Payment model

Telemed creates and charges its own SaaS invoices. It uses off-session Stripe `PaymentIntent`s through `charge_invoice()`; it does not rely on Stripe Billing subscription retry rules. `run_billing()` owns the retry schedule, and Stripe's response is recorded as an `InvoicePaymentAttempt`.

## Stripe API compatibility and card-data safety

- Hosted card setup uses a Checkout Session in `setup` mode and `allowed_payment_method_types=["card"]`; the browser sends card details directly to Stripe.
- The demo SetupIntent and SaaS off-session PaymentIntent use `automatic_payment_methods={"enabled": True, "allow_redirects": "never"}` and a return URL from `PUBLIC_APP_URL`. This avoids redirect-based methods while satisfying Stripe's server-side confirmation requirement. Do not send the obsolete `payment_method_types` parameter to newer API versions.
- Stripe SDK `CardError.error.payment_intent` may be a resource object, not a plain dictionary. Read its `id` through a mapping check or object attribute; do not assume `.get()` is available.
- Tests must use Stripe test tokens/PaymentMethod IDs (for example `tok_visa` and `pm_card_chargeCustomerFail`). Never send a full PAN or CVC to the backend or Stripe API. Keep payment validation in an isolated clinic, and remove its invoices, attempts, customer, and PaymentMethods afterward.
- A safe SaaS billing smoke test should verify SetupIntent, invoice generation/numbering, one successful off-session charge, a credit-note refund, a declined attempt, webhook acknowledgements, and cleanup. Avoid running the global `run_billing()` job in a populated database for an isolated test.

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
- `backend/tests/test_stripe_checkout_api_version.py` covers current Checkout/PaymentIntent request fields and Stripe SDK decline-object handling.
- Manual Stripe test-mode validation on 2026-12-03 exercised a synthetic SaaS invoice, a successful charge/refund, two declined attempts, and successful webhook acknowledgements; no PAN/CVC was sent and temporary database/customer records were removed.
- `backend/tests/test_db_migrate.py` checks the startup schema compatibility column.
- When changing this policy, validate the API middleware allowlist carefully: `/api/v1/auth/` and `/api/v1/clinic/billing/` must remain available during read-only/suspended states.