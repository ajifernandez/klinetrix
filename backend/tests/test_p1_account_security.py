from types import SimpleNamespace

from app.api.rgpd import _can_erase_patients
from app.core.permissions import has_perm


def _user(role, **kw):
    return SimpleNamespace(role=role, is_superuser=False, is_medical_professional=False, **kw)


def test_specialist_is_scoped_to_own_consultations():
    # payments.get_consultations scopes to own rows when earnings.own and not consultations.manage
    s = _user("specialist")
    assert has_perm(s, "earnings.own") and not has_perm(s, "consultations.manage")
    o = _user("owner")
    assert has_perm(o, "consultations.manage")


def test_it_admin_cannot_erase_patients():
    assert not _can_erase_patients(_user("it_admin"))
    assert not _can_erase_patients(_user("reception"))
    assert _can_erase_patients(_user("owner"))
    assert _can_erase_patients(_user("medical_admin"))


def test_postmark_webhook_fails_closed_without_secret(client, monkeypatch):
    monkeypatch.setattr("app.api.webhooks.WEBHOOK_SECRET", "")
    r = client.post("/api/v1/webhooks/postmark", json={"RecordType": "Delivery"})
    assert r.status_code == 403
