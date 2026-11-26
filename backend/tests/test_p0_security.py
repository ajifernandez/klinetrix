def test_pending_emails_superadmin_only(client, auth_headers, superadmin_auth_headers):
    assert client.get("/api/v1/admin/pending-emails", headers=auth_headers).status_code == 403
    assert client.post("/api/v1/admin/pending-emails/clear", headers=auth_headers).status_code == 403
    assert client.get("/api/v1/admin/pending-emails", headers=superadmin_auth_headers).status_code == 200


def test_checkout_session_requires_auth(client):
    body = {"consultation_id": 1, "success_url": "https://evil.test/", "cancel_url": "https://evil.test/"}
    assert client.post("/api/v1/payments/checkout-session", json=body).status_code == 401


def test_checkout_session_rejects_foreign_return_url(client, auth_headers, test_consultation):
    body = {"consultation_id": test_consultation.id, "success_url": "https://evil.test/", "cancel_url": "https://evil.test/"}
    r = client.post("/api/v1/payments/checkout-session", json=body, headers=auth_headers)
    assert r.status_code == 400
