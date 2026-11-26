# Bug: QR remains visible after WhatsApp is linked

**Status**: DONE — FIXED AND TESTED LOCALLY
**Started**: 2026-11-26
**Last updated**: 2026-11-26
**Branch**: `bug/PLTX-20261126054000/whatsapp-link-state`

## Symptom

After scanning the QR, the clinic screen keeps displaying it and eventually reports that the connection took too long.

## Root Cause

`whatsapp-web.js` emits `authenticated` as soon as the QR pairing is accepted and emits `ready` later, but the multi-session manager ignores `authenticated`; it keeps the QR visible and only transitions out of `connecting` on `ready` or the connection timeout.

## Affected Files

- `infra/whatsapp-reminder/multi-session-manager.js`: handle the authenticated intermediate state, clear the QR, and keep a timeout active until `ready`.
- `frontend/app/admin/whatsapp/page.tsx`: show a clear pairing-confirmed/loading state instead of the QR preparation message.
- `infra/whatsapp-reminder/test/multi-session.test.js`: cover QR removal after authentication and timeout behavior if readiness never arrives.

## Fix Plan

- [x] Add a regression test for QR removal after `authenticated` and the still-active timeout.
- [x] Confirm the regression fails before the fix.
- [x] Add an `authenticating` state to the session manager and clinic UI.
- [x] Run WhatsApp multi-session and package tests.
- [x] Review the diff and preserve all unrelated worktree changes.

## Regression Test

- File: `infra/whatsapp-reminder/test/multi-session.test.js`
- Scenario: a client emits `qr`, then `autenticado`, but never emits `listo`; the QR is cleared immediately, the state becomes `authenticating`, then the connection timeout produces `error`.

## Notes / Dead Ends

- The active worktree contains pre-existing dependency changes and an untracked backend journal file; do not stage or modify them.
- No production session has been scanned, restarted, disconnected, or deleted during diagnosis.
- `npm test` passed; its optional Chromium screenshot check was skipped because Chromium is not installed. TypeScript compilation and `git diff --check` passed.
- No commit, push, or deployment was performed.