from datetime import datetime

from app.models.audit import AuditLog
from app.models.clinic import Clinic


def test_audit_logs_preserve_list_response_and_return_paginated_total(
    client, db_session, test_admin, test_clinic, test_patient, superadmin_auth_headers
):
    other_clinic = Clinic(name="Other Audit Clinic", slug="other-audit-clinic", status="active")
    db_session.add(other_clinic)
    db_session.flush()
    entries = [
        AuditLog(
            user_id=test_admin.id,
            user_email=test_admin.email,
            action="VIEW_RECORD",
            resource_type="ClinicalRecord",
            resource_id=101,
            patient_id=test_patient.id,
            clinic_id=test_clinic.id,
            details="needle first record",
            created_at=datetime(2026, 6, 1, 8),
        ),
        AuditLog(
            user_id=test_admin.id,
            user_email=test_admin.email,
            action="EDIT_RECORD",
            resource_type="ClinicalRecord",
            resource_id=102,
            patient_id=test_patient.id,
            clinic_id=test_clinic.id,
            details="needle edit record",
            created_at=datetime(2026, 6, 1, 12),
        ),
        AuditLog(
            user_id=test_admin.id,
            user_email=test_admin.email,
            action="VIEW_RECORD",
            resource_type="ClinicalRecord",
            resource_id=103,
            patient_id=test_patient.id,
            clinic_id=test_clinic.id,
            details="needle last record",
            created_at=datetime(2026, 6, 1, 23, 59, 59),
        ),
        AuditLog(
            user_id=test_admin.id,
            user_email=test_admin.email,
            action="VIEW_RECORD",
            resource_type="ClinicalRecord",
            resource_id=104,
            patient_id=test_patient.id,
            clinic_id=test_clinic.id,
            details="needle next day",
            created_at=datetime(2026, 6, 2, 0, 0, 1),
        ),
        AuditLog(
            user_id=test_admin.id,
            user_email=test_admin.email,
            action="VIEW_RECORD",
            resource_type="ClinicalRecord",
            resource_id=105,
            patient_id=None,
            clinic_id=other_clinic.id,
            details="needle other clinic",
            created_at=datetime(2026, 6, 1, 15),
        ),
    ]
    db_session.add_all(entries)
    db_session.commit()

    legacy = client.get(
        "/api/v1/rgpd/audit/logs?limit=1",
        headers=superadmin_auth_headers,
    )
    assert legacy.status_code == 200
    assert isinstance(legacy.json(), list)
    assert len(legacy.json()) == 1

    first_page = client.get(
        "/api/v1/rgpd/audit/logs",
        params={"clinic_id": test_clinic.id, "limit": 2, "offset": 0, "include_total": "true"},
        headers=superadmin_auth_headers,
    )
    assert first_page.status_code == 200
    assert first_page.json()["total"] == 4
    assert len(first_page.json()["items"]) == 2
    assert first_page.json()["limit"] == 2
    assert first_page.json()["offset"] == 0

    second_page = client.get(
        "/api/v1/rgpd/audit/logs",
        params={"clinic_id": test_clinic.id, "limit": 2, "offset": 2, "include_total": "true"},
        headers=superadmin_auth_headers,
    )
    assert second_page.status_code == 200
    assert second_page.json()["total"] == 4
    assert len(second_page.json()["items"]) == 2
    assert {
        item["id"] for item in first_page.json()["items"] + second_page.json()["items"]
    } == {entry.id for entry in entries[:4]}

    filtered = client.get(
        "/api/v1/rgpd/audit/logs",
        params={
            "clinic_id": test_clinic.id,
            "patient_id": test_patient.id,
            "action": "VIEW_RECORD",
            "resource_type": "ClinicalRecord",
            "from_date": "2026-06-01",
            "to_date": "2026-06-01",
            "q": "needle",
            "include_total": "true",
        },
        headers=superadmin_auth_headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2
    assert {item["resource_id"] for item in filtered.json()["items"]} == {101, 103}


def test_audit_logs_reject_invalid_date_filters(client, superadmin_auth_headers):
    response = client.get(
        "/api/v1/rgpd/audit/logs?from_date=not-a-date&include_total=true",
        headers=superadmin_auth_headers,
    )
    assert response.status_code == 422