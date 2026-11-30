"""Request-scoped view of a global user inside one clinic membership."""


class AuthenticatedUser:
    """Expose clinic-specific fields without mutating the global User row."""

    def __init__(
        self,
        identity,
        membership=None,
        clinic=None,
        role_override=None,
        clinic_id_override=None,
        support_access_session_id=None,
    ):
        object.__setattr__(self, "_identity", identity)
        object.__setattr__(self, "_membership", membership)
        object.__setattr__(self, "_clinic", clinic)
        object.__setattr__(self, "_role_override", role_override)
        object.__setattr__(self, "_clinic_id_override", clinic_id_override)
        object.__setattr__(self, "_support_access_session_id", support_access_session_id)

    @property
    def membership(self):
        return self._membership

    @property
    def membership_id(self):
        return self._membership.id if self._membership else None

    @property
    def clinic_id(self):
        if self._clinic_id_override is not None:
            return self._clinic_id_override
        return self._membership.clinic_id if self._membership else None

    @property
    def clinic(self):
        return self._clinic

    @property
    def role(self):
        if self._role_override is not None:
            return self._role_override
        return self._membership.role if self._membership else self._identity.role

    @property
    def is_superuser(self):
        return bool(self._identity.is_superuser) and self._clinic_id_override is None

    @property
    def support_access(self):
        return self._support_access_session_id is not None

    @property
    def support_access_session_id(self):
        return self._support_access_session_id

    @property
    def commission_pct(self):
        return self._membership.commission_pct if self._membership else self._identity.commission_pct

    @property
    def ical_token(self):
        return self._membership.ical_token if self._membership else None

    @ical_token.setter
    def ical_token(self, value):
        if self._membership:
            self._membership.ical_token = value

    @property
    def is_medical_professional(self):
        if self._membership:
            return self._membership.is_medical_professional or self._membership.role in {"specialist", "medical_admin"}
        return bool(self._identity.is_medical_professional)

    def __getattr__(self, name):
        return getattr(self._identity, name)

    def __setattr__(self, name, value):
        if name == "role" and self._role_override is not None:
            object.__setattr__(self, "_role_override", value)
            return
        if name in {"role", "commission_pct", "ical_token"} and self._membership:
            setattr(self._membership, name, value)
            return
        setattr(self._identity, name, value)
