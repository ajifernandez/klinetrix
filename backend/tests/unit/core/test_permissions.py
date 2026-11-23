"""Tests for the role-permission matrix and helpers."""
from app.core.permissions import (
    ALL_PERMS,
    ROLE_PERMS,
    ROLES,
    has_perm,
    home_for,
    perms_for,
)


class FakeUser:
    """Minimal user-like object for permission tests."""

    def __init__(
        self, role="specialist", is_superuser=False,
        is_medical_professional=False,
    ):
        self.role = role
        self.is_superuser = is_superuser
        self.is_medical_professional = is_medical_professional


class TestRolePermsMatrix:
    """Every role in ROLES must have perms in ROLE_PERMS."""

    def test_all_roles_have_perms(self):
        for role in ROLES:
            perms = ROLE_PERMS.get(role, set())
            assert len(perms) > 0, (
                f"Role '{role}' has no permissions (orphan)"
            )
            assert perms.issubset(ALL_PERMS), (
                f"Role '{role}' has unknown perms: {perms - ALL_PERMS}"
            )

    def test_it_admin_has_perms(self):
        """Regression: it_admin was created in seed scripts but had 0 permissions."""
        assert "it_admin" in ROLE_PERMS, "it_admin role missing from ROLE_PERMS"
        assert len(ROLE_PERMS["it_admin"]) > 0, "it_admin has no permissions"

    def test_it_admin_in_roles_list(self):
        assert "it_admin" in ROLES, "it_admin should be in the ROLES list"

    def test_it_admin_has_staff_manage(self):
        assert has_perm(FakeUser(role="it_admin"), "staff.manage")

    def test_it_admin_has_settings_manage(self):
        assert has_perm(FakeUser(role="it_admin"), "settings.manage")

    def test_it_admin_has_audit_view(self):
        assert has_perm(FakeUser(role="it_admin"), "audit.view")

    def test_it_admin_has_monitoring_view(self):
        assert has_perm(FakeUser(role="it_admin"), "monitoring.view")

    def test_it_admin_has_subscription_view(self):
        assert has_perm(FakeUser(role="it_admin"), "subscription.view")

    def test_it_admin_cannot_access_patients(self):
        assert not has_perm(FakeUser(role="it_admin"), "patients.read")
        assert not has_perm(FakeUser(role="it_admin"), "patients.write")

    def test_it_admin_cannot_access_clinical(self):
        assert not has_perm(FakeUser(role="it_admin"), "clinical.read")
        assert not has_perm(FakeUser(role="it_admin"), "clinical.write")

    def test_it_admin_cannot_manage_billing(self):
        assert not has_perm(FakeUser(role="it_admin"), "billing.view")
        assert not has_perm(FakeUser(role="it_admin"), "billing.manage")

    def test_it_admin_cannot_manage_consultations(self):
        assert not has_perm(FakeUser(role="it_admin"), "consultations.manage")
        assert not has_perm(FakeUser(role="it_admin"), "consultations.own")


class TestPermsFor:
    def test_superuser_bypasses_role(self):
        """is_superuser=True grants ALL_PERMS regardless of role."""
        user = FakeUser(role="it_admin", is_superuser=True)
        assert perms_for(user) == set(ALL_PERMS)

    def test_it_admin_without_superuser_gets_role_perms(self):
        """it_admin without is_superuser gets its ROLE_PERMS entry, not empty set."""
        user = FakeUser(role="it_admin", is_superuser=False)
        perms = perms_for(user)
        assert perms == ROLE_PERMS["it_admin"]
        assert len(perms) > 0

    def test_medical_professional_flag_adds_specialist_perms(self):
        user = FakeUser(role="it_admin", is_medical_professional=True)
        perms = perms_for(user)
        assert "clinical.read" in perms
        assert "clinical.write" in perms


class TestHomeFor:
    def test_it_admin_redirects_to_admin(self):
        user = FakeUser(role="it_admin")
        assert home_for(user) == "/admin"

    def test_it_admin_superuser_redirects_to_superadmin(self):
        user = FakeUser(role="it_admin", is_superuser=True)
        assert home_for(user) == "/superadmin"
