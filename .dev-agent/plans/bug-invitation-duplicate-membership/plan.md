# Bug: New invite acceptance reports an existing membership

**Status**: DONE (targeted checks passed; full suite timed out)
**Started**: 2026-11-26
**Last updated**: 2026-11-26
**Branch**: chore/telemed-invitation-duplicate-membership

## Symptom

Accepting a clinic invitation for a new email fails with `La cuenta ya pertenece a esta clínica`.

## Root Cause

The invitation handler creates the new user with the target `clinic_id`; the `User.after_insert` listener creates an active membership before the handler's duplicate-membership check, which mistakes that newly created membership for a pre-existing one.

## Affected Files

- `backend/app/api/memberships.py`: acceptance logic must distinguish the membership created for this new invitee from an existing active membership.
- `backend/tests/test_memberships.py`: missing regression for accepting an invitation as a new account.

## Fix Plan

- [x] Add and run a failing regression test for new-account invitation acceptance.
- [x] Commit the failing test separately.
- [x] Apply the minimal acceptance-handler fix.
- [x] Run the regression and membership test module.
- [x] Run wider backend checks; record the full-suite timeout and existing lint debt.

## Regression Test

- File: `backend/tests/test_memberships.py`
- Name: `test_new_user_accepts_invitation_without_duplicate_membership`

## Notes / Dead Ends

- The existing-user cross-clinic invitation test does not cover the new-user path that triggers the SQLAlchemy `after_insert` membership hook.
- The regression reproduced the reported HTTP 409 before the fix.
- `pytest tests/test_memberships.py`: 5 passed; `pytest tests/unit/core/test_permissions.py`: 52 passed.
- The full backend suite (348 tests) timed out after 1,200 seconds at 95%; no failures appeared in the completed output, and the permission module passed independently.
- `py_compile` and `git diff --check` passed. Full-file Black/Flake8 checks report existing formatting/import warnings outside this change; no broad formatting cleanup was applied.
- Preserve unrelated local theme changes in this worktree; do not include them in the bug commits.