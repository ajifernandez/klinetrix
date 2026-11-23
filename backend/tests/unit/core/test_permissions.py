"""Tests for the role-permission matrix and helpers."""
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.core.permissions import (
    ALL_PERMS,
    ROLE_PERMS,
    ROLES,
    clinic_scoped,
    ensure_same_clinic,
    has_perm,
    home_for,
    perms_for,
    require_perm,
    require_role,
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

    def test_owner_redirects_to_admin(self):
        user = FakeUser(role="owner")
        assert home_for(user) == "/admin"

    def test_medical_admin_redirects_to_admin(self):
        user = FakeUser(role="medical_admin")
        assert home_for(user) == "/admin"

    def test_admin_legacy_redirects_to_admin(self):
        user = FakeUser(role="admin")
        assert home_for(user) == "/admin"

    def test_administration_redirects_to_admin(self):
        user = FakeUser(role="administration")
        assert home_for(user) == "/admin"

    def test_reception_redirects_to_admin(self):
        user = FakeUser(role="reception")
        assert home_for(user) == "/admin"

    def test_specialist_redirects_to_doctor(self):
        user = FakeUser(role="specialist")
        assert home_for(user) == "/doctor"

    def test_medical_professional_redirects_to_doctor(self):
        # is_medical_professional only affects redirect when role is NOT in admin list
        user = FakeUser(role="unknown", is_medical_professional=True)
        assert home_for(user) == "/doctor"

    def test_unknown_role_redirects_to_root(self):
        user = FakeUser(role="unknown")
        assert home_for(user) == "/"


class TestHasPerm:
    def test_specialist_has_clinical_read(self):
        assert has_perm(FakeUser(role="specialist"), "clinical.read")

    def test_specialist_has_clinical_write(self):
        assert has_perm(FakeUser(role="specialist"), "clinical.write")

    def test_specialist_has_consultations_own(self):
        assert has_perm(FakeUser(role="specialist"), "consultations.own")

    def test_specialist_cannot_manage_consultations(self):
        assert not has_perm(FakeUser(role="specialist"), "consultations.manage")

    def test_reception_can_read_patients(self):
        assert has_perm(FakeUser(role="reception"), "patients.read")

    def test_reception_can_write_patients(self):
        assert has_perm(FakeUser(role="reception"), "patients.write")

    def test_reception_cannot_access_clinical(self):
        assert not has_perm(FakeUser(role="reception"), "clinical.read")

    def test_administration_has_billing(self):
        assert has_perm(FakeUser(role="administration"), "billing.view")
        assert has_perm(FakeUser(role="administration"), "billing.manage")

    def test_owner_has_all_perms(self):
        user = FakeUser(role="owner")
        for perm in ALL_PERMS:
            assert has_perm(user, perm), f"owner should have {perm}"

    def test_nonexistent_role_has_no_perms(self):
        user = FakeUser(role="nonexistent")
        assert not has_perm(user, "patients.read")

    def test_none_role_has_no_perms(self):
        user = FakeUser(role=None)
        assert not has_perm(user, "patients.read")


class TestRequireRole:
    def test_allowed_role_passes(self):
        user = FakeUser(role="it_admin")
        dep = require_role(["it_admin", "superuser"])
        result = dep(user=user)
        assert result is user

    def test_superuser_bypasses(self):
        user = FakeUser(role="specialist", is_superuser=True)
        dep = require_role(["it_admin"])
        result = dep(user=user)
        assert result is user

    def test_disallowed_role_raises_403(self):
        user = FakeUser(role="specialist")
        dep = require_role(["it_admin", "superuser"])
        with pytest.raises(HTTPException) as exc_info:
            dep(user=user)
        assert exc_info.value.status_code == 403

    def test_empty_role_raises_403(self):
        user = FakeUser(role="")
        dep = require_role(["it_admin"])
        with pytest.raises(HTTPException) as exc_info:
            dep(user=user)
        assert exc_info.value.status_code == 403

    def test_none_role_raises_403(self):
        user = FakeUser(role=None)
        dep = require_role(["it_admin"])
        with pytest.raises(HTTPException) as exc_info:
            dep(user=user)
        assert exc_info.value.status_code == 403


class TestRequirePerm:
    def test_user_with_perm_passes(self):
        user = FakeUser(role="specialist")
        dep = require_perm("clinical.read")
        result = dep(user=user)
        assert result is user

    def test_user_without_perm_raises_403(self):
        user = FakeUser(role="specialist")
        dep = require_perm("billing.manage")
        with pytest.raises(HTTPException) as exc_info:
            dep(user=user)
        assert exc_info.value.status_code == 403

    def test_any_perm_matches(self):
        user = FakeUser(role="specialist")
        dep = require_perm("billing.manage", "clinical.read")
        result = dep(user=user)
        assert result is user

    def test_superuser_passes_any_perm(self):
        user = FakeUser(role="reception", is_superuser=True)
        dep = require_perm("billing.manage")
        result = dep(user=user)
        assert result is user


class TestClinicScoped:
    def test_superuser_sees_all(self):
        user = FakeUser(role="it_admin", is_superuser=True)
        mock_query = MagicMock()
        result = clinic_scoped(mock_query, MagicMock(), user)
        assert result is mock_query
        mock_query.filter.assert_not_called()

    def test_non_superuser_filters_by_clinic(self):
        user = FakeUser(role="specialist", is_superuser=False)
        user.clinic_id = 5
        mock_query = MagicMock()
        mock_model = MagicMock()
        result = clinic_scoped(mock_query, mock_model, user)
        mock_query.filter.assert_called_once()
        assert result is not mock_query


class TestEnsureSameClinic:
    def test_none_object_raises_404(self):
        user = FakeUser(role="specialist")
        with pytest.raises(HTTPException) as exc_info:
            ensure_same_clinic(None, user)
        assert exc_info.value.status_code == 404

    def test_matching_clinic_passes(self):
        user = FakeUser(role="specialist", is_superuser=False)
        user.clinic_id = 5
        obj = MagicMock()
        obj.clinic_id = 5
        result = ensure_same_clinic(obj, user)
        assert result is obj

    def test_mismatched_clinic_raises_404(self):
        user = FakeUser(role="specialist", is_superuser=False)
        user.clinic_id = 5
        obj = MagicMock()
        obj.clinic_id = 99
        with pytest.raises(HTTPException) as exc_info:
            ensure_same_clinic(obj, user)
        assert exc_info.value.status_code == 404

    def test_superuser_ignores_clinic_mismatch(self):
        user = FakeUser(role="it_admin", is_superuser=True)
        obj = MagicMock()
        obj.clinic_id = 99
        result = ensure_same_clinic(obj, user)
        assert result is obj

    def test_object_with_none_clinic_id_passes_for_superuser(self):
        user = FakeUser(role="it_admin", is_superuser=True)
        obj = MagicMock()
        obj.clinic_id = None
        result = ensure_same_clinic(obj, user)
        assert result is obj
