"""Plytix-style invoice lines (charge/discount), packages (bonos), first-visit discount, patient invoice e-mail/PDF, public page."""
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.models.clinic_ops import ClinicService, PatientInvoice
from app.models.consultation import Consultation, Payment
from app.models.plan import Invoice
from app.services.billing import calculate_monthly_bill, generate_invoice
from tests.test_clinic_ops import H, enable, make_consultation, mk_user, world  # noqa: F401


def month():
    return datetime.utcnow().strftime("%Y-%m")


def new_consultation(world, svc, patient=None, price="60", days=1):
    db = world["db"]
    c = Consultation(patient_id=(patient or world["pat_a"]).id, doctor_id=world["doc_a"].id, clinic_id=world["a"].id, specialty="G",
                     scheduled_at=datetime.utcnow() + timedelta(days=days), status="confirmed", price=Decimal(price),
                     service_id=svc.id if svc else None)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


# ─── Plytix "invoice set up": discount + charge lines, recurring/one-time ───

def test_charge_and_discount_lines_mix_like_plytix_invoice_setup(client, world, db_session, superadmin_auth_headers):
    s = superadmin_auth_headers
    cid = world["a"].id
    base = calculate_monthly_bill(cid, month(), db_session)["total_amount"]          # 100
    post = lambda body: client.post(f"/api/v1/platform/clinics/{cid}/discounts", headers=s, json=body)  # noqa: E731
    assert post({"line_type": "charge", "kind": "fixed", "value": 50, "reason": "Alta y formación", "invoices": 1}).status_code == 201   # one-time fee
    assert post({"line_type": "charge", "kind": "percent", "value": 5, "reason": "x y z"}).status_code == 400                           # charges are fixed amounts
    post({"line_type": "discount", "kind": "percent", "value": 10, "reason": "Fidelidad", "invoices": None})                           # recurring, no expiry
    bill = calculate_monthly_bill(cid, month(), db_session)
    # 10% applies to the gross INCLUDING the one-time charge: (100 + 50) * 10% = 15
    assert bill["discount_total"] == 15 and bill["total_amount"] == base + 50 - 15
    concepts = [l["concept"] for l in bill["lines"]]
    assert "Cargo: Alta y formación" in concepts and "Descuento: Fidelidad" in concepts
    inv = generate_invoice(cid, month(), db_session)
    assert float(inv.total_amount) == base + 50 - 15
    nxt = (datetime.utcnow().replace(day=1) + timedelta(days=40)).strftime("%Y-%m")
    again = calculate_monthly_bill(cid, nxt, db_session)
    assert again["total_amount"] == base - 10 and not any(l["concept"].startswith("Cargo") for l in again["lines"])   # charge expired, discount stays
    deal = client.get(f"/api/v1/platform/clinics/{cid}/deal", headers=s).json()["discounts"]
    assert {d["line_type"] for d in deal} == {"charge", "discount"}


# ─── bonos ─────────────────────────────────────────────────────────────────

def test_package_is_sold_once_and_consumed_per_consultation(client, world, db_session):
    db = db_session
    svc = ClinicService(clinic_id=world["a"].id, name="Revisión", price=Decimal("40"), tax_pct=0)
    db.add(svc)
    db.commit()
    h = H(world["recep_a"])
    r = client.post("/api/v1/clinic/packages", headers=h, json={"patient_id": world["pat_a"].id, "name": "Bono 3 revisiones", "sessions": 3, "price": 90, "service_id": svc.id})
    assert r.status_code == 201, r.text
    assert r.json()["invoice"]["total"] == 90.0 and r.json()["remaining"] == 3
    pkg_id = r.json()["id"]
    # each invoiced consultation consumes a session instead of creating an invoice
    for i in range(3):
        c = new_consultation(world, svc, days=i + 1)
        out = client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=h)
        assert out.status_code == 201 and out.json() == []
        pay = db.query(Payment).filter(Payment.consultation_id == c.id).first()
        assert float(pay.amount) == 30.0 and pay.method == "package" and pay.status == "completed"      # doctor's share still counts
        assert client.post(f"/api/v1/clinic/invoices/from-consultation/{c.id}", headers=h).status_code == 409   # never consumed twice
    pk = client.get(f"/api/v1/clinic/patients/{world['pat_a'].id}/packages", headers=h).json()[0]
    assert pk["id"] == pkg_id and pk["remaining"] == 0 and pk["status"] == "exhausted"
    # 4th consultation: package exhausted -> normal invoice
    c4 = new_consultation(world, svc, days=5)
    assert len(client.post(f"/api/v1/clinic/invoices/from-consultation/{c4.id}", headers=h).json()) == 1
    # a package for service X does not cover service Y
    other = ClinicService(clinic_id=world["a"].id, name="Otra", price=Decimal("20"), tax_pct=0)
    db.add(other)
    db.commit()
    client.post("/api/v1/clinic/packages", headers=h, json={"patient_id": world["pat_b"].id, "name": "x bono", "sessions": 2, "price": 10})
    assert client.post("/api/v1/clinic/packages", headers=H(world["owner_b"]), json={"patient_id": world["pat_a"].id, "name": "x bono", "sessions": 2, "price": 10}).status_code == 404


