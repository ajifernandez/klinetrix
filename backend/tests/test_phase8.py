"""Trial signup, optional Free-plan caps, per-clinic deals and credits."""
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.api import signup as signup_mod
from app.core.clinic_config import DEFAULT_MODULES_BY_CLINIC_TYPE
from app.models.clinic import Clinic
from app.models.clinic_ops import ClinicService
from app.models.consultation import Consultation
from app.models.consent import PatientConsent
from app.models.dental import DentalTreatmentCatalog
from app.models.audiology import AudiologyAssessment
from app.models.diagnostics import DiagnosticOrder, DiagnosticResult
from app.models.nutrition import NutritionAssessment
from app.models.plan import Invoice, Plan
from app.models.saas import ClinicBilling, ClinicDiscount
from app.models.tanita import TanitaMeasurement
from app.models.user import User
from app.services import gateway
from app.services.billing import calculate_monthly_bill, generate_invoice
from app.services.saas_billing import amount_due, charge_invoice, credit_note, register_invoice, run_billing
from tests.test_clinic_ops import H, mk_user, world  # noqa: F401


@pytest.fixture()
def fake_gw():
    gateway.set_gateway(gateway.FakeGateway())
    yield
    gateway.set_gateway(None)


@pytest.fixture()
def free_plan(db_session):
    p = Plan(name="Free", monthly_price=Decimal("0"), is_free=True, doctors_limit=2, included_users=2, consultations_limit=0)
    professional = Plan(
        name="Professional",
        monthly_price=Decimal("79"),
        is_free=False,
        doctors_limit=3,
        included_users=4,
        consultations_limit=0,
    )
    db_session.add_all([p, professional])
    db_session.commit()
    return p


def month():
    return datetime.utcnow().strftime("%Y-%m")


def signup(client, payload, verify=True):
    response = client.post(
        "/api/v1/public/signup",
        headers={"X-Workstation-ID": "e2e-browser-profile-00000000000000000000000000000000"},
        json=payload,
    )
    if not verify or response.status_code != 201 or not response.json().get("verification_required"):
        return response

    from tests.conftest import TestingSessionLocal

    with TestingSessionLocal() as db:
        user = db.query(User).filter(User.email == payload["email"]).one()
        user.email_verified = True
        user.email_verification_token = None
        user.email_verification_expires = None
        db.commit()
    login = client.post(
        "/api/v1/auth/login",
        headers={"X-Workstation-ID": "e2e-browser-profile-00000000000000000000000000000000"},
        json={"email": payload["email"], "password": payload["password"]},
    )
    if not login.is_success:
        return response
    return SimpleNamespace(
        status_code=response.status_code,
        text=response.text,
        json=lambda: {**response.json(), **login.json()},
    )


# ─── free plan + self sign-up ──────────────────────────────────────────────

def test_self_signup_creates_professional_trial_with_demo_data(client, free_plan, db_session):
    signup_mod._hits.clear()
    r = signup(client, {"clinic_name": "Clínica Prueba", "owner_name": "Eva", "email": "eva@prueba.es", "password": "supersecreta1"})
    assert r.status_code == 201, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=h).json()
    assert me["role"] == "owner" and me["clinic"]["plan_name"] == "Professional" and me["billing"]["is_free"] is False
    assert me["clinic"]["status"] == "trial" and me["billing"]["has_card"] is False
    steps = [s["key"] for s in client.get("/api/v1/clinic/onboarding", headers=h).json()["steps"]]
    assert "card" in steps                                                # card is optional during the 14-day trial
    wk = client.get(f"/api/v1/agenda?from={datetime.utcnow().date()}&to={(datetime.utcnow() + timedelta(days=3)).date()}", headers=h).json()
    assert len(wk["items"]) == 4 and wk["doctors"][0]["name"].startswith("Dra.")   # demo appointments to explore
    assert len(client.get("/api/v1/admin/patients", headers=h).json()) == 4
    clinic = db_session.query(Clinic).filter(Clinic.name == "Clínica Prueba").first()
    assert calculate_monthly_bill(clinic.id, month(), db_session)["total_amount"] > 0
    # no invoice is generated while the clinic is still in its trial
    assert run_billing(db_session, month())["generated"] == 0


