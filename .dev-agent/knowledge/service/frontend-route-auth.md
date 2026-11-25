# Frontend route authentication

- `frontend/components/auth/RouteAuthGuard.tsx` protects every route by default and verifies the stored access token through `GET /auth/me` before rendering private page content.
- Keep the public-route allowlist explicit and narrow. It includes the landing/contact/auth pages, public booking and clinic pages, legal/status pages, legacy login redirects, and the patient portal's `/portal`, `/portal/verify`, and `/portal/home` routes.
- The patient portal uses its own token and authentication flow. Do not protect those exact routes with the clinic/staff access token; avoid allowing every unknown `/portal/*` path.
- A failed session check redirects to `/login`; a network error keeps the token and shows a retry message rather than logging the user out.
- This client-side guard controls navigation and avoids rendering private screens before session validation. Every API endpoint must still enforce backend authentication, tenant isolation, and RBAC.
- Add Cypress coverage for representative private routes (`/change-password`, `/admin/settings`, `/superadmin`) and public-route exceptions. The root layout renders the guard, so new routes are private unless deliberately added to the allowlist.