from datetime import datetime, timedelta
import time

import pytest

from app.models.consultation import Consultation
from app.models.user import Patient
from tests.test_clinic_ops import H, enable, make_consultation, world  # noqa: F401


def _configure_livekit(monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "VIDEO_PROVIDER", "livekit", raising=False)
    monkeypatch.setattr(settings, "LIVEKIT_API_KEY", "test-key", raising=False)
    monkeypatch.setattr(settings, "LIVEKIT_API_SECRET", "x" * 64, raising=False)
    monkeypatch.setattr(settings, "LIVEKIT_PUBLIC_URL", "wss://video.example.test", raising=False)
    monkeypatch.setattr(settings, "LIVEKIT_TOKEN_TTL_MINUTES", 10, raising=False)


def _enable_video(db, clinic):
    enable(db, clinic, "video_consultation")


def test_livekit_configuration_fails_closed_for_placeholder_credentials(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("SECRET_KEY", "s" * 64)
    monkeypatch.setenv("ENCRYPTION_KEY", "e" * 44)
    monkeypatch.setenv("VIDEO_PROVIDER", "livekit")
    monkeypatch.setenv("LIVEKIT_PUBLIC_URL", "wss://video.example.test")
    monkeypatch.setenv("LIVEKIT_API_KEY", "CHANGE_ME_RANDOM_KEY")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "CHANGE_ME_RANDOM_SECRET_AT_LEAST_32_CHARS")

    with pytest.raises(RuntimeError, match="LIVEKIT_API_KEY and LIVEKIT_API_SECRET"):
        Settings()


def test_video_provider_defaults_to_disabled_in_production(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("ENV", "production")
    monkeypatch.delenv("VIDEO_PROVIDER", raising=False)
    monkeypatch.setattr(Settings, "_validate_required", lambda self: None)

    assert Settings().VIDEO_PROVIDER == "disabled"


def test_staff_cannot_create_video_appointment_when_provider_is_disabled(client, world, monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "VIDEO_PROVIDER", "disabled", raising=False)
    enable(world["db"], world["a"], "video_consultation")
    patient_count = world["db"].query(Patient).count()

    response = client.post(
        "/api/v1/agenda/appointments",
        headers=H(world["doc_a"]),
        json={
            "doctor_id": world["doc_a"].id,
            "patient_id": world["pat_a"].id,
            "start": (datetime.utcnow() + timedelta(days=1)).isoformat(),
            "type": "video",
        },
    )

    assert response.status_code == 503
    assert world["db"].query(Consultation).count() == 0
    assert world["db"].query(Patient).count() == patient_count


def test_doctor_gets_scoped_short_lived_join_token_and_starts_consultation(
    client, world, monkeypatch
):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["a"])
    consultation = make_consultation(world)
    monkeypatch.setattr(
        "app.services.livekit_video.issue_livekit_token",
        lambda room, role: f"signed-{role}-{room}",
    )
    monkeypatch.setattr("app.services.livekit_video.create_livekit_room", lambda room: None)

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/join-token",
        headers=H(world["doc_a"]),
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store, private"
    payload = response.json()
    assert payload["provider"] == "livekit"
    assert payload["url"] == "wss://video.example.test"
    assert payload["token"].startswith("signed-doctor-")
    assert consultation.video_room_name.startswith("room-")
    assert len(consultation.video_room_name) >= 30
    assert consultation.status == "in_progress"
    assert consultation.started_at is not None
    assert "patient" not in payload and "email" not in payload and "room_name" not in payload


def test_patient_join_token_requires_valid_capability_and_in_progress_status(
    client, world, monkeypatch
):
    from app.services.patient_access import waiting_room_token

    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["a"])
    consultation = make_consultation(world)
    consultation.video_provider = "livekit"
    consultation.video_room_name = "lk-room-without-clinic-or-patient-id"
    consultation.status = "in_progress"
    consultation.started_at = datetime.utcnow()
    world["db"].commit()
    monkeypatch.setattr(
        "app.services.livekit_video.issue_livekit_token",
        lambda room, role: f"signed-{role}-{room}",
    )
    monkeypatch.setattr("app.services.livekit_video.create_livekit_room", lambda room: None)

    endpoint = f"/api/v1/video/public/consultations/{consultation.id}/join-token"
    invalid = client.post(endpoint, json={"capability_token": "wrong"})
    valid = client.post(
        endpoint,
        json={"capability_token": waiting_room_token(consultation.id)},
    )

    assert invalid.status_code == 404
    assert valid.status_code == 200
    assert valid.headers["cache-control"] == "no-store, private"
    payload = valid.json()
    assert payload["provider"] == "livekit"
    assert payload["token"].startswith("signed-patient-")
    assert "patient_id" not in payload and "email" not in payload and "room_name" not in payload