def test_package_respects_service_and_expiry(client, world, db_session):
    db = db_session
    a = ClinicService(clinic_id=world["a"].id, name="A", price=Decimal("40"), tax_pct=0)
    b = ClinicService(clinic_id=world["a"].id, name="B", price=Decimal("40"), tax_pct=0)
    db.add_all([a, b])
    db.commit()
    h = H(world["recep_a"])
    pid = client.post("/api/v1/clinic/packages", headers=h, json={"patient_id": world["pat_a"].id, "name": "Solo A", "sessions": 2, "price": 60, "service_id": a.id}).json()["id"]
    cb = new_consultation(world, b)
    assert len(client.post(f"/api/v1/clinic/invoices/from-consultation/{cb.id}", headers=h).json()) == 1   # service B: invoiced normally
    from app.models.clinic_ops import PatientPackage
    from datetime import date
    db.query(PatientPackage).filter(PatientPackage.id == pid).update({"valid_until": date.today() - timedelta(days=1)})
    db.commit()
    ca = new_consultation(world, a, days=2)
    assert len(client.post(f"/api/v1/clinic/invoices/from-consultation/{ca.id}", headers=h).json()) == 1   # expired package ignored


# ─── first visit discount ──────────────────────────────────────────────────

def test_first_visit_discount_applies_once_and_free_visit_is_settled(client, world, db_session):
    db = db_session
    svc = ClinicService(clinic_id=world["a"].id, name="Primera", price=Decimal("60"), tax_pct=0, first_visit_discount_pct=Decimal("50"))
    free = ClinicService(clinic_id=world["a"].id, name="Gratis", price=Decimal("60"), tax_pct=0, first_visit_discount_pct=Decimal("100"))
    db.add_all([svc, free])
    db.commit()
    h = H(world["recep_a"])
    c1 = new_consultation(world, svc)
    inv = client.post(f"/api/v1/clinic/invoices/from-consultation/{c1.id}", headers=h).json()[0]
    assert inv["total"] == 30.0 and inv["status"] == "issued"
    detail = client.get(f"/api/v1/clinic/invoices/{inv['id']}", headers=h).json()
    assert [l["description"][:9] for l in detail["lines"]] == ["Primera —", "Descuento"] and detail["lines"][1]["unit_price"] == -30.0
    c2 = new_consultation(world, svc, days=2)
    assert client.post(f"/api/v1/clinic/invoices/from-consultation/{c2.id}", headers=h).json()[0]["total"] == 60.0   # no longer the first visit
    # a free first consultation is issued, numbered and settled at once; the doctor's earnings record is 0
    from app.models.user import Patient
    newp = Patient(full_name="Nuevo Paciente", email="nuevo@a.es", clinic_id=world["a"].id)
    db.add(newp)
    db.commit()
    c4 = new_consultation(world, free, patient=newp, days=4)
    out = client.post(f"/api/v1/clinic/invoices/from-consultation/{c4.id}", headers=h).json()[0]
    assert out["total"] == 0 and out["status"] == "paid" and out["payment_method"] == "bonificada" and out["number"]
    assert float(db.query(Payment).filter(Payment.consultation_id == c4.id).first().amount) == 0.0


# ─── agenda search / specialty filter ───────────────────────────────────────

