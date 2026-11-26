"""Request-scoped view of a global user inside one clinic membership."""


class AuthenticatedUser:
    """Expose clinic-specific fields without mutating the global User row."""

    def __init__(self, identity, membership=None, clinic=None):
        object.__setattr__(self, "_identity", identity)
        object.__setattr__(self, "_membership", membership)
        object.__setattr__(self, "_clinic", clinic)

    @property
    def membership(self):
        return self._membership

    @property
    def membership_id(self):
        return self._membership.id if self._membership else None

    @property
    def clinic_id(self):
        return self._membership.clinic_id if self._membership else None

    @property
    def clinic(self):
        return self._clinic

    @property
    def role(self):
        return self._membership.role if self._membership else self._identity.role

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
        if name in {"role", "commission_pct", "ical_token"} and self._membership:
            setattr(self._membership, name, value)
            return
        setattr(self._identity, name, value)
