"""Patient portal, signatures, documents list, plan history and bill preview."""
from datetime import datetime, timedelta
from decimal import Decimal

from app.core.config import get_settings
from app.models.clinic_ops import PatientInvoice
from app.models.consultation import Consultation
from tests.test_clinic_ops import H, enable, make_consultation, mk_user, world  # noqa: F401

PNG = "data:image/png;base64,iVBORw0KGgo="


def portal_token(client, world, email="ana@a.es"):
    from app.api import portal
    from app.core.security import blind_index

    link = portal._login_link_token(blind_index(email))
    r = client.post("/api/v1/portal/verify", json={"token": link})
    return r


def test_portal_requires_addon_and_never_leaks_which_emails_exist(client, world):
    # unknown/known e-mail answer identically
    a = client.post("/api/v1/portal/login-link", json={"email": "ana@a.es"})
    b = client.post("/api/v1/portal/login-link", json={"email": "nadie@x.es"})
    assert a.status_code == b.status_code == 200 and a.json() == b.json()
    assert portal_verify_status(client, world) == 403          # clinic has no patient_portal add-on
    enable(world["db"], world["a"], "patient_portal")
    assert portal_verify_status(client, world) == 200


def test_portal_login_email_link_completes_patient_session(client, world, monkeypatch):
    from urllib.parse import parse_qs, urlparse

    from app.api import portal

    class Mail:
        links = []

        def send_portal_link(self, to, name, url, clinic_name, language="es", metadata=None):
            self.links.append((to, url, clinic_name))

    mail = Mail()
    monkeypatch.setattr(portal, "get_email_service", lambda: mail)
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://klinetrix.example")
    enable(world["db"], world["a"], "patient_portal")

    response = client.post("/api/v1/portal/login-link", json={"email": "ana@a.es"})

    assert response.status_code == 200
    assert len(mail.links) == 1
    recipient, url, clinic_name = mail.links[0]
    assert recipient == "ana@a.es" and clinic_name == "Klinetrix"
    assert url.startswith("https://klinetrix.example/portal/verify?token=")
    token = parse_qs(urlparse(url).query)["token"][0]
    verified = client.post("/api/v1/portal/verify", json={"token": token})
    assert verified.status_code == 200
    headers = {"Authorization": f"Bearer {verified.json()['access_token']}"}
    assert client.get("/api/v1/portal/me", headers=headers).json()["full_name"] == "Ana A"


def test_portal_login_combines_matching_email_across_enabled_clinics(client, world, db_session, monkeypatch):
    from urllib.parse import parse_qs, urlparse

    enable(db_session, world["a"], "patient_portal")
    enable(db_session, world["b"], "patient_portal")
    world["pat_b"].email = world["pat_a"].email
    world["pat_b"].full_name = "Ana B"
    db_session.commit()
    appointment_a = make_consultation(world)
    appointment_a.scheduled_at = datetime.utcnow() + timedelta(days=2)
    appointment_b = make_consultation(world)
    appointment_b.patient_id = world["pat_b"].id
    appointment_b.doctor_id = world["doc_b"].id
    appointment_b.clinic_id = world["b"].id
    appointment_b.scheduled_at = datetime.utcnow() + timedelta(days=3)
    db_session.add_all([
        PatientInvoice(clinic_id=world["a"].id, number="A-PORTAL", issue_date=datetime.utcnow().date(),
                       patient_id=world["pat_a"].id, subtotal=Decimal("20"), total=Decimal("20"), status="issued"),
        PatientInvoice(clinic_id=world["b"].id, number="B-PORTAL", issue_date=datetime.utcnow().date(),
                       patient_id=world["pat_b"].id, subtotal=Decimal("30"), total=Decimal("30"), status="issued"),
    ])
    db_session.commit()
    document_a = client.post("/api/v1/documents", headers=H(world["doc_a"]), json={
        "patient_id": world["pat_a"].id, "doc_type": "attendance", "body": "Informe A",
    }).json()
    document_b = client.post("/api/v1/documents", headers=H(world["doc_b"]), json={
        "patient_id": world["pat_b"].id, "doc_type": "attendance", "body": "Informe B",
    }).json()

    class Mail:
        links = []

        def send_portal_link(self, to, name, url, clinic_name, language="es", metadata=None):
            self.links.append((to, url, clinic_name))

    mail = Mail()
    from app.api import portal
    monkeypatch.setattr(portal, "get_email_service", lambda: mail)
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://klinetrix.example")

    response = client.post("/api/v1/portal/login-link", json={"email": "ana@a.es"})

    assert response.status_code == 200
    assert len(mail.links) == 1
    assert mail.links[0][2] == "Klinetrix"
    token = parse_qs(urlparse(mail.links[0][1]).query)["token"][0]
    verified = client.post("/api/v1/portal/verify", json={"token": token})
    assert verified.status_code == 200
    headers = {"Authorization": f"Bearer {verified.json()['access_token']}"}
    me = client.get("/api/v1/portal/me", headers=headers).json()
    assert {clinic["name"] for clinic in me["clinics"]} == {"A", "B"}
    appointments = client.get("/api/v1/portal/appointments", headers=headers).json()
    assert {appointment["id"] for appointment in appointments} == {appointment_a.id, appointment_b.id}
    assert {appointment["clinic"]["name"] for appointment in appointments} == {"A", "B"}
    documents = client.get("/api/v1/portal/documents", headers=headers).json()
    assert {document["id"] for document in documents} == {document_a["id"], document_b["id"]}
    assert {document["clinic"]["name"] for document in documents} == {"A", "B"}
    invoices = client.get("/api/v1/portal/invoices", headers=headers).json()
    assert {invoice["number"] for invoice in invoices} == {"A-PORTAL", "B-PORTAL"}
    assert {invoice["clinic"]["name"] for invoice in invoices} == {"A", "B"}


