from tests.test_clinic_ops import world  # noqa: F401  (fixture)
from app.services.patient_access import verify_waiting_room_token, waiting_room_token, waiting_room_url

P = "/api/v1/waiting-room/public"


def _reset_store():
    from app.services.redis_store import store

    store._in_memory.clear()
    store._in_memory_expiry.clear()


def test_token_is_bound_to_the_consultation():
    t = waiting_room_token(5)
    assert verify_waiting_room_token(5, t)
    assert not verify_waiting_room_token(6, t)
    assert not verify_waiting_room_token(5, None) and not verify_waiting_room_token(5, "")
    assert not verify_waiting_room_token(5, t[:-1] + ("0" if t[-1] != "0" else "1"))
    assert f"id=5&t={t}" in waiting_room_url(5)


def _setup(world, room="https://meet.example/Telemed_secret", consultation_type="video"):
    from tests.test_clinic_ops import enable, make_consultation

    _reset_store()
    enable(world["db"], world["a"], "waiting_room")
    c = make_consultation(world)
    c.consultation_type = consultation_type
    c.jitsi_room_url = room
    world["db"].commit()
    return c


def test_public_endpoints_reject_missing_or_wrong_token_with_same_404(client, world):
    cid = _setup(world).id
    assert client.get(f"{P}/{cid}").status_code == 404
    assert client.get(f"{P}/{cid}?t=nope").status_code == 404
    assert client.get(f"{P}/999999?t=nope").status_code == 404  # unknown id looks identical
    assert client.post(f"{P}/{cid}/join?t=nope").status_code == 404
    assert client.post(f"{P}/{cid}/leave?t=nope").status_code == 404


def test_public_endpoints_404_when_clinic_lacks_the_addon(client, world):
    from tests.test_clinic_ops import make_consultation

    _reset_store()
    c = make_consultation(world)  # add-on not enabled
    c.consultation_type = "in_person"
    world["db"].commit()
    assert client.get(f"{P}/{c.id}?t={waiting_room_token(c.id)}").status_code == 404


def test_patient_and_clinic_users_cannot_access_video_room(client, world):
    from tests.test_clinic_ops import H

    c = _setup(world, consultation_type="video")
    t = waiting_room_token(c.id)
    assert client.post(f"{P}/{c.id}/join?t={t}").status_code == 404
    assert client.get(f"{P}/{c.id}?t={t}").status_code == 404
    assert client.post(f"{P}/{c.id}/leave?t={t}").status_code == 404
    assert client.post(f"/api/v1/waiting-room/{c.id}/accept", headers=H(world["doc_a"])).status_code == 404
    assert client.post(f"/api/v1/video/consultations/{c.id}/join-token", headers=H(world["doc_a"])).status_code == 404


def test_patient_leave_is_hidden_when_waiting_room_addon_is_retired(client, world):
    c = _setup(world, room=None, consultation_type="in_person")
    t = waiting_room_token(c.id)
    assert client.post(f"{P}/{c.id}/join?t={t}").status_code == 404
    assert client.post(f"{P}/{c.id}/leave?t={t}").status_code == 404


def test_public_endpoints_rate_limited(client, world):
    c = _setup(world)
    codes = [client.get(f"{P}/{c.id}?t=x").status_code for _ in range(62)]
    assert codes[59] == 404 and codes[60:] == [429, 429]


def test_staff_status_is_gated_when_waiting_room_addon_is_retired(client, world):
    from tests.test_clinic_ops import H, mk_user

    c = _setup(world, room=None, consultation_type="in_person")
    assert client.post(f"/api/v1/waiting-room/{c.id}/leave").status_code == 401
    assert client.get(f"/api/v1/waiting-room/patient/{c.id}", headers=H(world["doc_a"])).status_code == 402


def test_patient_email_room_link_is_disabled():
    from types import SimpleNamespace

    from app.services.email import _patient_room_link
    from app.schemas.consultation import PublicConsultation
    from app.services.reminder import render_message

    c = SimpleNamespace(id=9, patient=None, specialty="Consulta", scheduled_at=None,
                        jitsi_room_url="https://meet.example/Telemed_9_abc")
    link = _patient_room_link(c)
    assert link == ""
    assert _patient_room_link(SimpleNamespace(id=9, jitsi_room_url=None)) == ""
    message = render_message("Cita {enlace}", c, "mañana")
    assert "Gestionado con Klinetrix" in message
    assert "videoconsulta" not in message.lower()

    out = PublicConsultation.model_validate(
        dict(id=1, patient_id=1, doctor_id=1, status="confirmed", specialty="x", scheduled_at="2026-01-01T10:00:00",
             created_at="2026-01-01T10:00:00", updated_at="2026-01-01T10:00:00",
             jitsi_room_name="Telemed_9_abc", jitsi_room_url="https://meet.example/Telemed_9_abc")
    ).model_dump(mode="json")
    assert "jitsi_room_url" not in out and "jitsi_room_name" not in out


def test_internal_end_video_drops_room_and_patient_link_remains_unavailable(client, world):
    from tests.test_clinic_ops import H, mk_user

    c = _setup(world, consultation_type="video")
    c.status = "in_progress"
    c.video_provider = "jitsi"
    world["db"].commit()
    t = waiting_room_token(c.id)
    assert client.get(f"{P}/{c.id}?t={t}").status_code == 404
    internal = mk_user(world["db"], "internal-video@telemed.test", "it_admin", None, is_superuser=True)
    assert client.post(f"/api/v1/video/consultations/{c.id}/end-video", headers=H(internal)).status_code == 200
    world["db"].expire_all()
    assert c.status == "completed" and c.jitsi_room_url is None and c.jitsi_room_name is None  # room dropped
    assert client.get(f"{P}/{c.id}?t={t}").status_code == 404
    assert client.post(f"{P}/{c.id}/join?t={t}").status_code == 404
    assert client.post(f"{P}/{c.id}/leave?t={t}").status_code == 404
