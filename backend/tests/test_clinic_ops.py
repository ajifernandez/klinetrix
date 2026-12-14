"""Multi-tenant isolation, role permissions, add-ons, SaaS billing and clinic invoicing."""
import json
import secrets
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.orm import object_session

from app.core.security import create_access_token
from app.models.addon import Addon, ClinicAddon
from app.models.clinic import Clinic, ClinicWorkstationSession
from app.models.consultation import Consultation, Payment
from app.models.extras import WhatsappMessageJob
from app.messaging.models import OutboxEvent
from app.models.insurance import Insurance
from app.models.clinic_ops import InsuranceProvider, PatientInvoice
from app.models.plan import Plan
from app.models.user import Patient, User
from app.services import reminder
from app.services.billing import addon_charges, calculate_monthly_bill


def mk_user(db, email, role, clinic, **kw):
    u = User(
        email=email, full_name=email.split("@")[0], hashed_password="x", role=role,
        clinic_id=clinic.id if clinic else None, is_active=True, is_first_login=False, **kw,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def H(u):
    claims = {"sub": str(u.id)}
    db = object_session(u)
    if u.clinic_id and db:
        from app.services.workstation_sessions import reserve_workstation_session

        workstation = reserve_workstation_session(db, u, secrets.token_hex(16))
        claims["workstation_session"] = workstation.session_key
        db.commit()
    return {"Authorization": f"Bearer {create_access_token(claims)}"}


@pytest.fixture()
def world(db_session):
    db = db_session
    plan = Plan(name="T", monthly_price=Decimal("100"), included_users=2, excess_user_price=Decimal("5"),
                consultations_limit=0, doctors_limit=1, excess_doctor_price=Decimal("30"))
    db.add(plan)
    db.flush()
    a = Clinic(name="A", slug="a", plan_id=plan.id, status="active", invoice_prefix="A")
    b = Clinic(name="B", slug="b", plan_id=plan.id, status="active")
    a.billable_workstations = 1000
    b.billable_workstations = 1000
    db.add_all([a, b])
    db.commit()
    w = {"db": db, "plan": plan, "a": a, "b": b}
    w["owner_a"] = mk_user(db, "owner@a.es", "owner", a)
    w["recep_a"] = mk_user(db, "recep@a.es", "reception", a)
    w["doc_a"] = mk_user(db, "doc@a.es", "specialist", a, is_medical_professional=True, commission_pct=Decimal("50"))
    w["doc_b"] = mk_user(db, "doc@b.es", "specialist", b, is_medical_professional=True)
    w["owner_b"] = mk_user(db, "owner@b.es", "owner", b)
    w["pat_a"] = Patient(full_name="Ana A", email="ana@a.es", phone="600000001", clinic_id=a.id)
    w["pat_b"] = Patient(full_name="Beto B", email="beto@b.es", phone="600000002", clinic_id=b.id)
    db.add_all([w["pat_a"], w["pat_b"]])
    db.commit()
    return w


def enable(db, clinic, code, **kw):
    """Switch an add-on on for a clinic (creating the catalog row if needed)."""
    if not db.query(Addon).filter(Addon.code == code).first():
        db.add(Addon(code=code, name=code, monthly_price=Decimal("10")))
        db.flush()
    db.add(ClinicAddon(clinic_id=clinic.id, addon_code=code, enabled=True, **kw))
    db.commit()


def test_public_addon_catalog_contains_only_sellable_released_products(client, world):
    db = world["db"]
    db.add_all([
        Addon(code="online_booking", name="Reserva online", monthly_price=Decimal("19"),
              is_active=True, released=True),
        Addon(code="waiting_room", name="Sala de espera virtual", monthly_price=Decimal("19"),
              is_active=True, released=True),
        Addon(code="lab_integration", name="Resultados de laboratorio", monthly_price=Decimal("49"),
              is_active=True, released=True),
        Addon(code="medical_imaging", name="Adjuntos de imagen clínica", monthly_price=Decimal("59"),
              is_active=True, released=True),
        Addon(code="calendar_sync", name="Calendario iCal privado", monthly_price=Decimal("9"),
              is_active=True, released=True),
        Addon(code="video_consultation", name="Videoconsulta", monthly_price=Decimal("35"),
              is_active=True, released=False),
        Addon(code="e_signature", name="Firma electrónica", monthly_price=Decimal("19"),
              is_active=True, released=True),
        Addon(code="insurer_gateway", name="Pasarela", monthly_price=Decimal("59"),
              is_active=False, released=False),
    ])
    db.commit()

    response = client.get("/api/v1/addons/catalog")

    assert response.status_code == 200
    catalog = {item["code"]: item for item in response.json()}
    assert set(catalog) == {"online_booking"}
    assert catalog["online_booking"]["monthly_price"] == 19


def test_trial_access_and_subscription_only_include_released_addons(client, world):
    db = world["db"]
    world["a"].status = "trial"
    db.add_all([
        Addon(code="calendar_sync", name="Agenda iCal", monthly_price=Decimal("9"),
              is_active=True, released=True),
        Addon(code="waiting_room", name="Sala de espera virtual", monthly_price=Decimal("19"),
              is_active=True, released=True),
        Addon(code="lab_integration", name="Resultados de laboratorio", monthly_price=Decimal("49"),
              is_active=True, released=True),
        Addon(code="medical_imaging", name="Adjuntos de imagen clínica", monthly_price=Decimal("59"),
              is_active=True, released=True),
        Addon(code="video_consultation", name="Videoconsulta", monthly_price=Decimal("35"),
              is_active=True, released=False),
        Addon(code="e_signature", name="Firma electrónica", monthly_price=Decimal("19"),
              is_active=True, released=True),
    ])
    db.flush()
    db.add_all([
        ClinicAddon(clinic_id=world["a"].id, addon_code=code, enabled=True)
        for code in ("waiting_room", "lab_integration", "medical_imaging", "e_signature")
    ])
    db.commit()
    enable(db, world["a"], "calendar_sync")

    from app.core.permissions import clinic_has_addon, enabled_addons

    assert clinic_has_addon(db, world["a"].id, "calendar_sync") is False
    for code in ("waiting_room", "lab_integration", "medical_imaging"):
        assert clinic_has_addon(db, world["a"].id, code) is False
    assert clinic_has_addon(db, world["a"].id, "video_consultation") is False
    assert clinic_has_addon(db, world["a"].id, "e_signature") is False
    for code in ("calendar_sync", "waiting_room", "lab_integration", "medical_imaging"):
        assert code not in enabled_addons(db, world["a"].id)
    assert "video_consultation" not in enabled_addons(db, world["a"].id)
    assert "e_signature" not in enabled_addons(db, world["a"].id)

    response = client.get("/api/v1/clinic/subscription", headers=H(world["owner_a"]))
    assert response.status_code == 200
    addons = {item["code"]: item for item in response.json()["addons"]}
    for code in ("calendar_sync", "waiting_room", "lab_integration", "medical_imaging"):
        assert code not in addons
    assert "video_consultation" not in addons
    assert "e_signature" not in addons
    assert response.json()["estimate"]["addons_charges"] == 0


def test_superadmin_cannot_activate_retired_or_unreleased_addons(client, world):
    db = world["db"]
    db.add_all([
        Addon(code="insurer_gateway", name="Pasarela", monthly_price=Decimal("59"),
              is_active=False, released=False),
        Addon(code="video_consultation", name="Videoconsulta", monthly_price=Decimal("35"),
              is_active=True, released=False),
        Addon(code="e_signature", name="Firma electrónica", monthly_price=Decimal("19"),
              is_active=True, released=True),
        Addon(code="waiting_room", name="Sala de espera virtual", monthly_price=Decimal("19"),
              is_active=True, released=True),
        Addon(code="lab_integration", name="Resultados de laboratorio", monthly_price=Decimal("49"),
              is_active=True, released=True),
        Addon(code="medical_imaging", name="Adjuntos de imagen clínica", monthly_price=Decimal("59"),
              is_active=True, released=True),
        Addon(code="calendar_sync", name="Calendario iCal privado", monthly_price=Decimal("9"),
              is_active=True, released=True),
    ])
    db.commit()
    admin = mk_user(db, "platform@telemed.test", "it_admin", None, is_superuser=True)

    for code in (
        "insurer_gateway", "video_consultation", "e_signature", "waiting_room",
        "lab_integration", "medical_imaging", "calendar_sync",
    ):
        response = client.put(
            f"/api/v1/platform/clinics/{world['a'].id}/addons/{code}",
            headers=H(admin),
            json={"enabled": True},
        )
        assert response.status_code == 409
        assert db.query(ClinicAddon).filter_by(
            clinic_id=world["a"].id, addon_code=code
        ).first() is None
        response = client.put(
            f"/api/v1/platform/clinics/{world['a'].id}/configuration",
            headers=H(admin),
            json={"addons": [{"code": code, "enabled": True}]},
        )
        assert response.status_code == 409


def test_addon_catalog_seed_retires_hidden_products_and_unsupported_products(world, monkeypatch):
    db = world["db"]
    calendar = Addon(code="calendar_sync", name="Calendarios", monthly_price=Decimal("11"),
                     pricing_model="per_user", is_active=True, released=True)
    waiting_room = Addon(code="waiting_room", name="Sala de espera", monthly_price=Decimal("19"),
                         pricing_model="flat", is_active=True, released=True)
    labs = Addon(code="lab_integration", name="Laboratorios", monthly_price=Decimal("49"),
                 pricing_model="flat", is_active=True, released=True)
    imaging = Addon(code="medical_imaging", name="Imagen", monthly_price=Decimal("59"),
                    pricing_model="flat", is_active=True, released=True)
    retired = Addon(code="insurer_gateway", name="Pasarela", monthly_price=Decimal("59"),
                    pricing_model="flat", is_active=True, released=False)
    tablet = Addon(code="signature_pad", name="Tableta", monthly_price=Decimal("9"),
                   pricing_model="per_unit", is_active=True, released=False)
    base_feature = Addon(code="patient_invoicing", name="Facturación paciente", monthly_price=Decimal("0"),
                         pricing_model="flat", is_active=True, released=True)
    video = Addon(code="video_consultation", name="Videoconsulta", monthly_price=Decimal("35"),
                  pricing_model="flat", is_active=True, released=True)
    signature = Addon(code="e_signature", name="Firma electrónica", monthly_price=Decimal("19"),
                      pricing_model="flat", is_active=True, released=True)
    db.add_all([calendar, waiting_room, labs, imaging, retired, tablet, base_feature, video, signature])
    db.flush()
    db.add_all([
        ClinicAddon(clinic_id=world["a"].id, addon_code="calendar_sync", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="waiting_room", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="lab_integration", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="medical_imaging", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="insurer_gateway", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="signature_pad", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="patient_invoicing", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="video_consultation", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="e_signature", enabled=True),
    ])
    db.commit()

    from sqlalchemy.orm import sessionmaker

    import app.main as main

    monkeypatch.setattr(main, "SessionLocal", sessionmaker(bind=db.get_bind()))
    main._seed_addons()
    db.refresh(calendar)
    db.refresh(waiting_room)
    db.refresh(labs)
    db.refresh(imaging)
    db.refresh(retired)
    db.refresh(tablet)
    db.refresh(base_feature)
    db.refresh(video)
    db.refresh(signature)

    assert calendar.pricing_model == "flat"
    assert calendar.monthly_price == Decimal("11")
    assert "iCal" in calendar.name
    for addon in (calendar, waiting_room, labs, imaging):
        assert addon.is_active is False
        assert addon.released is False
    assert retired.is_active is False
    assert tablet.is_active is False
    assert base_feature.is_active is False
    assert video.is_active is False
    assert signature.is_active is False
    for code in (
        "insurer_gateway", "signature_pad", "patient_invoicing", "video_consultation", "e_signature",
        "calendar_sync", "waiting_room", "lab_integration", "medical_imaging",
    ):
        row = db.query(ClinicAddon).filter_by(clinic_id=world["a"].id, addon_code=code).one()
        assert row.enabled is False

    total, lines = addon_charges(world["a"].id, admins=4, db=db)
    assert total == Decimal("0")
    assert lines == []


def make_consultation(w, price="60"):
    db = w["db"]
    c = Consultation(patient_id=w["pat_a"].id, doctor_id=w["doc_a"].id, clinic_id=w["a"].id,
                     specialty="General", scheduled_at=datetime.utcnow() + timedelta(days=1),
                     status="confirmed", price=Decimal(price))
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


# ─── tenancy ────────────────────────────────────────────────────────────────

def test_clinics_cannot_see_each_others_patients(client, world):
    r = client.get("/api/v1/admin/patients", headers=H(world["owner_a"]))
    assert r.status_code == 200
    assert [p["email"] for p in r.json()] == ["ana@a.es"]
    # direct id access to another clinic's patient looks like "not found"
    assert client.get(f"/api/v1/admin/patients/{world['pat_b'].id}", headers=H(world["owner_a"])).status_code == 404
    assert client.get(f"/api/v1/doctor/patients/{world['pat_a'].id}/summary", headers=H(world["doc_b"])).status_code == 404
    assert client.get(f"/api/v1/doctor/patients/{world['pat_a'].id}/summary", headers=H(world["doc_a"])).status_code == 200


def test_prescription_api_is_not_exposed(client, world):
    headers = H(world["doc_a"])
    assert client.get("/api/v1/prescriptions/", headers=headers).status_code == 404
    assert client.get("/api/v1/prescriptions", headers=headers).status_code == 404
    assert client.post("/api/v1/prescriptions/", json={}, headers=headers).status_code == 404


def test_doctor_only_sees_own_appointments_in_clinic_list(client, world):
    make_consultation(world)
    assert len(client.get("/api/v1/admin/consultations", headers=H(world["doc_a"])).json()) == 1
    other = mk_user(world["db"], "doc2@a.es", "specialist", world["a"], is_medical_professional=True)
    assert client.get("/api/v1/admin/consultations", headers=H(other)).json() == []
    assert len(client.get("/api/v1/admin/consultations", headers=H(world["recep_a"])).json()) == 1


def test_patient_search_works_on_encrypted_fields(client, world):
    r = client.get("/api/v1/admin/patients?q=ana", headers=H(world["owner_a"]))
    assert [p["full_name"] for p in r.json()] == ["Ana A"]
    assert client.get("/api/v1/admin/patients?q=zzz", headers=H(world["owner_a"])).json() == []


def test_patient_secondary_phone_is_normalized_encrypted_and_validated(client, world, db_session):
    response = client.post(
        "/api/v1/admin/patients",
        headers=H(world["owner_a"]),
        json={
            "full_name": "Paciente con dos teléfonos",
            "email": "dos-telefonos@example.test",
            "phone": "612345678",
            "phone_secondary": "612345679",
        },
    )
    assert response.status_code == 201, response.text
    patient_id = response.json()["id"]
    assert response.json()["phone"] == "+34612345678"
    assert response.json()["phone_secondary"] == "+34612345679"
    stored = db_session.query(Patient).filter(Patient.id == patient_id).one()
    raw_secondary = db_session.execute(
        text("SELECT phone_secondary FROM patients WHERE id = :patient_id"),
        {"patient_id": patient_id},
    ).scalar_one()
    assert stored.phone_secondary == "+34612345679"
    assert raw_secondary != stored.phone_secondary

    duplicate = client.post(
        "/api/v1/admin/patients",
        headers=H(world["owner_a"]),
        json={
            "full_name": "Teléfono duplicado",
            "email": "telefono-duplicado@example.test",
            "phone": "612345678",
            "phone_secondary": "+34612345678",
        },
    )
    assert duplicate.status_code == 422

    secondary_without_primary = client.post(
        "/api/v1/admin/patients",
        headers=H(world["owner_a"]),
        json={
            "full_name": "Sin principal",
            "email": "sin-principal@example.test",
            "phone_secondary": "612345679",
        },
    )
    assert secondary_without_primary.status_code == 422

    invalid_update = client.patch(
        f"/api/v1/admin/patients/{patient_id}",
        headers=H(world["owner_a"]),
        json={"phone": None},
    )
    assert invalid_update.status_code == 422


def test_public_booking_dedupes_patient_and_sets_clinic(client, world):
    enable(world["db"], world["a"], "online_booking")
    enable(world["db"], world["b"], "online_booking")
    body = {
        "patient": {"full_name": "Nuevo", "email": "nuevo@x.es", "phone": "611111111", "phone_secondary": "612222222"},
        "doctor_id": world["doc_a"].id, "specialty": "General",
        "scheduled_at": (datetime.utcnow() + timedelta(days=2)).isoformat(), "duration_minutes": 30,
        "accept_privacy": True,
    }
    assert client.post("/api/v1/consultations/public/book", json=body).status_code == 200
    body["scheduled_at"] = (datetime.utcnow() + timedelta(days=3)).isoformat()
    assert client.post("/api/v1/consultations/public/book", json=body).status_code == 200
    rows = world["db"].query(Patient).filter(Patient.email_hash.isnot(None)).all()
    mine = [p for p in rows if p.email == "nuevo@x.es"]
    assert len(mine) == 1 and mine[0].clinic_id == world["a"].id
    assert mine[0].phone == "+34611111111"
    assert mine[0].phone_secondary == "+34612222222"
    queued = world["db"].query(OutboxEvent).filter_by(
        event_type="BookingVerificationRequested"
    ).all()
    assert len(queued) == 2
    assert {event.tenant_id for event in queued} == {str(world["a"].id)}
    docs = client.get("/api/v1/consultations/public/doctors?clinic=b").json()
    assert [d["id"] for d in docs] == [world["doc_b"].id]


def test_public_booking_requires_consent_and_is_rate_limited(client, world, monkeypatch):
    enable(world["db"], world["a"], "online_booking")
    body = {
        "patient": {"full_name": "Nuevo", "email": "nuevo2@x.es", "phone": "611111111"},
        "doctor_id": world["doc_a"].id, "specialty": "General",
        "scheduled_at": (datetime.utcnow() + timedelta(days=2)).isoformat(), "duration_minutes": 30,
    }
    assert client.post("/api/v1/consultations/public/book", json=body).status_code == 422  # no consent
    monkeypatch.setattr("app.api.consultations.PUBLIC_BOOKINGS_PER_HOUR", 0)
    assert client.post("/api/v1/consultations/public/book", json={**body, "accept_privacy": True}).status_code == 429


def test_public_booking_is_accepted_when_verification_is_queued(client, world):
    enable(world["db"], world["a"], "online_booking")
    body = {
        "patient": {"full_name": "Nuevo", "email": "nuevo3@x.es", "phone": "611111111"},
        "doctor_id": world["doc_a"].id, "specialty": "General", "accept_privacy": True,
        "scheduled_at": (datetime.utcnow() + timedelta(days=4)).isoformat(), "duration_minutes": 30,
    }
    r = client.post("/api/v1/consultations/public/book", json=body)
    assert r.status_code == 200
    assert r.json()["patient_email_sent"] is False
    assert r.json()["verification_required"] is True
    assert r.json()["verification_notification_status"] == "queued"
    consultation = world["db"].get(Consultation, r.json()["consultation"]["id"])
    assert consultation.status == "pending"


def test_public_pages_do_not_guess_clinic_when_several_exist(client, world):
    enable(world["db"], world["a"], "online_booking")
    enable(world["db"], world["b"], "online_booking")
    assert client.get("/api/v1/consultations/public/clinic").status_code == 404
    assert client.get("/api/v1/consultations/public/doctors").status_code == 404
    clinic = client.get("/api/v1/consultations/public/clinic?clinic=a").json()
    assert clinic["portal"] is False
    enable(world["db"], world["a"], "patient_portal")
    assert client.get("/api/v1/consultations/public/clinic?clinic=a").json()["portal"] is True


# ─── permissions ────────────────────────────────────────────────────────────

def test_role_permissions(client, world):
    g = lambda path, u: client.get("/api/v1" + path, headers=H(u)).status_code  # noqa: E731
    assert g("/clinic/invoices", world["recep_a"]) == 403
    assert g("/clinic/settlements", world["recep_a"]) == 403
    assert g("/clinic/settlements", world["owner_a"]) == 200
    assert g("/clinic/invoices", world["doc_a"]) == 403
    assert g("/doctor/patients", world["doc_a"]) == 200
    assert g("/doctor/patients", world["recep_a"]) == 403
    assert g("/admin/patients", world["doc_a"]) == 200  # doctors can see the clinic roster
    assert g("/clinic/staff", world["recep_a"]) == 403
    assert g("/billing/clinics", world["owner_a"]) == 403  # platform billing is superadmin only


def test_owner_can_update_staff_license_number(client, world):
    response = client.patch(
        f"/api/v1/clinic/staff/{world['doc_a'].id}",
        headers=H(world["owner_a"]),
        json={"license_number": "COL-NEW-456"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["license_number"] == "COL-NEW-456"
    world["db"].refresh(world["doc_a"])
    assert world["doc_a"].license_number == "COL-NEW-456"


def test_owner_cannot_update_staff_from_another_clinic(client, world):
    response = client.patch(
        f"/api/v1/clinic/staff/{world['doc_b'].id}",
        headers=H(world["owner_a"]),
        json={"license_number": "SHOULD-NOT-SAVE"},
    )

    assert response.status_code == 404
    world["db"].refresh(world["doc_b"])
    assert world["doc_b"].license_number is None


def test_staff_update_requires_permission(client, world):
    response = client.patch(
        f"/api/v1/clinic/staff/{world['doc_a'].id}",
        headers=H(world["doc_a"]),
        json={"license_number": "SHOULD-NOT-SAVE"},
    )

    assert response.status_code == 403
    world["db"].refresh(world["doc_a"])
    assert world["doc_a"].license_number is None


def test_doctor_patient_list_accepts_demo_invalid_email(client, world):
    world["pat_a"].email = "dra.demo.1@demo.invalid"
    world["db"].commit()

    response = client.get("/api/v1/doctor/patients", headers=H(world["doc_a"]))

    assert response.status_code == 200, response.text
    assert response.json()[0]["email"] == "dra.demo.1@demo.invalid"


def test_saas_analytics_includes_patient_count_for_superadmin(client, world):
    superadmin = mk_user(world["db"], "platform@example.test", "superuser", None, is_superuser=True)

    response = client.get("/api/v1/platform/analytics", headers=H(superadmin))

    assert response.status_code == 200, response.text
    assert response.json()["summary"]["total_patients"] == 2


def test_me_returns_menu_inputs(client, world, db_session):
    db_session.add(Addon(code="whatsapp_reminders", name="WA", monthly_price=Decimal("29")))
    db_session.add(ClinicAddon(clinic_id=world["a"].id, addon_code="whatsapp_reminders", enabled=True))
    db_session.commit()
    me = client.get("/api/v1/auth/me", headers=H(world["owner_a"])).json()
    assert me["home"] == "/admin" and "settlements.view" in me["permissions"]
    assert me["addons"] == ["whatsapp_reminders"] and me["clinic"]["name"] == "A"
    doc = client.get("/api/v1/auth/me", headers=H(world["doc_a"])).json()
    assert doc["home"] == "/doctor" and "billing.view" not in doc["permissions"] and doc["addons"] == ["whatsapp_reminders"]


# ─── add-ons ────────────────────────────────────────────────────────────────

def test_addon_only_for_clinics_we_enable(client, world, superadmin_auth_headers, db_session):
    db_session.add(Addon(code="whatsapp_reminders", name="WA", monthly_price=Decimal("29")))
    db_session.commit()
    url = "/api/v1/addons/whatsapp"
    assert client.get(url, headers=H(world["owner_a"])).status_code == 402
    # only the superadmin can switch it on, per clinic
    assert client.put(f"/api/v1/platform/clinics/{world['a'].id}/addons/whatsapp_reminders",
                      json={"enabled": True}, headers=H(world["owner_a"])).status_code == 403
    r = client.put(f"/api/v1/platform/clinics/{world['a'].id}/addons/whatsapp_reminders",
                   json={"enabled": True}, headers=superadmin_auth_headers)
    assert r.status_code == 200
    assert client.get(url, headers=H(world["owner_a"])).status_code == 200
    assert client.get(url, headers=H(world["owner_b"])).status_code == 402  # other clinic still locked


def test_whatsapp_session_management_uses_only_the_authenticated_clinic(client, world, db_session, monkeypatch):
    db = db_session
    enable(db, world["a"], "whatsapp_reminders")
    base = "/api/v1/addons/whatsapp"
    assert client.post(f"{base}/connect", headers=H(world["owner_b"])).status_code == 402
    enable(db, world["b"], "whatsapp_reminders")
    calls = []

    def call_service(clinic_id, operation, method="GET", payload=None, timeout=5):
        calls.append((clinic_id, operation, method, payload))
        if operation == "status":
            return {"clinicId": clinic_id, "state": "connected", "qr": None, "qrExpired": False}
        return {"clinicId": clinic_id, "state": "connecting" if operation == "connect" else "not_linked"}

    monkeypatch.setattr(reminder, "whatsapp_service_request", call_service, raising=False)
    sent = []

    def fake_send(clinic_id, phone, text):
        sent.append((clinic_id, phone, text))
        return {"ok": True, "sender": {"phone": "34612345678", "name": "Clínica Demo"}}

    monkeypatch.setattr(reminder, "send_whatsapp_result", fake_send)
    r = client.post(f"{base}/connect?clinic_id={world['b'].id}", headers=H(world["owner_a"]))
    assert r.status_code == 200 and r.json()["clinicId"] == world["a"].id
    status_a = client.get(f"{base}/status?clinic_id={world['b'].id}", headers=H(world["owner_a"]))
    assert status_a.status_code == 200 and status_a.json()["state"] == "connected"
    assert client.post(f"{base}/connect", headers=H(world["owner_b"])).json()["clinicId"] == world["b"].id
    assert client.delete(f"{base}/disconnect", headers=H(world["owner_a"])).status_code == 200
    assert [call[0] for call in calls] == [world["a"].id, world["a"].id, world["b"].id, world["a"].id]
    assert [call[1] for call in calls] == ["connect", "status", "connect", "session"]
    assert client.get(f"{base}/status", headers=H(world["recep_a"])).status_code == 403
    assert client.post(f"{base}/connect", headers=H(world["doc_a"])).status_code == 403

    consultation = make_consultation(world)
    manual = client.post(f"{base}/send/{consultation.id}", headers=H(world["owner_a"]))
    assert manual.status_code == 202 and sent == []
    queued_event = db.query(OutboxEvent).filter_by(
        event_type="AppointmentReminderDue"
    ).one()
    assert queued_event.envelope["payload"]["channel"] == "whatsapp"
    assert queued_event.envelope["payload"]["appointment_id"] == str(consultation.id)
    assert db.query(WhatsappMessageJob).count() == 0
    assert client.post(f"{base}/send/{consultation.id}", headers=H(world["owner_b"])).status_code == 404


def test_whatsapp_sender_uses_only_the_internal_tenant_endpoint(monkeypatch):
    import urllib.error

    monkeypatch.setenv("WHATSAPP_API_KEY", "internal-key")
    monkeypatch.setenv("WHATSAPP_REMINDER_URL", "http://whatsapp-reminder:3000/")
    requests = []

    class Response:
        def read(self):
            return b'{"ok": true}'

        def close(self):
            pass

    def successful_request(request, timeout):
        requests.append(request)
        assert timeout == 120
        return Response()

    monkeypatch.setattr(reminder.urllib.request, "urlopen", successful_request)
    assert reminder.send_whatsapp(73, "+34 600 000 001", "Aviso de prueba") is True
    request = requests[0]
    assert request.full_url == "http://whatsapp-reminder:3000/api/clinics/73/send"
    assert request.get_header("X-api-key") == "internal-key"
    assert json.loads(request.data) == {"telefono": "34600000001", "texto": "Aviso de prueba"}

    def failed_request(request, timeout):
        requests.append(request)
        raise urllib.error.URLError("service unavailable")

    monkeypatch.setattr(reminder.urllib.request, "urlopen", failed_request)
    assert reminder.send_whatsapp(73, "600000001", "Aviso") is False
    assert len(requests) == 2  # no fallback to ClinicAddon.config.url or a shared session


def test_new_addon_can_be_created_and_priced(client, world, superadmin_auth_headers):
    r = client.post("/api/v1/platform/addons", headers=superadmin_auth_headers, json={
        "code": "custom_clinical_addon", "name": "Complemento clínico", "monthly_price": 19, "pricing_model": "flat"})
    assert r.status_code == 201
    assert client.post("/api/v1/platform/addons", headers=superadmin_auth_headers,
                       json={"code": "custom_clinical_addon", "name": "dup"}).status_code == 400


# ─── SaaS billing (what the clinic owes the platform) ───────────────────────

def test_bill_prices_licences_not_consultations(world, db_session):
    """Owner + 2 admin users are free; facultativos beyond the plan's included doctors are charged."""
    db = db_session
    world["plan"].doctors_limit = 1
    world["plan"].excess_doctor_price = Decimal("30")
    world["plan"].included_users = 2
    world["plan"].excess_user_price = Decimal("5")
    # clinic A today: owner(free) + reception + specialist -> 1 doctor (included), 1 admin (free)
    month = datetime.utcnow().strftime("%Y-%m")
    bill = calculate_monthly_bill(world["a"].id, month, db)
    assert (bill["doctors"], bill["admins"]) == (1, 1) and bill["total_amount"] == 100
    # +1 specialist (30) and +2 administrative users beyond the 2 free (2 x 5)
    mk_user(db, "doc2@a.es", "specialist", world["a"], is_medical_professional=True)
    mk_user(db, "adm1@a.es", "administration", world["a"])
    mk_user(db, "adm2@a.es", "reception", world["a"])
    mk_user(db, "owner2@a.es", "owner", world["a"])        # a second owner is not free: counts as admin
    bill = calculate_monthly_bill(world["a"].id, month, db)
    assert (bill["doctors"], bill["admins"]) == (2, 4)
    assert bill["excess_doctors"] == 1 and bill["excess_users"] == 2
    assert bill["total_amount"] == 100 + 30 + 10
    assert bill["excess_consultations"] == 0
    # inactive users are not billed
    u = db.query(User).filter(User.email == "doc2@a.es").first()
    u.is_active = False
    db.commit()
    assert calculate_monthly_bill(world["a"].id, month, db)["excess_doctors"] == 0


def test_hybrid_professional_price_for_three_doctors_and_two_workstations(world, db_session):
    db = db_session
    clinic, plan = world["a"], world["plan"]
    plan.monthly_price = Decimal("59")
    plan.doctors_limit = 6
    plan.included_workstations = 3
    plan.excess_doctor_price = Decimal("6")
    plan.excess_workstation_price = Decimal("14")
    clinic.billable_workstations = 2
    mk_user(db, "doc2@a.es", "specialist", clinic, is_medical_professional=True)
    mk_user(db, "doc3@a.es", "specialist", clinic, is_medical_professional=True)

    bill = calculate_monthly_bill(clinic.id, datetime.utcnow().strftime("%Y-%m"), db)

    assert bill["doctors"] == 3
    assert bill["workstations"] == 2
    assert bill["total_amount"] == 59


def test_hybrid_business_price_for_fifteen_doctors_and_eight_workstations(world, db_session):
    db = db_session
    clinic, plan = world["a"], world["plan"]
    plan.monthly_price = Decimal("119")
    plan.doctors_limit = 12
    plan.included_workstations = 6
    plan.excess_doctor_price = Decimal("5")
    plan.excess_workstation_price = Decimal("13")
    clinic.billable_workstations = 8
    for i in range(2, 16):
        mk_user(db, f"doc{i}@a.es", "specialist", clinic, is_medical_professional=True)

    bill = calculate_monthly_bill(clinic.id, datetime.utcnow().strftime("%Y-%m"), db)

    assert bill["doctors"] == 15
    assert bill["excess_doctors"] == 3
    assert bill["excess_workstations"] == 2
    assert bill["total_amount"] == 119 + 3 * 5 + 2 * 13


def test_plan_change_prorates_full_hybrid_monthly_charge(client, world, db_session):
    db = db_session
    clinic, starter = world["a"], world["plan"]
    starter.monthly_price = Decimal("29")
    starter.doctors_limit = 2
    starter.included_workstations = 1
    starter.excess_doctor_price = Decimal("8")
    starter.excess_workstation_price = Decimal("15")
    clinic.billable_workstations = 2
    mk_user(db, "doc2@a.es", "specialist", clinic, is_medical_professional=True)
    mk_user(db, "doc3@a.es", "specialist", clinic, is_medical_professional=True)
    professional = Plan(
        name="Professional", monthly_price=Decimal("59"), doctors_limit=6,
        included_workstations=3, included_users=2, excess_doctor_price=Decimal("6"),
        excess_workstation_price=Decimal("14"), excess_user_price=Decimal("5"),
    )
    db.add(professional)
    db.commit()

    response = client.get(
        f"/api/v1/clinic/billing/prorate?plan_id={professional.id}",
        headers=H(world["owner_a"]),
    )

    assert response.status_code == 200
    assert response.json()["old_price"] == 52.0
    assert response.json()["new_price"] == 59.0
    assert response.json()["prorate"] > 0


def test_pricing_catalog_migration_preserves_existing_clinic_terms(db_session):
    from app.main import _seed_default_plan
    from app.models.saas import ClinicPlanOverride

    old_plan = Plan(
        name="Starter", monthly_price=Decimal("39"), doctors_limit=1, included_users=2,
        excess_doctor_price=Decimal("29"), excess_user_price=Decimal("5"), pricing_version=0,
    )
    db_session.add(old_plan)
    db_session.flush()
    clinic = Clinic(name="Legacy", plan_id=old_plan.id, status="active")
    db_session.add(clinic)
    db_session.commit()
    clinic_id, plan_id = clinic.id, old_plan.id

    _seed_default_plan(db_session)

    db_session.expire_all()
    migrated_plan = db_session.query(Plan).filter(Plan.id == plan_id).one()
    deal = db_session.query(ClinicPlanOverride).filter(ClinicPlanOverride.clinic_id == clinic_id).one()
    bill = calculate_monthly_bill(clinic_id, datetime.utcnow().strftime("%Y-%m"), db_session)
    assert migrated_plan.monthly_price == Decimal("29.00")
    assert deal.monthly_price == Decimal("39")
    assert deal.included_workstations == 500
    assert deal.excess_workstation_price == Decimal("0")
    assert bill["total_amount"] == 39


def test_addon_pricing_models(world, db_session):
    from app.models.addon import AddonUsage

    db = db_session
    db.add_all([
        Addon(code="wa", name="WhatsApp", monthly_price=Decimal("29"), pricing_model="metered", included_units=300, unit_price=Decimal("0.05"), unit_label="mensajes"),
        Addon(code="pad", name="Tablet", monthly_price=Decimal("9"), pricing_model="per_unit"),
        Addon(code="per", name="PerAdmin", monthly_price=Decimal("2"), pricing_model="per_user"),
        Addon(code="flat", name="Flat", monthly_price=Decimal("10"), pricing_model="flat"),
    ])
    db.flush()
    db.add_all([
        ClinicAddon(clinic_id=world["a"].id, addon_code="wa", enabled=True),
        ClinicAddon(clinic_id=world["a"].id, addon_code="pad", enabled=True, quantity=3),
        ClinicAddon(clinic_id=world["a"].id, addon_code="per", enabled=True, custom_price=Decimal("1")),
        ClinicAddon(clinic_id=world["a"].id, addon_code="flat", enabled=True),
    ])
    month = datetime.utcnow().strftime("%Y-%m")
    db.add(AddonUsage(clinic_id=world["a"].id, addon_code="wa", month=month, units=500))   # 200 over the bundle
    db.commit()
    bill = calculate_monthly_bill(world["a"].id, month, db)
    # wa 29 + 200*0.05 = 39 ; pad 3*9 = 27 ; per 1 admin * 1 = 1 ; flat 10
    assert bill["addons_charges"] == 39 + 27 + 1 + 10
    concepts = [l["concept"] for l in bill["lines"]]
    assert any("200 mensajes extra" in c for c in concepts)


def test_platform_overview_totals(client, world, superadmin_auth_headers, db_session):
    db_session.add(Addon(code="wa", name="WhatsApp", monthly_price=Decimal("29")))
    db_session.flush()
    db_session.add(ClinicAddon(clinic_id=world["a"].id, addon_code="wa", enabled=True))
    db_session.commit()
    ov = client.get("/api/v1/platform/overview", headers=superadmin_auth_headers).json()
    by = {r["name"]: r for r in ov["rows"]}
    assert by["A"]["total"] == 129.0 and by["B"]["total"] == 100.0   # 100 plan + 29 add-on (1 doctor included, 1 free admin)
    assert ov["mrr"] == 229.0 and ov["addons_mrr"] == 29.0
    assert ov["addon_revenue"] == [{"addon": "WhatsApp", "amount": 29.0}]


def test_platform_overview_includes_invoice_lines(client, world, superadmin_auth_headers, db_session):
    world["plan"].included_workstations = 2
    world["plan"].excess_workstation_price = Decimal("13")
    world["a"].billable_workstations = 4
    world["b"].status = "suspended"
    mk_user(db_session, "doc-extra@a.es", "specialist", world["a"], is_medical_professional=True)
    db_session.commit()

    response = client.get("/api/v1/platform/overview", headers=superadmin_auth_headers)
    assert response.status_code == 200
    rows = {row["name"]: row for row in response.json()["rows"]}

    active = rows["A"]
    assert active["doctors"] == 2
    assert active["workstations"] == 4
    assert active["billable"] is True
    assert active["invoice_lines"] == [
        {"concept": "Plan T", "qty": 1, "unit": 100.0, "amount": 100.0},
        {"concept": "Licencias de facultativo extra (incluidas 1)", "qty": 1, "unit": 30.0, "amount": 30.0},
        {"concept": "Puestos simultáneos extra (incluidos 2)", "qty": 2, "unit": 13.0, "amount": 26.0},
    ]
    assert sum(line["amount"] for line in active["invoice_lines"]) == active["total"] == 156.0

    suspended = rows["B"]
    assert suspended["billable"] is False
    assert suspended["invoice_lines"] == []
    assert suspended["total"] == 0.0


def test_superadmin_sets_billable_workstations(client, world, superadmin_auth_headers, db_session):
    r = client.patch(
        f"/api/v1/platform/clinics/{world['a'].id}",
        headers=superadmin_auth_headers,
        json={"billable_workstations": 4},
    )
    assert r.status_code == 200
    db_session.refresh(world["a"])
    assert world["a"].billable_workstations == 4
    assert client.patch(
        f"/api/v1/platform/clinics/{world['a'].id}",
        headers=superadmin_auth_headers,
        json={"billable_workstations": 0},
    ).status_code == 422


def test_superadmin_creates_clinic_with_owner(client, world, superadmin_auth_headers):
    r = client.post("/api/v1/platform/clinics", headers=superadmin_auth_headers, json={
        "name": "Clínica Nueva", "plan_id": world["plan"].id, "owner_email": "own@nueva.es",
        "owner_name": "Dueña", "trial_days": 14})
    assert r.status_code == 201 and r.json()["temporary_password"]
    owner = world["db"].query(User).filter(User.email == "own@nueva.es").first()
    assert owner.role == "owner" and owner.clinic_id == r.json()["clinic_id"]


# ─── clinic invoicing, insurers, settlements ────────────────────────────────

def test_patient_insurance_policy_endpoints_are_retired(client, world):
    headers_a = H(world["owner_a"])
    patient_insurances = f"/api/v1/clinic/patients/{world['pat_a'].id}/insurances"
    assert client.get(patient_insurances, headers=headers_a).status_code == 404
    assert client.post(
        patient_insurances,
        headers=headers_a,
        json={"provider_name": "Aseguradora A", "coverage_percentage": 80},
    ).status_code == 404


def test_legacy_insurance_does_not_split_new_patient_invoice_or_settlement(client, world, db_session):
    db = db_session
    prov = InsuranceProvider(clinic_id=world["a"].id, name="Adeslas")
    db.add(prov)
    db.flush()
    db.add(Insurance(patient_id=world["pat_a"].id, clinic_id=world["a"].id, provider_id=prov.id,
                     provider_name="Adeslas", coverage_percentage=Decimal("80"), is_active=True))
    db.commit()
    c = make_consultation(world, "60")

    r = client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=H(world["owner_a"]))
    assert r.status_code == 201, r.text
    invoices = r.json()
    assert len(invoices) == 1
    invoice = invoices[0]
    assert invoice["payer_type"] == "patient"
    assert invoice["insurer_id"] is None
    assert invoice["total"] == 60.0
    assert invoice["number"].startswith("A-") and invoice["number"].endswith("0001")
    # cannot double-invoice
    assert client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=H(world["owner_a"])).status_code == 409

    # Collect the full patient invoice; legacy coverage data is not consulted.
    pay = client.post(f"/api/v1/clinic/invoices/{invoice['id']}/pay", json={"method": "cash"},
                      headers=H(world["owner_a"]))
    assert pay.json()["status"] == "paid"
    p = db.query(Payment).filter(Payment.consultation_id == c.id).first()
    assert p.status == "completed" and float(p.amount) == 60.0 and p.method == "cash"

    month = datetime.utcnow().strftime("%Y-%m")
    st = client.get(f"/api/v1/clinic/settlements?month={month}", headers=H(world["owner_a"])).json()
    row = next(r for r in st["rows"] if r["doctor_id"] == world["doc_a"].id)
    assert row["collected"] == 60.0 and row["doctor_share"] == 30.0 and row["clinic_share"] == 30.0

    # Historical insurer invoice reporting remains available and untouched.
    s = client.get(f"/api/v1/clinic/insurers/{prov.id}/statement", headers=H(world["owner_a"])).json()
    assert s["invoiced"] == 0.0 and s["pending"] == 0.0

    summary = client.get("/api/v1/clinic/billing/summary", headers=H(world["owner_a"])).json()
    assert summary["pending_insurers"] == 0.0 and summary["collected"] == 60.0

    direct_consultation = make_consultation(world, "40")
    direct_invoice = client.post(
        f"/api/v1/clinic/consultations/{direct_consultation.id}/invoice-and-pay",
        headers=H(world["owner_a"]),
        json={"method": "cash"},
    )
    assert direct_invoice.status_code == 201, direct_invoice.text
    assert direct_invoice.json()["payer_type"] == "patient"
    assert direct_invoice.json()["total"] == 40.0
    assert direct_invoice.json()["payment"]["amount"] == 40.0
    historical_policy = db.query(Insurance).filter(Insurance.patient_id == world["pat_a"].id).one()
    assert historical_policy.provider_name == "Adeslas"
    assert historical_policy.coverage_percentage == Decimal("80")


def test_insurer_income_can_be_recorded_without_invoice_or_policy(client, world):
    response = client.post(
        "/api/v1/clinic/insurance-collections",
        headers=H(world["owner_a"]),
        json={
            "insurer_name": "Sanitas",
            "collection_date": "2026-06-15",
            "amount": 125.50,
            "reference": "TRANSFER-123",
            "notes": "Ingreso recibido",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["invoice_id"] is None
    rows = client.get("/api/v1/clinic/insurance-collections?month=2026-06", headers=H(world["owner_a"])).json()
    assert len(rows) == 1
    assert rows[0]["insurer_name"] == "Sanitas"
    assert rows[0]["consultation_id"] is None
    assert rows[0]["amount"] == 125.5
    assert rows[0]["reference"] == "TRANSFER-123"
    assert client.get("/api/v1/clinic/insurance-collections?month=2026-06", headers=H(world["owner_b"])).json() == []
    assert client.delete(
        f"/api/v1/clinic/insurance-collections/{rows[0]['id']}", headers=H(world["owner_a"])
    ).status_code == 404
    assert client.post(
        "/api/v1/clinic/insurance-collections/batch",
        headers=H(world["owner_a"]),
        json={},
    ).status_code == 404
    summary = client.get("/api/v1/clinic/billing/summary", headers=H(world["owner_a"])).json()
    assert summary["collected"] == 125.5
    assert summary["insurer_received"] == 125.5


def test_insurer_income_cannot_reference_another_clinics_directory(client, world):
    db = world["db"]
    provider = InsuranceProvider(clinic_id=world["a"].id, name="Aseguradora privada")
    db.add(provider)
    db.commit()

    response = client.post(
        "/api/v1/clinic/insurance-collections",
        headers=H(world["owner_b"]),
        json={
            "insurer_id": provider.id,
            "collection_date": "2026-06-15",
            "amount": 10,
        },
    )

    assert response.status_code == 404


def test_manual_income_can_settle_a_legacy_insurer_invoice_in_parts(client, world, db_session):
    db = db_session
    provider = InsuranceProvider(clinic_id=world["a"].id, name="Adeslas")
    db.add(provider)
    db.flush()
    consultation = make_consultation(world, "60")
    invoice = PatientInvoice(
        clinic_id=world["a"].id,
        number="A-2026-0099",
        issue_date=datetime.utcnow().date(),
        patient_id=world["pat_a"].id,
        consultation_id=consultation.id,
        payer_type="insurer",
        insurer_id=provider.id,
        subtotal=Decimal("60.00"),
        tax_total=Decimal("0.00"),
        total=Decimal("60.00"),
        status="issued",
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)

    first = client.post(
        "/api/v1/clinic/insurance-collections",
        headers=H(world["owner_a"]),
        json={"invoice_id": invoice.id, "collection_date": "2026-06-15", "amount": 25.50},
    )
    assert first.status_code == 200, first.text
    assert first.json()["invoice_id"] == invoice.id

    second = client.post(
        "/api/v1/clinic/insurance-collections",
        headers=H(world["owner_a"]),
        json={"invoice_id": invoice.id, "collection_date": "2026-06-20", "amount": 34.50},
    )
    assert second.status_code == 200, second.text
    db.refresh(invoice)
    assert invoice.status == "paid"
    assert client.get(
        f"/api/v1/clinic/invoices?payer_type=insurer", headers=H(world["owner_a"])
    ).json()[0]["balance_due"] == 0
    detail = client.get(f"/api/v1/clinic/invoices/{invoice.id}", headers=H(world["owner_a"])).json()
    assert [receipt["amount"] for receipt in detail["insurance_collections"]] == [25.5, 34.5]
    assert client.get(
        f"/api/v1/clinic/invoices/{invoice.id}", headers=H(world["owner_b"])
    ).status_code == 404


def test_new_manual_invoices_cannot_be_issued_to_insurers(client, world):
    response = client.post("/api/v1/clinic/invoices", headers=H(world["owner_a"]), json={
        "payer_type": "insurer",
        "insurer_id": 1,
        "lines": [{"description": "Consulta", "unit_price": 60}],
    })

    assert response.status_code == 422


def test_invoice_requires_price_and_is_tenant_scoped(client, world):
    c = make_consultation(world, "0")
    assert client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=H(world["owner_a"])).status_code == 400
    assert client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=H(world["owner_b"])).status_code == 404


def test_cannot_invoice_other_clinics_patient(client, world):
    r = client.post("/api/v1/clinic/invoices", headers=H(world["owner_a"]), json={
        "patient_id": world["pat_b"].id, "lines": [{"description": "x", "unit_price": 10}]})
    assert r.status_code == 404


# ─── reminders ──────────────────────────────────────────────────────────────

def test_whatsapp_reminders_only_for_addon_clinics(world, db_session, monkeypatch):
    db = db_session
    db.add(Addon(code="whatsapp_reminders", name="WA", monthly_price=Decimal("29")))
    db.flush()
    db.add(ClinicAddon(clinic_id=world["a"].id, addon_code="whatsapp_reminders", enabled=True,
                       config=json.dumps({"url": "http://wa.local"})))
    for clinic, doc, pat in ((world["a"], world["doc_a"], world["pat_a"]), (world["b"], world["doc_b"], world["pat_b"])):
        db.add(Consultation(patient_id=pat.id, doctor_id=doc.id, clinic_id=clinic.id, specialty="General",
                            scheduled_at=datetime.utcnow() + timedelta(hours=10), status="confirmed",
                            remind_whatsapp=True, created_at=datetime.utcnow() - timedelta(days=3)))
    # an unmarked appointment of the add-on clinic must NOT be messaged
    db.add(Consultation(patient_id=world["pat_a"].id, doctor_id=world["doc_a"].id, clinic_id=world["a"].id, specialty="General",
                        scheduled_at=datetime.utcnow() + timedelta(hours=11), status="confirmed",
                        remind_whatsapp=False, created_at=datetime.utcnow() - timedelta(days=3)))
    db.commit()
    assert reminder.send_reminder_24h(db) == 4
    events = db.query(OutboxEvent).filter_by(
        event_type="AppointmentReminderDue"
    ).all()
    email_events = [event for event in events if event.envelope["payload"]["channel"] == "email"]
    whatsapp_events = [event for event in events if event.envelope["payload"]["channel"] == "whatsapp"]
    assert len(email_events) == 3 and len(whatsapp_events) == 1
    assert whatsapp_events[0].tenant_id == str(world["a"].id)
    assert whatsapp_events[0].envelope["payload"]["recipient"]["phone"] == "+34600000001"
    assert "patient_id" not in whatsapp_events[0].envelope["payload"]
    assert reminder.send_reminder_24h(db) == 0


def test_demo_card_setup_uses_tokenized_test_payment_method(client, world, monkeypatch):
    import sys
    from types import ModuleType, SimpleNamespace

    from app.services import gateway

    calls = {}

    class StripeError(Exception):
        pass

    class PaymentMethod:
        @staticmethod
        def create(**kwargs):
            calls["payment_method"] = kwargs
            return SimpleNamespace(id="pm_test_4242")

        @staticmethod
        def retrieve(payment_method_id):
            assert payment_method_id == "pm_test_4242"
            return SimpleNamespace(
                id=payment_method_id,
                card=SimpleNamespace(brand="visa", last4="4242", exp_month=12, exp_year=2030),
            )

    class SetupIntent:
        @staticmethod
        def create(**kwargs):
            calls["setup_intent"] = kwargs
            if kwargs.get("confirm"):
                return SimpleNamespace(
                    id="seti_test_4242", status="succeeded", payment_method=kwargs["payment_method"],
                )
            return SimpleNamespace(id="seti_test_4242")

        @staticmethod
        def confirm(_setup_intent_id, **kwargs):
            calls["setup_intent_confirm"] = kwargs
            if not isinstance(kwargs.get("payment_method"), str):
                raise StripeError("payment_method must be a PaymentMethod ID")
            return SimpleNamespace(payment_method=kwargs["payment_method"])

    stripe_stub = ModuleType("stripe")
    stripe_stub.error = SimpleNamespace(StripeError=StripeError)
    stripe_stub.PaymentMethod = PaymentMethod
    stripe_stub.SetupIntent = SetupIntent
    monkeypatch.setitem(sys.modules, "stripe", stripe_stub)
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_cypress_stub")
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://telemed.example")

    class TestGateway:
        @staticmethod
        def ensure_customer(existing_id, *, name, email, clinic_id):
            return existing_id or f"cus_test_{clinic_id}"

    monkeypatch.setattr(gateway, "get_gateway", lambda: TestGateway())
    workstation_session = ClinicWorkstationSession(
        clinic_id=world["a"].id,
        user_id=world["owner_a"].id,
        device_key="a" * 64,
        session_key="test-card-setup-session",
        created_at=datetime.utcnow(),
        last_seen_at=datetime.utcnow(),
        expires_at=datetime.utcnow() + timedelta(minutes=5),
    )
    world["db"].add(workstation_session)
    world["db"].commit()
    token = create_access_token(data={
        "sub": str(world["owner_a"].id),
        "workstation_session": workstation_session.session_key,
    })
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        "/api/v1/clinic/billing/card/demo-setup",
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["card"]["last4"] == "4242"
    assert calls["payment_method"] == {"type": "card", "card": {"token": "tok_visa"}}
    assert calls["setup_intent"] == {
        "customer": f"cus_test_{world['a'].id}",
        "payment_method": "pm_test_4242",
        "automatic_payment_methods": {
            "enabled": True,
            "allow_redirects": "never",
        },
        "usage": "off_session",
        "confirm": True,
        "return_url": "https://telemed.example/admin/subscription",
    }


def test_demo_card_setup_rejects_live_key_before_creating_customer(monkeypatch):
    from types import SimpleNamespace

    from fastapi import HTTPException

    from app.api import clinic as clinic_api
    from app.services import gateway, saas_billing

    class LiveGateway:
        customer_created = False

        def ensure_customer(self, *_args, **_kwargs):
            self.customer_created = True

    live_gateway = LiveGateway()
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_live_must_not_be_used")
    monkeypatch.setattr(gateway, "get_gateway", lambda: live_gateway)
    monkeypatch.setattr(
        clinic_api, "_my_clinic", lambda _db, _user: SimpleNamespace(id=1, name="Demo")
    )
    monkeypatch.setattr(
        saas_billing,
        "get_billing",
        lambda _db, _clinic_id: SimpleNamespace(company_name=None, email=None),
    )

    with pytest.raises(HTTPException) as exc_info:
        clinic_api.card_demo_setup(user=SimpleNamespace(), db=SimpleNamespace())

    assert exc_info.value.status_code == 400
    assert live_gateway.customer_created is False


def test_invoice_number_continues_after_a_gap(world, db_session):
    from datetime import date

    from app.api.clinic import _next_number
    from app.models.clinic_ops import PatientInvoice

    today = date.today()
    for n in ("0001", "0003"):  # 0002 was removed: count+1 would hand out 0003 again
        db_session.add(PatientInvoice(
            clinic_id=world["a"].id, number=f"A-{today.year}-{n}", issue_date=today, payer_type="patient",
            status="issued", subtotal=1, tax_total=0, total=1,
        ))
    db_session.commit()
    assert _next_number(db_session, world["a"], today) == f"A-{today.year}-0004"
    assert _next_number(db_session, world["b"], today).endswith("-0001")  # other clinic unaffected


def test_patient_csv_import_skips_existing_emails_and_keeps_good_rows(world, db_session):
    from app.models.user import Patient
    from app.services.import_csv import import_patients

    csv_bytes = (
        "nombre,email,telefono\n"
        "Uno,uno@csv.es,600000001\n"
        "Uno repetido,UNO@csv.es,600000002\n"   # same email, different case
        "Dos,dos@csv.es,600000003\n"
    ).encode()
    r = import_patients(db_session, world["a"], csv_bytes)
    assert (r["created"], r["skipped"]) == (2, 1)
    r = import_patients(db_session, world["a"], csv_bytes)  # re-import: nothing new
    assert r["created"] == 0 and r["skipped"] == 3
    assert len([p for p in db_session.query(Patient).filter(Patient.clinic_id == world["a"].id).all() if p.email.endswith("@csv.es")]) == 2
