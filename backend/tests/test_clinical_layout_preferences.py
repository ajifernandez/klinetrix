from app.api.auth import _token_data
from app.core.security import create_access_token
from app.core.user_context import AuthenticatedUser
from app.models.clinic import Clinic
from app.models.membership import ClinicMembership
from app.services.workstation_sessions import reserve_workstation_session


def _preferences(summary_order, visible_note_fields=None):
    visible_note_fields = visible_note_fields or [
        "chief_complaint",
        "allergies",
        "vitals",
    ]
    return {
        "summary_sections": [
            {"key": key, "visible": True, "width": "full" if key == "stats" else "half"}
            for key in summary_order
        ],
        "note_fields": [
            {
                "key": key,
                "visible": key in visible_note_fields,
                "width": "full" if key in {"chief_complaint", "allergies"} else "half",
            }
            for key in [
                "chief_complaint",
                "vitals",
                "allergies",
                "medications",
                "background",
                "assessment",
                "plan",
            ]
        ],
    }


def test_clinical_layout_preferences_are_saved_and_restored(client, auth_headers):
    payload = _preferences(["stats", "antecedentes", "medications"])

    saved = client.put(
        "/api/v1/templates/view-preferences",
        headers=auth_headers,
        json=payload,
    )

    assert saved.status_code == 200
    assert saved.json()["preferences"] == payload
    loaded = client.get("/api/v1/templates/view-preferences", headers=auth_headers)
    assert loaded.status_code == 200
    assert loaded.json()["preferences"] == payload

    reset = client.delete("/api/v1/templates/view-preferences", headers=auth_headers)
    assert reset.status_code == 200
    assert reset.json()["preferences"] is None
    assert (
        client.get("/api/v1/templates/view-preferences", headers=auth_headers).json()[
            "preferences"
        ]
        is None
    )


def test_clinical_layout_preferences_are_scoped_to_active_clinic(
    client, auth_headers, db_session, test_doctor
):
    first = _preferences(["stats", "antecedentes", "medications"])
    second = _preferences(["medications", "stats", "antecedentes"])
    assert (
        client.put(
            "/api/v1/templates/view-preferences", headers=auth_headers, json=first
        ).status_code
        == 200
    )

    second_clinic = Clinic(name="Second Clinic", slug="second-clinic", status="active")
    db_session.add(second_clinic)
    db_session.commit()
    db_session.refresh(second_clinic)
    membership = ClinicMembership(
        user_id=test_doctor.id,
        clinic_id=second_clinic.id,
        role="specialist",
        status="active",
        is_medical_professional=True,
    )
    db_session.add(membership)
    db_session.commit()
    db_session.refresh(membership)

    context_user = AuthenticatedUser(test_doctor, membership, second_clinic)
    workstation = reserve_workstation_session(
        db_session, context_user, "second-clinic-browser"
    )
    db_session.commit()
    second_token = create_access_token(data=_token_data(context_user, workstation))
    second_headers = {"Authorization": f"Bearer {second_token}"}

    saved_second = client.put(
        "/api/v1/templates/view-preferences", headers=second_headers, json=second
    )
    assert saved_second.status_code == 200
    assert (
        client.get("/api/v1/templates/view-preferences", headers=auth_headers).json()[
            "preferences"
        ]
        == first
    )
    assert (
        client.get("/api/v1/templates/view-preferences", headers=second_headers).json()[
            "preferences"
        ]
        == second
    )


def test_clinical_layout_preferences_cannot_hide_required_or_fixed_fields(
    client, auth_headers
):
    payload = _preferences(["stats", "antecedentes", "medications"])
    payload["note_fields"][0]["visible"] = False
    response = client.put(
        "/api/v1/templates/view-preferences", headers=auth_headers, json=payload
    )
    assert response.status_code == 422

    payload = _preferences(["stats", "antecedentes", "medications"])
    next(field for field in payload["note_fields"] if field["key"] == "allergies")[
        "width"
    ] = "half"
    response = client.put(
        "/api/v1/templates/view-preferences", headers=auth_headers, json=payload
    )
    assert response.status_code == 422


def test_clinical_layout_preferences_reject_unknown_items(client, auth_headers):
    payload = _preferences(["stats", "antecedentes", "medications"])
    payload["summary_sections"].append(
        {"key": "other-clinic-data", "visible": True, "width": "full"}
    )
    response = client.put(
        "/api/v1/templates/view-preferences", headers=auth_headers, json=payload
    )
    assert response.status_code == 422