def test_doctor_cannot_issue_token_for_another_clinic(client, world, monkeypatch):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["b"])
    consultation = make_consultation(world)
    consultation.clinic_id = world["b"].id
    consultation.doctor_id = world["doc_b"].id
    world["db"].commit()

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/join-token",
        headers=H(world["doc_a"]),
    )

    assert response.status_code == 404


def test_livekit_join_is_denied_when_video_addon_is_not_enabled(client, world, monkeypatch):
    _configure_livekit(monkeypatch)
    consultation = make_consultation(world)

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/join-token",
        headers=H(world["doc_a"]),
    )

    assert response.status_code == 402


def test_ending_livekit_consultation_closes_room_before_clearing_it(
    client, world, monkeypatch
):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["a"])
    consultation = make_consultation(world)
    consultation.video_provider = "livekit"
    consultation.video_room_name = "lk-room-to-delete"
    consultation.status = "in_progress"
    world["db"].commit()
    deleted = []
    monkeypatch.setattr(
        "app.services.livekit_video.close_livekit_room",
        lambda room: deleted.append(room),
    )

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/end-video",
        headers=H(world["doc_a"]),
    )

    assert response.status_code == 200
    assert deleted == ["lk-room-to-delete"]
    assert consultation.status == "completed"
    assert consultation.video_room_name is None
    assert consultation.video_provider is None


def test_agenda_completion_closes_livekit_room_and_removes_room_reference(
    client, world, monkeypatch
):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["a"])
    consultation = make_consultation(world)
    consultation.video_provider = "livekit"
    consultation.video_room_name = "lk-room-ended-from-agenda"
    consultation.status = "in_progress"
    world["db"].commit()
    closed_rooms = []
    monkeypatch.setattr(
        "app.services.livekit_video.close_livekit_room",
        lambda room: closed_rooms.append(room),
    )

    response = client.patch(
        f"/api/v1/agenda/appointments/{consultation.id}",
        headers=H(world["doc_a"]),
        json={"status": "completed"},
    )

    assert response.status_code == 200
    assert closed_rooms == ["lk-room-ended-from-agenda"]
    assert consultation.status == "completed"
    assert consultation.video_provider is None
    assert consultation.video_room_name is None


def test_patient_jwt_contains_only_opaque_identity_and_room_grant(monkeypatch):
    import jwt

    from app.core.config import get_settings
    from app.services.livekit_video import issue_livekit_token

    _configure_livekit(monkeypatch)
    settings = get_settings()
    token = issue_livekit_token("room-random-name-without-business-data", "patient")
    claims = jwt.decode(
        token,
        settings.LIVEKIT_API_SECRET,
        algorithms=["HS256"],
        options={"verify_aud": False},
    )

    assert claims["sub"].startswith("patient-")
    assert claims["name"] == "Paciente"
    assert claims["video"]["room"] == "room-random-name-without-business-data"
    assert claims["video"]["roomJoin"] is True
    assert claims["video"]["canPublish"] is True
    assert claims["video"]["canSubscribe"] is True
    assert "patient_id" not in claims and "email" not in claims
    assert 0 < claims["exp"] - int(time.time()) <= 10 * 60


def test_livekit_room_creation_is_idempotent_and_limited_to_two_participants(monkeypatch):
    from types import SimpleNamespace

    from app.services import livekit_video

    calls = []
    rooms = []

    class RoomService:
        async def list_rooms(self, request):
            return SimpleNamespace(rooms=list(rooms))

        async def create_room(self, request):
            calls.append(request)
            rooms.append(SimpleNamespace(name=request.name))

    class FakeClient:
        room = RoomService()

        async def aclose(self):
            return None

    client = FakeClient()
    monkeypatch.setattr(livekit_video.api, "LiveKitAPI", lambda **kwargs: client)

    livekit_video.create_livekit_room("room-test-opaque")
    livekit_video.create_livekit_room("room-test-opaque")

    assert len(calls) == 1
    assert calls[0].name == "room-test-opaque"
    assert calls[0].max_participants == 2
    assert calls[0].empty_timeout == 600