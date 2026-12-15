"""Support ticket conversation permissions and visibility."""

import pytest

from app.models.support import SupportTicket
from tests.test_clinic_ops import H, mk_user, world  # noqa: F401


def test_superadmin_replies_are_visible_to_clinic_but_internal_notes_are_not(client, world):
    db = world["db"]
    admin = mk_user(db, "support@example.test", "superuser", None, is_superuser=True)
    ticket = SupportTicket(
        clinic_id=world["a"].id,
        user_id=world["owner_a"].id,
        subject="Consulta sobre la agenda",
        body="No carga el calendario.",
        category="technical",
        priority="high",
        status="open",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    public_reply = client.post(
        f"/api/v1/support/tickets/{ticket.id}/messages",
        headers=H(admin),
        json={"body": "Estamos revisando la incidencia.", "is_internal": False},
    )
    internal_note = client.post(
        f"/api/v1/support/tickets/{ticket.id}/messages",
        headers=H(admin),
        json={"body": "Revisar el despliegue de esta clínica.", "is_internal": True},
    )

    assert public_reply.status_code == 200, public_reply.text
    assert internal_note.status_code == 200, internal_note.text

    clinic_view = client.get(f"/api/v1/support/tickets/{ticket.id}", headers=H(world["owner_a"]))
    admin_view = client.get(f"/api/v1/support/tickets/{ticket.id}", headers=H(admin))

    assert clinic_view.status_code == 200, clinic_view.text
    assert [message["body"] for message in clinic_view.json()["messages"]] == ["Estamos revisando la incidencia."]
    assert admin_view.status_code == 200, admin_view.text
    assert [message["is_internal"] for message in admin_view.json()["messages"]] == [False, True]


@pytest.mark.parametrize(
    ("internal_status", "clinic_status"),
    [
        ("open", "open"),
        ("waiting_customer", "open"),
        ("in_progress", "in_progress"),
        ("resolved", "closed"),
        ("closed", "closed"),
    ],
)
def test_clinic_ticket_responses_hide_internal_statuses(
    client, world, internal_status, clinic_status
):
    db = world["db"]
    admin = mk_user(db, "support-status@example.test", "superuser", None, is_superuser=True)
    ticket = SupportTicket(
        clinic_id=world["a"].id,
        user_id=world["owner_a"].id,
        subject="Estado de soporte",
        body="Prueba del estado visible para la clínica.",
        category="general",
        priority="medium",
        status=internal_status,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    clinic_list = client.get("/api/v1/support/tickets", headers=H(world["owner_a"]))
    clinic_detail = client.get(
        f"/api/v1/support/tickets/{ticket.id}", headers=H(world["owner_a"])
    )
    assert clinic_list.status_code == 200, clinic_list.text
    assert clinic_detail.status_code == 200, clinic_detail.text
    clinic_list_ticket = next(item for item in clinic_list.json() if item["id"] == ticket.id)
    assert clinic_list_ticket["status"] == clinic_status
    assert clinic_detail.json()["status"] == clinic_status
    assert "waiting_customer" not in clinic_list.text
    assert "waiting_customer" not in clinic_detail.text

    admin_list = client.get(
        "/api/v1/support/admin/tickets",
        params={"status_filter": internal_status},
        headers=H(admin),
    )
    admin_detail = client.get(f"/api/v1/support/tickets/{ticket.id}", headers=H(admin))
    assert admin_list.status_code == 200, admin_list.text
    assert admin_detail.status_code == 200, admin_detail.text
    assert admin_list.json()[0]["status"] == internal_status
    assert admin_detail.json()["status"] == internal_status