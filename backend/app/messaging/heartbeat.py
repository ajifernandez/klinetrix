from datetime import datetime, timezone

from app.services.redis_store import get_store


HEARTBEAT_TTL_SECONDS = 90


def write_process_heartbeat(process_name: str, *, redis_url: str | None = None) -> None:
    store = get_store(redis_url)
    store.set_token(
        f"process_heartbeat:{process_name}",
        {"last_heartbeat_at": datetime.now(timezone.utc).isoformat()},
        ttl=HEARTBEAT_TTL_SECONDS,
    )


def read_process_heartbeat(
    process_name: str, *, redis_url: str | None = None
) -> dict | None:
    return get_store(redis_url).get_token(f"process_heartbeat:{process_name}")