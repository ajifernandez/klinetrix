"""Compatibility exports for membership queries moved to identity."""

from app.features.identity.memberships import (
    active_memberships,
    clinical_membership_filter,
    ensure_legacy_memberships,
    resolve_active_membership,
)

__all__ = [
    "active_memberships",
    "clinical_membership_filter",
    "ensure_legacy_memberships",
    "resolve_active_membership",
]