def test_portal_global_session_ignores_matching_email_in_clinic_without_addon(client, world, db_session):
    enable(db_session, world["a"], "patient_portal")
    world["pat_b"].email = world["pat_a"].email
    appointment_b = make_consultation(world)
    appointment_b.patient_id = world["pat_b"].id
    appointment_b.doctor_id = world["doc_b"].id
    appointment_b.clinic_id = world["b"].id
    db_session.commit()

    token = portal_token(client, world).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/v1/portal/me", headers=headers).json()
    assert {clinic["name"] for clinic in me["clinics"]} == {"A"}
    assert client.get("/api/v1/portal/appointments", headers=headers).json() == []


def test_portal_link_expires_after_30_minutes_and_is_one_time(client, world, monkeypatch):
    from urllib.parse import parse_qs, urlparse

    import jwt

    from app.api import portal

    enable(world["db"], world["a"], "patient_portal")

    class Mail:
        links = []

        def send_portal_link(self, to, name, url, clinic_name, language="es", metadata=None):
            self.links.append(url)

    mail = Mail()
    monkeypatch.setattr(portal, "get_email_service", lambda: mail)
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://telemed.example")
    client.post("/api/v1/portal/login-link", json={"email": "ana@a.es"})
    token = parse_qs(urlparse(mail.links[0]).query)["token"][0]
    payload = jwt.decode(token, portal.settings.SECRET_KEY, algorithms=[portal.settings.ALGORITHM])
    remaining = datetime.utcfromtimestamp(payload["exp"]) - datetime.utcnow()
    assert timedelta(minutes=29) < remaining <= timedelta(minutes=30, seconds=1)

    assert client.post("/api/v1/portal/verify", json={"token": token}).status_code == 200
    assert client.post("/api/v1/portal/verify", json={"token": token}).status_code == 400


def portal_verify_status(client, world):
    return portal_token(client, world).status_code


def test_portal_patient_sees_only_own_data_and_can_cancel(client, world, db_session):
    db = db_session
    enable(db, world["a"], "patient_portal")
    future = make_consultation(world)
    future.scheduled_at = datetime.utcnow() + timedelta(days=3)
    soon = Consultation(patient_id=world["pat_a"].id, doctor_id=world["doc_a"].id, clinic_id=world["a"].id, specialty="G",
                        scheduled_at=datetime.utcnow() + timedelta(minutes=30), status="confirmed")
    other = Consultation(patient_id=world["pat_b"].id, doctor_id=world["doc_b"].id, clinic_id=world["b"].id, specialty="G",
                         scheduled_at=datetime.utcnow() + timedelta(days=3), status="confirmed")
    db.add_all([soon, other])
    db.add(PatientInvoice(clinic_id=world["a"].id, number="F-1", issue_date=datetime.utcnow().date(), patient_id=world["pat_a"].id,
                          total=Decimal("40"), subtotal=Decimal("40"), status="issued"))
    db.commit()
    tok = portal_token(client, world).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    appts = client.get("/api/v1/portal/appointments", headers=h).json()
    assert {a["id"] for a in appts} == {future.id, soon.id}
    by = {a["id"]: a for a in appts}
    assert by[future.id]["can_cancel"] is True and by[soon.id]["can_cancel"] is False
    assert client.post(f"/api/v1/portal/appointments/{soon.id}/cancel", headers=h).status_code == 400   # too late
    assert client.post(f"/api/v1/portal/appointments/{other.id}/cancel", headers=h).status_code == 404   # not theirs
    assert client.post(f"/api/v1/portal/appointments/{future.id}/cancel", headers=h).json()["status"] == "cancelled"
    assert [i["number"] for i in client.get("/api/v1/portal/invoices", headers=h).json()] == ["F-1"]
    # a portal token is useless on staff endpoints and a staff token on the portal
    assert client.get("/api/v1/admin/patients", headers=h).status_code == 401
    assert client.get("/api/v1/portal/me", headers=H(world["owner_a"])).status_code == 401
    # a login link cannot be used as a session
    from app.api import portal
    from app.core.security import blind_index
    link = portal._login_link_token(blind_index(world["pat_a"].email))
    assert client.get("/api/v1/portal/me", headers={"Authorization": f"Bearer {link}"}).status_code == 401


