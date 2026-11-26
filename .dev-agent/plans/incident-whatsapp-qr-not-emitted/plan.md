# Incident: WhatsApp QR is not emitted

**Status**: FIX VALIDATED IN ISOLATION — NOT DEPLOYED
**Started**: 2026-11-25
**Branch**: `bug/PLTX-20261125181700/whatsapp-webjs-login-qr`

## Symptom

The clinic WhatsApp screen remains on “Preparando el código QR…” and may show “Bad Gateway”.

## Root Cause

WhatsApp Web build `2.3000.1056332094` redirects unauthenticated sessions to `/login/`, where `WAWebSocketModel` is unavailable. `whatsapp-web.js` `1.34.8` waits for that module, times out after 30 seconds, and never emits `qr`. This matches upstream issue [#201988](https://github.com/wwebjs/whatsapp-web.js/issues/201988).

## Evidence

- The internal WhatsApp service responded successfully; Chromium launched and reached WhatsApp Web.
- A separate, sessionless Chromium check confirmed `/login/`, version `2.3000.1056332094`, the QR DOM element present, and `WAWebSocketModel` absent.
- Logs showed `ModuleError: Requiring module ... with unresolved dependencies`, followed by the 30-second injection timeout.
- A fresh, isolated Chromium session using the candidate upstream fix returned `state=connecting` with a QR present; the code was not scanned.

## Fix Under Test

- `infra/whatsapp-reminder/package.json` and `package-lock.json` pin the immutable commit `882ba8fd451bfb79c54101e621df37653cefdc76` from upstream PR [#201994](https://github.com/wwebjs/whatsapp-web.js/pull/201994), which detects login readiness from the QR/chat DOM instead of `WAWebSocketModel`.
- The PR is still open; review its status and replace this pin with an official release or reviewed patch before treating it as a long-term dependency.

## Validation and Safety

- `npm test` passed after generating the ignored Baileys bundle required by `test/update.test.js`.
- The WhatsApp Docker image built successfully from the pinned HTTPS archive.
- A disposable container with an empty temporary session emitted a QR; it was stopped and removed without scanning the code or touching clinic 1's session.
- No production container, persistent volume, database, or clinic session was changed. Do not deploy/restart the WhatsApp service until the candidate fix is reviewed and deployment is approved.

## Next Steps

1. Recheck whether PR #201994 has been merged or superseded by an official `whatsapp-web.js` release.
2. After approval, rebuild/recreate only the WhatsApp service while preserving `whatsapp_clinic_sessions` and the existing encryption key.
3. Verify clinic 1 receives a new QR, then confirm normal linking from the clinic UI.