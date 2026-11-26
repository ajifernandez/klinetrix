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
    assert _can_erase_patients(_user("admin"))  # legacy alias of medical_admin


def test_postmark_webhook_fails_closed_without_secret(client, monkeypatch):
    monkeypatch.setattr("app.api.webhooks.WEBHOOK_SECRET", "")
    r = client.post("/api/v1/webhooks/postmark", json={"RecordType": "Delivery"})
    assert r.status_code == 403


def test_specialist_consultations_and_payments_scoped_to_active_clinic(
    client, auth_headers, db_session, test_doctor, test_consultation, test_payment
):
    from datetime import datetime

    from app.models.clinic import Clinic
    from app.models.consultation import Consultation, Payment
    from app.models.membership import ClinicMembership

    test_doctor.license_number = "COL-1"  # response schema requires it
    other = Clinic(name="Otra clinica", slug="otra-clinica")
    db_session.add(other)
    db_session.commit()
    # Same professional is an active member of both clinics; the token context stays on the first
    db_session.add(ClinicMembership(user_id=test_doctor.id, clinic_id=other.id, role="specialist", status="active"))
    db_session.commit()
    foreign = Consultation(
        patient_id=test_consultation.patient_id, doctor_id=test_doctor.id, clinic_id=other.id,
        specialty="X", reason_for_visit="X", scheduled_at=datetime.utcnow(), status="confirmed",
    )
    db_session.add(foreign)
    db_session.commit()
    db_session.add(Payment(consultation_id=foreign.id, amount=10, currency="EUR", status="completed"))
    db_session.commit()

    cons = client.get("/api/v1/payments/consultations", headers=auth_headers)
    assert cons.status_code == 200
    assert [c["id"] for c in cons.json()] == [test_consultation.id]

    pays = client.get("/api/v1/payments/doctor/payments", headers=auth_headers)
    assert pays.status_code == 200
    assert [p["consultation_id"] for p in pays.json()] == [test_consultation.id]


def test_postmark_webhook_accepts_valid_secret(client, monkeypatch):
    monkeypatch.setattr("app.api.webhooks.WEBHOOK_SECRET", "s3cret")
    ok = client.post("/api/v1/webhooks/postmark", json={}, headers={"X-Postmark-Secret": "s3cret"})
    assert ok.status_code == 200
    bad = client.post("/api/v1/webhooks/postmark", json={}, headers={"X-Postmark-Secret": "nope"})
    assert bad.status_code == 403
