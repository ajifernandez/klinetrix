# Clinic invitation acceptance

- An invitation may target an email with no account or an existing global account. New invitees create their identity while accepting; existing users retain their credentials and receive a membership for the invited clinic.
- In `backend/app/models/membership.py`, the `User.after_insert` listener creates the initial membership from `User.clinic_id`. In the new-account invitation flow, this membership exists immediately after `db.flush()` and is the intended membership, not a pre-existing duplicate.
- When checking for an active membership conflict in `backend/app/api/memberships.py`, distinguish a just-created invitee from an existing account. Continue rejecting an existing account that already has an active membership in the invited clinic; do not weaken that duplicate guard globally.
- Keep regression coverage for both new-account acceptance and existing-account cross-clinic acceptance in `backend/tests/test_memberships.py`.