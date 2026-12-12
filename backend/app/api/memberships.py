"""Compatibility exports for the identity-owned membership API."""

from app.features.identity.api.memberships import (
    InvitationAccept,
    InvitationCreate,
    MembershipUpdate,
    accept_clinic_invitation,
    create_clinic_invitation,
    create_clinic_invitation_link,
    list_clinic_memberships,
    resend_clinic_invitation,
    revoke_clinic_invitation,
    router,
    update_clinic_membership,
)

__all__ = [
    "InvitationAccept",
    "InvitationCreate",
    "MembershipUpdate",
    "accept_clinic_invitation",
    "create_clinic_invitation",
    "create_clinic_invitation_link",
    "list_clinic_memberships",
    "resend_clinic_invitation",
    "revoke_clinic_invitation",
    "router",
    "update_clinic_membership",
]