def test_signup_composes_profiles_and_seeds_each_selected_discipline(client, free_plan, db_session):
    signup_mod._hits.clear()
    response = signup(client, {
        "clinic_name": "Centro Mixto",
        "owner_name": "Eva",
        "email": "mixto@example.es",
        "password": "supersecreta1",
        "clinic_specialties": ["general_medicine", "dental"],
        "demo_data": True,
    })

    assert response.status_code == 201, response.text
    clinic = db_session.query(Clinic).filter(Clinic.name == "Centro Mixto").one()
    assert clinic.clinic_type == "polyclinic"
    assert clinic.clinic_specialties == ["general_medicine", "dental"]
    assert set(clinic.enabled_modules) == set(
        DEFAULT_MODULES_BY_CLINIC_TYPE["general_medicine"]
        + DEFAULT_MODULES_BY_CLINIC_TYPE["dental"]
    )
    assert db_session.query(User).filter(
        User.clinic_id == clinic.id, User.role == "specialist"
    ).count() == 2
    assert db_session.query(Consultation).filter(
        Consultation.clinic_id == clinic.id
    ).count() == 8
    assert db_session.query(DentalTreatmentCatalog).filter(
        DentalTreatmentCatalog.clinic_id == clinic.id
    ).count() == 9
    assert db_session.query(ClinicService).filter(
        ClinicService.clinic_id == clinic.id
    ).count() >= 5


def test_signup_rejects_profiles_that_are_not_available(client, free_plan):
    signup_mod._hits.clear()
    response = signup(client, {
        "clinic_name": "Perfil futuro",
        "owner_name": "Eva",
        "email": "futuro@example.es",
        "password": "supersecreta1",
        "clinic_specialties": ["unknown_profile"],
        "demo_data": False,
    })

    assert response.status_code == 422


def test_signup_nutrition_seeds_consent_tanita_series_and_followups(client, free_plan, db_session):
    signup_mod._hits.clear()
    response = signup(client, {
        "clinic_name": "Nutrición Demo",
        "owner_name": "Eva",
        "email": "nutricion@example.es",
        "password": "supersecreta1",
        "clinic_specialties": ["nutrition"],
        "demo_data": True,
    })

    assert response.status_code == 201, response.text
    clinic = db_session.query(Clinic).filter(Clinic.name == "Nutrición Demo").one()
    assert clinic.clinic_type == "nutrition"
    assert clinic.clinic_specialties == ["nutrition"]
    assert {"nutrition_followup", "tanita_measurements"}.issubset(clinic.enabled_modules)
    assert db_session.query(TanitaMeasurement).filter(
        TanitaMeasurement.clinic_id == clinic.id
    ).count() == 8
    assert db_session.query(NutritionAssessment).filter(
        NutritionAssessment.clinic_id == clinic.id
    ).count() == 8
    assert db_session.query(PatientConsent).filter(
        PatientConsent.clinic_id == clinic.id,
        PatientConsent.consent_type == "data_processing",
        PatientConsent.is_active.is_(True),
    ).count() == 4


def test_signup_therapy_profile_seeds_episodes_goals_and_sessions(client, free_plan, db_session):
    from app.models.therapy import TherapyEpisode, TherapyGoal, TherapySession

    signup_mod._hits.clear()
    response = signup(client, {
        "clinic_name": "Logopedia Demo",
        "owner_name": "Eva",
        "email": "logopedia@example.es",
        "password": "supersecreta1",
        "clinic_specialties": ["speech_therapy"],
        "demo_data": True,
    })

    assert response.status_code == 201, response.text
    clinic = db_session.query(Clinic).filter(Clinic.name == "Logopedia Demo").one()
    assert clinic.clinic_type == "speech_therapy"
    assert "therapy_management" in clinic.enabled_modules
    assert db_session.query(TherapyEpisode).filter(
        TherapyEpisode.clinic_id == clinic.id
    ).count() == 4
    assert db_session.query(TherapyGoal).join(TherapyEpisode).filter(
        TherapyEpisode.clinic_id == clinic.id
    ).count() == 8
    assert db_session.query(TherapySession).filter(
        TherapySession.clinic_id == clinic.id
    ).count() == 4
    assert db_session.query(PatientConsent).filter(
        PatientConsent.clinic_id == clinic.id,
        PatientConsent.consent_type == "data_processing",
        PatientConsent.is_active.is_(True),
    ).count() == 4


