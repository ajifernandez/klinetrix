# Cypress E2E

Run the local stack first, then execute from `frontend/`:

```bash
STRIPE_SECRET_KEY= docker compose -f ../compose.yaml up -d --force-recreate backend frontend
npx cypress run
```

The empty `STRIPE_SECRET_KEY` makes the backend select `FakeGateway`, so the suite does not call Stripe. Restore the configured test gateway afterwards with `docker compose -f ../compose.yaml up -d --force-recreate backend`.

The default base URL is `http://localhost:8080`; `CYPRESS_BASE_URL` may point to a private LAN address. The configuration refuses public hosts. Each run creates a `qa_e2e_<run-id>_` clinic and uses `example.com` fixture addresses. At `after:run`, a backend-side cleanup removes only records reachable from accounts and clinics matching that exact run prefix. It never calls the global Super Admin reset endpoint or deletes existing clinics.

No live payment or email is triggered. The suite inserts a prefixed Super Admin fixture directly into the isolated tenant database, without using or changing real administrator credentials. Privileged tests mutate only the isolated E2E tenant.

The role fixtures are inserted directly into the isolated tenant by `provision_e2e_roles.py` to avoid sending credentials through an external mail provider; their login and API permissions are exercised through the real application.