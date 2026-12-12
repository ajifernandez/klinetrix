from datetime import datetime, timedelta
import time

import pytest

from app.models.consultation import Consultation, Payment
from app.models.clinic_ops import ClinicService
from app.models.user import Patient
from tests.test_clinic_ops import H, enable, make_consultation, mk_user, world  # noqa: F401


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


def _internal_headers(world):
    user = world.get("superadmin")
    if user is None:
        import secrets

        from app.core.security import create_access_token
        from app.core.user_context import AuthenticatedUser
        from app.models.impersonation import ImpersonationSession
        from app.services.workstation_sessions import reserve_workstation_session

        db = world["db"]
        user = mk_user(db, "superadmin@telemed.test", "it_admin", None, is_superuser=True)
        session = ImpersonationSession(
            impersonator_id=user.id,
            impersonator_email=user.email,
            target_user_id=user.id,
            target_user_email=user.email,
            target_clinic_id=world["a"].id,
            session_token=secrets.token_urlsafe(32),
            mode="support_access",
            expires_at=datetime.utcnow() + timedelta(hours=1),
            is_active=True,
        )
        db.add(session)
        db.commit()
        context = AuthenticatedUser(
            user,
            clinic=world["a"],
            role_override="owner",
            clinic_id_override=world["a"].id,
            support_access_session_id=session.id,
        )
        workstation = reserve_workstation_session(db, context, secrets.token_hex(16))
        db.commit()
        world["support_token"] = create_access_token({
            "sub": str(user.id),
            "clinic_id": world["a"].id,
            "support_access_session": session.session_token,
            "workstation_session": workstation.session_key,
        })
        world["superadmin"] = user
    return {"Authorization": f"Bearer {world['support_token']}"}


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


def test_clinic_staff_cannot_create_video_appointment_even_when_provider_is_enabled(client, world, monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "VIDEO_PROVIDER", "livekit", raising=False)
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

    assert response.status_code == 404
    assert world["db"].query(Consultation).count() == 0
    assert world["db"].query(Patient).count() == patient_count


def test_legacy_payment_endpoint_cannot_create_video_appointments(client, world):
    response = client.post(
        "/api/v1/payments/consultations",
        headers=H(world["doc_a"]),
        json={
            "doctor_id": world["doc_a"].id,
            "patient_id": world["pat_a"].id,
            "specialty": "Cardiología",
            "scheduled_at": (datetime.utcnow() + timedelta(days=1)).isoformat(),
            "consultation_type": "video",
        },
    )

    assert response.status_code == 404
    assert world["db"].query(Consultation).count() == 0


def test_clinic_csv_import_skips_video_consultations_and_imports_regular_appointments(world):
    from app.services.import_csv import import_consultations

    patient_email = world["pat_a"].email
    doctor_email = world["doc_a"].email
    content = (
        "email_paciente,doctor,fecha,tipo,motivo,observaciones\n"
        f"{patient_email},{doctor_email},2026-12-20T10:00:00,video,Test video,\n"
        f"{patient_email},{doctor_email},2026-12-21T10:00:00,presencial,Control,\n"
    ).encode()

    result = import_consultations(world["db"], world["a"], content)
    appointments = world["db"].query(Consultation).all()

    assert result["created"] == 1 and result["skipped"] == 1, result["errors"]
    assert len(appointments) == 1 and appointments[0].consultation_type == "in_person"
    assert appointments[0].specialty == "General"


def test_internal_video_creation_does_not_bill_or_queue_patient_notifications(client, world, monkeypatch):
    _configure_livekit(monkeypatch)
    response = client.post(
        "/api/v1/agenda/appointments",
        headers=_internal_headers(world),
        json={
            "doctor_id": world["doc_a"].id,
            "patient_id": world["pat_a"].id,
            "start": (datetime.utcnow() + timedelta(days=1)).isoformat(),
            "type": "video",
            "payment_method": "cash",
            "remind_whatsapp": True,
        },
    )

    assert response.status_code == 201
    appointment = world["db"].query(Consultation).one()
    assert appointment.consultation_type == "video"
    assert appointment.price is None and appointment.remind_whatsapp is False
    assert world["db"].query(Payment).count() == 0


def test_backoffice_starts_livekit_consultation_and_gets_short_lived_token(
    client, world, monkeypatch
):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["a"])
    consultation = make_consultation(world)
    consultation.consultation_type = "video"
    world["db"].commit()
    monkeypatch.setattr(
        "app.services.livekit_video.issue_livekit_token",
        lambda room, role: f"signed-{role}-{room}",
    )
    monkeypatch.setattr("app.services.livekit_video.create_livekit_room", lambda room: None)

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/start-video",
        headers=_internal_headers(world),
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

    simulated_patient = client.post(
        f"/api/v1/video/consultations/{consultation.id}/start-video?participant=patient",
        headers=_internal_headers(world),
    )
    assert simulated_patient.status_code == 200
    assert simulated_patient.json()["token"].startswith("signed-patient-")