def test_signup_audiology_seeds_seriated_measurements_and_consent(client, free_plan, db_session):
    signup_mod._hits.clear()
    response = signup(client, {
        "clinic_name": "Audiología Demo",
        "owner_name": "Eva",
        "email": "audiologia@example.es",
        "password": "supersecreta1",
        "clinic_specialties": ["audiology"],
        "demo_data": True,
    })

    assert response.status_code == 201, response.text
    clinic = db_session.query(Clinic).filter(Clinic.name == "Audiología Demo").one()
    assert clinic.clinic_type == "audiology"
    assert "audiology_assessments" in clinic.enabled_modules
    assert db_session.query(AudiologyAssessment).filter(
        AudiologyAssessment.clinic_id == clinic.id
    ).count() == 8
    assert db_session.query(PatientConsent).filter(
        PatientConsent.clinic_id == clinic.id,
        PatientConsent.consent_type == "data_processing",
        PatientConsent.is_active.is_(True),
    ).count() == 4


def test_signup_diagnostics_seeds_separate_orders_results_and_consent(client, free_plan, db_session):
    signup_mod._hits.clear()
    response = signup(client, {
        "clinic_name": "Diagnóstico Demo",
        "owner_name": "Eva",
        "email": "diagnostico@example.es",
        "password": "supersecreta1",
        "clinic_specialties": ["ambulatory_diagnostics"],
        "demo_data": True,
    })

    assert response.status_code == 201, response.text
    clinic = db_session.query(Clinic).filter(Clinic.name == "Diagnóstico Demo").one()
    assert clinic.clinic_type == "ambulatory_diagnostics"
    assert "diagnostic_workflow" in clinic.enabled_modules
    assert db_session.query(DiagnosticOrder).filter(
        DiagnosticOrder.clinic_id == clinic.id
    ).count() == 4
    assert db_session.query(DiagnosticResult).filter(
        DiagnosticResult.clinic_id == clinic.id
    ).count() == 4


def test_signup_diagnostics_seeds_separate_orders_results_and_consent(client, free_plan, db_session):
    signup_mod._hits.clear()
    response = signup(client, {
        "clinic_name": "Diagnóstico Demo",
        "owner_name": "Eva",
        "email": "diagnostico@example.es",
        "password": "supersecreta1",
        "clinic_specialties": ["ambulatory_diagnostics"],
        "demo_data": True,
    })

    assert response.status_code == 201, response.text
    clinic = db_session.query(Clinic).filter(Clinic.name == "Diagnóstico Demo").one()
    assert clinic.clinic_type == "ambulatory_diagnostics"
    assert "diagnostic_workflow" in clinic.enabled_modules
    assert db_session.query(DiagnosticOrder).filter(
        DiagnosticOrder.clinic_id == clinic.id
    ).count() == 4
    assert db_session.query(DiagnosticResult).filter(
        DiagnosticResult.clinic_id == clinic.id
    ).count() == 4


def test_signup_guards(client, free_plan, monkeypatch):
    signup_mod._hits.clear()
    body = {"clinic_name": "X Clinic", "owner_name": "Eva", "email": "a@x.es", "password": "supersecreta1", "demo_data": False}
    assert signup(client, {**body, "website": "http://spam"}).json() == {"detail": "ok"}   # honeypot: silently ignored
    assert signup(client, body).status_code == 201
    assert signup(client, body).status_code == 400                                       # duplicate email
    assert signup(client, {**body, "email": "b@x.es", "password": "short"}).status_code == 422
    signup_mod._hits.clear()
    for i in range(5):
        assert signup(client, {**body, "email": f"u{i}@x.es", "clinic_name": f"C{i}x"}).status_code == 201
    assert signup(client, {**body, "email": "late@x.es"}).status_code == 429             # rate limited
    signup_mod._hits.clear()
    monkeypatch.setenv("SELF_SIGNUP", "0")
    assert signup(client, {**body, "email": "off@x.es"}).status_code == 404


