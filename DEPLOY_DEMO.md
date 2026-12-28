# Klinetrix demo deployment (OCI Always Free)

This is an isolated showcase configuration, not a production or clinical deployment. Use only synthetic data; do not enter real patient information. Oracle's free compute has limited capacity and may reclaim idle instances. Confirm the current Always Free quota in the OCI console and do not create or upgrade to paid resources.

The selected setup is an OCI Ampere A1 VM with Docker Compose and a Cloudflare Tunnel. The tunnel exposes only Nginx; the backend, PostgreSQL, Redis and RabbitMQ have no public ports. The demo overlay disables video, WhatsApp and local backups to reduce the footprint. Cloudflare Tunnel requires a Cloudflare-managed hostname and a tunnel token.

## 1. Create the free VM

In OCI, create an Always Free-eligible ARM VM in your home region. Select a current Ubuntu ARM64 image and stay within the Always Free compute and storage quotas shown in the console; if the shape is unavailable, wait rather than selecting a paid shape. OCI may require card verification and can place a temporary authorization hold. Free-tier resources can be reclaimed when idle, so this is not an uptime guarantee.

Install Docker Engine and the Compose plugin using Docker's official Ubuntu instructions. Restrict SSH access to your own IP. Do not add inbound rules for ports 80, 443, 8080, 5432, 6379, 5672 or 8000: the Cloudflare Tunnel makes an outbound connection and handles public ingress.

## 2. Create the tunnel

In the Cloudflare dashboard, create a remotely managed tunnel and add a public hostname such as `demo.klinetrix.es` whose service is `http://nginx:80`. Save its tunnel token directly on the VM in `.env`; do not paste it into Git, logs or this chat. The hostname must be in a zone managed by that Cloudflare account.

## 3. Prepare the checkout and configuration

The demo configuration and beta banner are published on `feat/email-verification`. The earlier PR #188 was merged before this commit, so these changes are not in `main`; deploy this branch or merge it through a separate PR first. For the private repository, use a read-only GitHub deploy key as described in `DEPLOY.md`.

From the repository root on the VM:

```sh
cp .env.demo.example .env
chmod 600 .env
```

Edit `.env` on the VM. Replace **every** `CHANGE_ME_` and `REPLACE_WITH_` value. Generate distinct secrets for PostgreSQL, RabbitMQ and `SECRET_KEY` (for example, `openssl rand -hex 32`); generate a Fernet key with `python3 -c 'import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'`. Keep the encryption key backed up securely; changing it later makes encrypted fields unreadable.

Set the real Cloudflare tunnel token, the correct legal/support details, a Postmark server token and verified sender, and the matching Turnstile site/secret keys for the demo hostname. Production signup intentionally fails closed unless email and Turnstile are configured. Keep `PAYMENTS_ENABLED=0`; never use live Stripe credentials for this beta.

Before starting, verify no placeholders remain:

```sh
if grep -Eq 'CHANGE_ME_|REPLACE_WITH_' .env; then
  echo 'Complete all placeholders in .env before deploying.'
  exit 1
fi
```

## 4. Start and verify

The database is new, so follow the clean-install instructions in `DEPLOY.md`; keep `AUTO_CREATE_TABLES=1`. Validate and start the core services:

```sh
docker compose --env-file .env -f compose.yaml -f compose.demo.yaml config --quiet
docker compose --env-file .env -f compose.yaml -f compose.demo.yaml up -d --build
docker compose --env-file .env -f compose.yaml -f compose.demo.yaml ps
curl -fsS https://demo.klinetrix.es/api/health
curl -fsS https://demo.klinetrix.es/api/v1/version/
```

Keep the `video`, `livekit`, `whatsapp` and `maintenance` profiles disabled for the free demo. Do not expose the VM's Docker ports in the OCI security list. Treat demo data as disposable; the free VM does not provide production-grade backups or availability. To stop the stack without deleting its volumes, use the same Compose files with `down` (do not add `-v` unless you deliberately want to erase the database).