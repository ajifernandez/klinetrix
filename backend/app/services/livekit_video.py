"""Server-side room management and minimal participant credentials for LiveKit."""
import asyncio
import secrets
from datetime import timedelta

from livekit import api

from app.core.config import get_settings


def issue_livekit_token(room_name: str, role: str) -> str:
    settings = get_settings()
    if settings.VIDEO_PROVIDER != "livekit" or not settings.LIVEKIT_API_KEY or not settings.LIVEKIT_API_SECRET:
        raise RuntimeError("LiveKit is not configured")
    if role not in {"doctor", "patient"}:
        raise ValueError("Invalid participant role")

    token = (
        api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(f"{role}-{secrets.token_urlsafe(12)}")
        .with_name("Profesional" if role == "doctor" else "Paciente")
        .with_ttl(timedelta(minutes=settings.LIVEKIT_TOKEN_TTL_MINUTES))
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=True,
                can_subscribe=True,
                can_publish_data=False,
            )
        )
    )
    return token.to_jwt()


def _run_livekit_request(operation):
    async def run():
        settings = get_settings()
        client = api.LiveKitAPI(
            url=settings.LIVEKIT_INTERNAL_URL,
            api_key=settings.LIVEKIT_API_KEY,
            api_secret=settings.LIVEKIT_API_SECRET,
        )
        try:
            return await operation(client)
        finally:
            await client.aclose()

    return asyncio.run(run())


def create_livekit_room(room_name: str) -> None:
    async def ensure_room(client):
        rooms = await client.room.list_rooms(api.ListRoomsRequest(names=[room_name]))
        if not rooms.rooms:
            await client.room.create_room(
                api.CreateRoomRequest(name=room_name, empty_timeout=600, max_participants=2)
            )

    _run_livekit_request(ensure_room)


def close_livekit_room(room_name: str) -> None:
    async def close_room(client):
        rooms = await client.room.list_rooms(api.ListRoomsRequest(names=[room_name]))
        if rooms.rooms:
            await client.room.delete_room(api.DeleteRoomRequest(room=room_name))

    _run_livekit_request(close_room)