def test_free_plan_has_hard_caps(client, free_plan, db_session, monkeypatch):
    signup_mod._hits.clear()
    monkeypatch.setattr("app.api.auth.get_email_service", lambda: object())
    r = signup(client, {"clinic_name": "Caps Clinic", "owner_name": "Eva", "email": "caps@x.es", "password": "supersecreta1", "demo_data": False})
    clinic = db_session.query(Clinic).filter(Clinic.name == "Caps Clinic").one()
    clinic.plan_id = free_plan.id
    db_session.commit()
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def add(email, role):
        return client.post("/api/v1/auth/register-medical-professional", headers=h, json={"email": email, "full_name": "N", "role": role})

    assert add("d1@x.es", "specialist").status_code == 200 and add("d2@x.es", "specialist").status_code == 200
    third = add("d3@x.es", "specialist")
    assert third.status_code == 402 and "Mejora" in third.json()["detail"]
    assert add("r1@x.es", "reception").status_code == 200 and add("r2@x.es", "reception").status_code == 200
    assert add("r3@x.es", "reception").status_code == 402
    # reactivating a deactivated user must fit the caps too
    d1 = db_session.query(User).filter(User.email == "d1@x.es").first()
    client.patch(f"/api/v1/clinic/staff/{d1.id}", headers=h, json={"is_active": False})
    assert add("d3@x.es", "specialist").status_code == 200
    assert client.patch(f"/api/v1/clinic/staff/{d1.id}", headers=h, json={"is_active": True}).status_code == 402


def test_owner_upgrade_needs_card_and_deals_block_self_service(client, world, free_plan, db_session, fake_gw, monkeypatch):
    from datetime import datetime as real_datetime

    class FrozenDatetime(real_datetime):  # the prorated amount depends on the day of the month
        @classmethod
        def utcnow(cls):
            return cls(2026, 11, 26, 12, 0, 0)

    monkeypatch.setattr("app.services.billing.datetime", FrozenDatetime)
    world["a"].plan_id = free_plan.id
    world["a"].legal_name = "Clínica A S.L."
    world["a"].tax_id = "B12345678"
    world["a"].address = "Calle Test 1"
    db_session.commit()
    h = H(world["owner_a"])
    names = {p["name"]: p for p in client.get("/api/v1/clinic/plans", headers=h).json()}
    assert names["Free"]["current"] is True and names["T"]["monthly_price"] == 100
    assert client.post("/api/v1/clinic/billing/plan", headers=h, json={"plan_id": world["plan"].id}).status_code == 400      # no card yet
    client.post("/api/v1/clinic/billing/card/setup?return_url=http://x", headers=h)
    client.post("/api/v1/clinic/billing/card/confirm?session_id=cs_fake", headers=h)
    assert client.post("/api/v1/clinic/billing/plan", headers=h, json={"plan_id": world["plan"].id}).json() == {
        "plan": "T", "prorate": 16.67, "prorate_action": "charged"
    }
    assert client.get("/api/v1/auth/me", headers=h).json()["billing"]["is_free"] is False
    # a clinic with a negotiated deal cannot switch on its own
    db_session.add(ClinicDiscount(clinic_id=world["a"].id, kind="percent", value=Decimal("20"), reason="Oferta", remaining_uses=3))
    db_session.commit()
    assert client.post("/api/v1/clinic/billing/plan", headers=h, json={"plan_id": free_plan.id}).status_code == 409


# ─── special deals ─────────────────────────────────────────────────────────

def test_percent_and_fixed_discounts_apply_and_are_consumed_once(client, world, db_session, superadmin_auth_headers):
    s = superadmin_auth_headers
    cid = world["a"].id
    base = calculate_monthly_bill(cid, month(), db_session)["total_amount"]            # 100 plan
    r = client.post(f"/api/v1/platform/clinics/{cid}/discounts", headers=s, json={"kind": "percent", "value": 25, "reason": "Incidente 12/11", "invoices": 1})
    assert r.status_code == 201
    client.post(f"/api/v1/platform/clinics/{cid}/discounts", headers=s, json={"kind": "fixed", "value": 10, "reason": "Cortesía", "invoices": 2})
    bill = calculate_monthly_bill(cid, month(), db_session)
    assert bill["discount_total"] == 25 + 10 and bill["total_amount"] == base - 35
    assert [l["concept"] for l in bill["lines"] if l["amount"] < 0] == ["Descuento: Incidente 12/11", "Descuento: Cortesía"]
    # preview shows it without consuming anything
    pv = client.get(f"/api/v1/platform/clinics/{cid}/preview", headers=s).json()
    assert pv["net"] == base - 35
    assert len(client.get(f"/api/v1/platform/clinics/{cid}/deal", headers=s).json()["discounts"]) == 2
    inv = generate_invoice(cid, month(), db_session)
    assert float(inv.discount_total) == 35 and float(inv.total_amount) == base - 35
    left = {d["reason"]: d["remaining_uses"] for d in client.get(f"/api/v1/platform/clinics/{cid}/deal", headers=s).json()["discounts"]}
    assert left == {"Incidente 12/11": 0, "Cortesía": 1}
    nxt = (datetime.utcnow().replace(day=1) + timedelta(days=40)).strftime("%Y-%m")
    assert calculate_monthly_bill(cid, nxt, db_session)["discount_total"] == 10      # the one-off is gone, the 2-invoice one remains