def test_backoffice_starts_jitsi_consultation_for_internal_testing(client, world, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "VIDEO_PROVIDER", "jitsi", raising=False)
    consultation = make_consultation(world)
    consultation.consultation_type = "video"
    world["db"].commit()

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/start-video",
        headers=_internal_headers(world),
    )

    assert response.status_code == 200
    assert response.json()["provider"] == "jitsi"
    assert response.json()["room_name"] == consultation.jitsi_room_name
    assert response.json()["room_url"] == consultation.jitsi_room_url
    assert consultation.status == "in_progress"


def test_backoffice_cannot_start_video_for_a_regular_appointment(client, world, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "VIDEO_PROVIDER", "jitsi", raising=False)
    consultation = make_consultation(world)

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/start-video",
        headers=_internal_headers(world),
    )

    assert response.status_code == 404


def test_clinic_doctor_cannot_get_video_join_token_even_when_addon_is_enabled(client, world, monkeypatch):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["a"])
    consultation = make_consultation(world)
    consultation.consultation_type = "video"
    world["db"].commit()

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/start-video",
        headers=H(world["doc_a"]),
    )

    assert response.status_code == 404


def test_internal_video_routes_and_type_are_hidden_from_openapi(client):
    schema = client.get("/api/openapi.json").json()
    assert not any(path.startswith("/api/v1/video/") for path in schema["paths"])
    for model in ("ConsultationCreate", "StaffConsultationCreate", "PublicConsultation"):
        consultation_type = schema["components"]["schemas"][model]["properties"]["consultation_type"]
        assert "enum" not in consultation_type


def test_internal_video_is_hidden_from_clinic_consultation_lists(client, world):
    consultation = make_consultation(world)
    consultation.consultation_type = "video"
    world["db"].commit()
    day = consultation.scheduled_at.date().isoformat()
    headers = H(world["doc_a"])

    agenda = client.get(f"/api/v1/agenda?from={day}&to={day}", headers=headers)
    doctor_list = client.get("/api/v1/doctor/consultations", headers=headers)
    personal_list = client.get("/api/v1/consultations/me", headers=headers)
    admin_list = client.get("/api/v1/admin/consultations", headers=H(world["owner_a"]))

    assert agenda.status_code == doctor_list.status_code == personal_list.status_code == admin_list.status_code == 200
    bodies = [response.json() for response in (agenda, doctor_list, personal_list, admin_list)]
    ids = [
        [item["id"] for item in (body.get("items", []) if isinstance(body, dict) else body)]
        for body in bodies
    ]
    assert all(consultation.id not in visible_ids for visible_ids in ids)


def test_video_tariffs_are_hidden_from_clinic_service_lists(client, world):
    db = world["db"]
    db.add_all([
        ClinicService(clinic_id=world["a"].id, name="Consulta de revisión", price=40),
        ClinicService(clinic_id=world["a"].id, name="Videoconsulta", price=35),
    ])
    db.commit()

    response = client.get("/api/v1/clinic/services", headers=H(world["owner_a"]))

    assert response.status_code == 200
    assert [service["name"] for service in response.json()] == ["Consulta de revisión"]


def test_patient_livekit_join_token_is_not_available(client, world, monkeypatch):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["a"])
    consultation = make_consultation(world)
    consultation.consultation_type = "video"
    consultation.video_provider = "livekit"
    consultation.video_room_name = "lk-room-without-clinic-or-patient-id"
    consultation.status = "in_progress"
    consultation.started_at = datetime.utcnow()
    world["db"].commit()
    endpoint = f"/api/v1/video/public/consultations/{consultation.id}/join-token"
    response = client.post(endpoint, json={"capability_token": "any-token"})

    assert response.status_code == 404


def test_doctor_cannot_issue_token_for_another_clinic(client, world, monkeypatch):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["b"])
    consultation = make_consultation(world)
    consultation.consultation_type = "video"
    consultation.clinic_id = world["b"].id
    consultation.doctor_id = world["doc_b"].id
    world["db"].commit()

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/join-token",
        headers=H(world["doc_a"]),
    )

    assert response.status_code == 404


def test_clinic_cannot_join_video_even_without_video_addon(client, world, monkeypatch):
    _configure_livekit(monkeypatch)
    consultation = make_consultation(world)
    consultation.consultation_type = "video"

    response = client.post(
        f"/api/v1/video/consultations/{consultation.id}/join-token",
        headers=H(world["doc_a"]),
    )

    assert response.status_code == 404


def test_ending_livekit_consultation_closes_room_before_clearing_it(
    client, world, monkeypatch
):
    _configure_livekit(monkeypatch)
    _enable_video(world["db"], world["a"])
    consultation = make_consultation(world)
    consultation.consultation_type = "video"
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
        headers=_internal_headers(world),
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
    consultation.consultation_type = "video"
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
        headers=_internal_headers(world),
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