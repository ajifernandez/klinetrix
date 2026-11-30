"""Support ticket conversation permissions and visibility."""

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