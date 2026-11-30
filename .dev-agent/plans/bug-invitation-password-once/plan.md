# Bug: Invitation acceptance asks new users to set their password twice

**Status**: DONE (targeted tests passed; full suite timed out at 96%)
**Started**: 2026-11-30
**Last updated**: 2026-11-30
**Branch**: chore/telemed-invitation-password-once

## Symptom

A newly invited user enters their name and password while accepting the invitation, then is prompted to change the password again after logging in.

## Root Cause

`accept_clinic_invitation` creates a new `User` without setting `is_first_login=False`, so the model default remains true and `/auth/login` responds with `requires_password_change=True`.

## Affected Files

- `backend/app/api/memberships.py`: newly created invitees must be marked as having completed their initial password setup.
- `backend/tests/test_memberships.py`: cover invitation acceptance followed by login with the chosen password.

## Fix Plan

- [x] Add and run a failing regression for new-account invitation acceptance followed by login.
- [x] Commit the failing regression separately.
- [x] Apply the minimal fix to the new-user creation path only.
- [x] Run the regression and membership test module.
- [x] Run relevant auth tests and report broader validation.

## Regression Test

- File: `backend/tests/test_memberships.py`
- Name: `test_new_user_accepts_invitation_without_duplicate_membership`

## Notes / Dead Ends

- Existing accounts accepting a cross-clinic invitation must retain their current credentials and first-login state.
- The regression failed before the fix because the login response returned `requires_password_change=True`.
- After the fix, the regression passed; `test_memberships.py` passed 8/8 and `test_auth.py` passed 10/10.
- The complete backend suite collected 459 tests and reached 96% without a reported failure before the 1,200-second timeout.
- Flake8 reports extensive pre-existing line-length/import warnings in the affected modules; no unrelated formatting cleanup was applied.
- The pre-existing Postmark test changes in the previous work branch are unrelated and must not be included.