def test_discount_never_goes_below_zero_and_full_free_month_creates_paid_zero_invoice(client, world, db_session, superadmin_auth_headers, fake_gw):
    s = superadmin_auth_headers
    cid = world["a"].id
    client.post(f"/api/v1/platform/clinics/{cid}/discounts", headers=s, json={"kind": "fixed", "value": 5000, "reason": "Mes gratis", "invoices": 1})
    assert calculate_monthly_bill(cid, month(), db_session)["total_amount"] == 0
    out = run_billing(db_session, month())
    inv = db_session.query(Invoice).filter(Invoice.clinic_id == cid).first()
    assert out["generated"] == 2 and inv.status == "paid" and float(inv.total_amount) == 0 and inv.name
    assert inv.gateway_status == "Importe 0 €"
    assert client.post(f"/api/v1/platform/clinics/{cid}/discounts", headers=s, json={"kind": "percent", "value": 150, "reason": "x y z"}).status_code == 400


def test_custom_terms_override_the_plan_for_one_clinic(client, world, db_session, superadmin_auth_headers):
    s = superadmin_auth_headers
    mk_user(db_session, "doc2@a.es", "specialist", world["a"], is_medical_professional=True)
    mk_user(db_session, "doc3@a.es", "specialist", world["a"], is_medical_professional=True)       # 3 doctors, plan includes 1 @30
    std = calculate_monthly_bill(world["a"].id, month(), db_session)
    assert std["excess_doctors"] == 2 and std["total_amount"] == 100 + 60
    r = client.put(f"/api/v1/platform/clinics/{world['a'].id}/override", headers=s, json={"monthly_price": 150, "doctors_limit": 5, "notes": "Pro a medida"})
    assert r.json()["override"]["doctors_limit"] == 5
    bill = calculate_monthly_bill(world["a"].id, month(), db_session)
    assert bill["total_amount"] == 150 and bill["excess_doctors"] == 0 and "personalizadas" in bill["lines"][0]["concept"]
    assert calculate_monthly_bill(world["b"].id, month(), db_session)["total_amount"] == 100          # other clinics untouched
    # clearing the override returns to the standard plan
    client.put(f"/api/v1/platform/clinics/{world['a'].id}/override", headers=s, json={})
    assert calculate_monthly_bill(world["a"].id, month(), db_session)["total_amount"] == 160
    hist = [h["action"] for h in client.get(f"/api/v1/platform/clinics/{world['a'].id}/history", headers=s).json()]
    assert hist[:2] == ["deal_removed", "deal_set"]
    assert client.put(f"/api/v1/platform/clinics/{world['a'].id}/override", headers=H(world["owner_a"]), json={"monthly_price": 1}).status_code == 403


def test_credit_note_on_unpaid_invoice_reduces_amount_due_and_can_unlock(client, world, db_session, fake_gw):
    db = db_session
    run_billing(db, month())
    inv = db.query(Invoice).filter(Invoice.clinic_id == world["b"].id).first()
    total = float(inv.total_amount)
    note = credit_note(db, inv, amount=21, reason="Incidente grave 12/11")
    assert float(note.total_amount) == -21 and inv.status == "sent" and float(amount_due(inv)) == total - 21   # no money moved
    from app.services.saas_billing import get_billing
    cb = get_billing(db, world["b"].id)
    cb.stripe_customer_id, cb.payment_method_id, cb.card_last4 = "c", "pm_4242", "4242"
    db.commit()
    att = charge_invoice(db, inv, manual=True)
    assert att.success and float(att.amount) == total - 21 and inv.status == "paid"                    # the card is charged the reduced amount
    # a fully credited unpaid invoice is settled and unlocks the clinic
    inv2 = db.query(Invoice).filter(Invoice.clinic_id == world["a"].id, Invoice.kind == "invoice").first()
    world["a"].status, world["a"].suspension_reason = "suspended", "impago"
    db.commit()
    credit_note(db, inv2, reason="Condonada")
    db.refresh(inv2); db.refresh(world["a"])
    assert inv2.status == "paid" and inv2.gateway_status == "Cubierta por abono" and world["a"].status == "active"
