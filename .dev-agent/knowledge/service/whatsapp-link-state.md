# WhatsApp QR pairing and ready state

## Lifecycle

The multi-session manager receives separate events from `whatsapp-web.js`:

1. `qr`: show the temporary QR while the session is `connecting`.
2. `autenticado` (the manager's event mapped from `whatsapp-web.js` `authenticated`): the phone accepted the pairing. Immediately clear the QR and transition to `authenticating`; the QR is no longer needed, but the service is not ready to send messages yet.
3. `listo` (mapped from `ready`): transition to `connected`, record the connection time, and allow sends.

Do not treat `authenticated` as `connected`: the WhatsApp Web page may still be loading. The clinic UI should explain that the link was accepted and the server is completing startup, rather than displaying a QR or saying it is still preparing one.

## Timeouts and duplicate starts

- Keep a bounded timeout during both `connecting` and `authenticating`.
- When `authenticated` arrives, clear the QR and restart the timeout window to allow the `ready` event its own startup interval.
- If `ready` does not arrive before that deadline, clear the QR and report a connection error; do not claim the WhatsApp session is usable.
- Treat `authenticating` as an active session when handling another connect request or counting concurrent sessions, so polling or double-clicks do not launch a duplicate client.
- A send requested while authenticating must wait for `connected` or fail when the connection times out; never send before `ready`.

## Regression coverage

`infra/whatsapp-reminder/test/multi-session.test.js` verifies that the QR disappears immediately after authentication, the state stays `authenticating` beyond the original deadline after the timeout window is refreshed, and a missing `ready` eventually produces an error. Run the package suite with `npm run build:baileys && npm test`; the updater suite expects the generated, ignored Baileys bundle to exist.