def test_agenda_search_by_patient_and_specialty_filter(client, world, db_session):
    db = db_session
    world["doc_a"].specialty = "Cardiología"
    derm = mk_user(db, "derm@a.es", "specialist", world["a"], is_medical_professional=True, specialty="Dermatología")
    from app.models.user import Patient
    maria = Patient(full_name="María Fernández", email="maria@a.es", phone="655111222", clinic_id=world["a"].id)
    db.add(maria)
    db.commit()
    c1 = new_consultation(world, None, patient=maria, days=3)                 # Cardiología (doc_a)
    c2 = Consultation(patient_id=world["pat_a"].id, doctor_id=derm.id, clinic_id=world["a"].id, specialty="Dermatología",
                      scheduled_at=datetime.utcnow() + timedelta(days=4), status="confirmed", reason_for_visit="Lunar sospechoso")
    db.add(c2)
    db.commit()
    h = H(world["recep_a"])
    # patient search: by name (accent-insensitive not required), phone, reason, doctor
    ids = lambda q, **kw: [r["id"] for r in client.get("/api/v1/agenda/search", params={"q": q, **kw}, headers=h).json()["results"]]  # noqa: E731
    assert ids("fernández") == [c1.id] and ids("655111") == [c1.id]
    assert ids("lunar") == [c2.id] and ids("derm") == [c2.id]
    assert set(ids("a.es")) == {c1.id, c2.id}                                   # e-mail match
    assert ids("a.es", specialty="Dermatología") == [c2.id]
    assert ids("zzzz") == []
    assert client.get("/api/v1/agenda/search?q=a", headers=h).status_code == 422   # at least 2 characters
    assert client.get("/api/v1/agenda/search?q=maria", headers=H(world["owner_b"])).json()["results"] == []   # tenant isolation
    # a doctor only finds their own appointments
    assert [r["id"] for r in client.get("/api/v1/agenda/search?q=a.es", headers=H(world["doc_a"])).json()["results"]] == [c1.id]
    d = datetime.utcnow().date()
    wk = lambda **kw: client.get("/api/v1/agenda/", params={"from": d, "to": d + timedelta(days=7), **kw}, headers=h).json()  # noqa: E731
    full = wk()
    assert set(full["specialties"]) == {"Cardiología", "Dermatología"} and len(full["items"]) == 2
    only = wk(specialty="Dermatología")
    assert [i["id"] for i in only["items"]] == [c2.id] and [x["name"] for x in only["doctors"]] == ["derm"]
    assert set(only["specialties"]) == {"Cardiología", "Dermatología"}            # the picker keeps every option


# ─── patient invoice PDF + e-mail ──────────────────────────────────────────

def test_patient_invoice_pdf_and_email(client, world, db_session, capsys, monkeypatch):
    def fake_send_invoice_email(**kwargs):
        print("patient invoice")
        return "fake-postmark-message-id"

    monkeypatch.setattr("app.services.postmark.send_invoice_email", fake_send_invoice_email)
    h = H(world["recep_a"])
    inv = client.post("/api/v1/clinic/invoices", headers=h, json={"patient_id": world["pat_a"].id, "lines": [{"description": "Consulta", "unit_price": 40}]}).json()
    assert client.get(f"/api/v1/clinic/invoices/{inv['id']}/pdf", headers=h).content[:4] == b"%PDF"
    assert client.get(f"/api/v1/clinic/invoices/{inv['id']}/pdf", headers=H(world["owner_b"])).status_code == 404
    assert client.post(
        f"/api/v1/clinic/invoices/{inv['id']}/send",
        headers=h,
        json={"emails": ["ana@a.es"]},
    ).json() == {"sent": True, "to": ["ana@a.es"]}
    assert "patient invoice" in capsys.readouterr().out
    # with the clinic setting on, every invoice is e-mailed automatically
    assert client.patch("/api/v1/clinic/settings", headers=H(world["owner_a"]), json={"email_invoices": True}).json()["email_invoices"] is True
    client.post("/api/v1/clinic/invoices", headers=h, json={"patient_id": world["pat_a"].id, "lines": [{"description": "Otra", "unit_price": 10}]})
    assert "patient invoice" in capsys.readouterr().out
    assert client.post(f"/api/v1/clinic/invoices/{inv['id']}/send", headers=H(world["doc_a"])).status_code == 403


def test_public_clinic_page(client, world, db_session):
    db_session.add(ClinicService(clinic_id=world["a"].id, name="Revisión", price=Decimal("40"), tax_pct=0, first_visit_discount_pct=Decimal("100")))
    db_session.commit()
    r = client.get("/api/v1/public/c/a")
    assert r.status_code == 200
    d = r.json()
    assert d["name"] == "A" and d["services"][0]["first_visit_discount_pct"] == 100 and d["booking"] is False
    assert [t["name"] for t in d["team"]] == ["doc"] and "email" in d
    enable(db_session, world["a"], "online_booking")
    assert client.get("/api/v1/public/c/a").json()["booking"] is True
    assert client.get("/api/v1/public/c/nope").status_code == 404