def test_portal_documents_without_prescriptions(client, world, db_session):
    enable(db_session, world["a"], "patient_portal")
    h = H(world["doc_a"])
    doc = client.post("/api/v1/documents", headers=h, json={"patient_id": world["pat_a"].id, "doc_type": "attendance",
                      "body": "Certifico que {paciente} acudió.", "patient_signature": PNG}).json()
    tok = portal_token(client, world).json()["access_token"]
    ph = {"Authorization": f"Bearer {tok}"}
    assert client.get("/api/v1/portal/prescriptions", headers=ph).status_code == 404
    assert [d["id"] for d in client.get("/api/v1/portal/documents", headers=ph).json()] == [doc["id"]]
    assert client.get(f"/api/v1/portal/documents/{doc['id']}/pdf", headers=ph).content[:4] == b"%PDF"


def test_consent_and_document_signatures_and_document_list(client, world):
    h = H(world["recep_a"])
    pid = world["pat_a"].id
    assert client.post(f"/api/v1/rgpd/consent/{pid}?consent_type=data_processing", headers=h, json={"signature": PNG}).status_code == 200
    assert client.get(f"/api/v1/rgpd/consent/{pid}", headers=h).json()[0]["signed"] is True
    assert client.post(f"/api/v1/rgpd/consent/{pid}?consent_type=marketing", headers=h).status_code == 200   # body is optional
    d = H(world["doc_a"])
    client.post("/api/v1/documents", headers=d, json={"patient_id": pid, "doc_type": "report", "body": "x"})
    other = mk_user(world["db"], "doc2@a.es", "specialist", world["a"], is_medical_professional=True)
    assert len(client.get("/api/v1/documents", headers=d).json()) == 1
    assert client.get("/api/v1/documents", headers=H(other)).json() == []          # doctors see their own
    assert len(client.get("/api/v1/documents", headers=H(world["owner_a"])).json()) == 1
    assert client.get("/api/v1/documents/", headers=H(world["owner_b"])).json() == []


def test_plan_history_and_bill_preview(client, world, superadmin_auth_headers):
    s = superadmin_auth_headers
    cid = world["a"].id
    world["a"].legal_name = "Clínica A S.L."
    world["a"].tax_id = "B12345678"
    world["a"].address = "Calle Test 1"
    world["db"].commit()
    enable(world["db"], world["b"], "tmp")  # catalog row exists for 'tmp'
    client.put(f"/api/v1/platform/clinics/{cid}/addons/tmp", headers=s, json={"enabled": True, "custom_price": 5})
    client.post(f"/api/v1/billing/clinics/{cid}/assign-plan?plan_id={world['plan'].id}", headers=s)
    client.post(f"/api/v1/billing/clinics/{cid}/suspend?reason=impago", headers=s)
    hist = client.get(f"/api/v1/platform/clinics/{cid}/history", headers=s).json()
    assert [h["action"] for h in hist] == ["clinic_suspended", "plan_assigned", "addon_enabled"]
    assert "5" in hist[2]["detail"] and hist[0]["by"]
    assert client.get(f"/api/v1/platform/clinics/{cid}/history", headers=H(world["owner_a"])).status_code == 403
    pv = client.get(f"/api/v1/platform/clinics/{cid}/preview", headers=s).json()
    assert pv["net"] == 100 + 5 and pv["vat_rate"] == 21 and pv["total"] == round(105 * 1.21, 2)
    assert pv["lines"][0]["concept"].startswith("Plan")
