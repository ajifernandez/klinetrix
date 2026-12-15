"""
Centralized Redis store with automatic fallback to in-memory storage.

Provides shared state across multiple backend replicas when Redis is available,
and graceful degradation to in-memory mode when Redis is not configured.

Usage:
    from app.services.redis_store import store

    # Rate limiting: increment counter with expiry
    store.increment_with_expiry("login_fail:192.168.1.1", ttl=3600)

    # Tokens with expiry (e.g. RGPD delete tokens)
    store.set_token("delete_token_abc123", {"patient_id": 1}, ttl=900)
    data = store.get_token("delete_token_abc123")  # returns dict or None
    store.delete_token("delete_token_abc123")  # consume-once

    # Idempotency sets (e.g. webhook event IDs)
    store.add_to_set("stripe_events", "evt_123")
    is_duplicate = store.is_in_set("stripe_events", "evt_123")

    # Ordered lists (e.g. dev email log)
    store.append_to_list("dev_emails", email_entry)
    emails = store.get_list("dev_emails", max_count=100)
    store.clear_list("dev_emails")
"""

import json
import logging
import time
from threading import Lock
from typing import Any

logger = logging.getLogger(__name__)


class RedisUnavailableError(RuntimeError):
    """Raised when an operation requires shared Redis state but Redis is unavailable."""


class RedisStore:
    """Redis-backed store with automatic fallback to in-memory mode."""

    def __init__(self, redis_url: str | None = None):
        self._redis = None
        self._redis_configured = False
        self._redis_url: str | None = None
        self._in_memory: dict[str, Any] = {}
        self._in_memory_expiry: dict[str, float] = {}
        self._memory_token_lock = Lock()
        self._health_cache: tuple[float, dict[str, str]] | None = None
        self.configure(redis_url)

    def configure(self, redis_url: str | None = None) -> None:
        """Configure this instance in place so existing imports keep the same store."""
        self._redis_url = redis_url or None
        self._redis_configured = bool(redis_url)
        self._health_cache = None

        if not redis_url:
            self._redis = None
            return

        try:
            import redis as redis_lib

            redis_client = redis_lib.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
                retry_on_timeout=True,
            )
            redis_client.ping()
            self._redis = redis_client
            logger.info("Redis store connected")
        except Exception as e:
            self._redis = None
            logger.warning(
                "Redis connection failed, falling back to in-memory: %s",
                type(e).__name__,
            )

        if self._redis is None:
            logger.info("Redis store running in in-memory mode")

    @property
    def is_redis(self) -> bool:
        """Whether Redis is actually connected."""
        return self._redis is not None

    def health_status(self, cache_seconds: int = 10) -> dict[str, str]:
        """Return a safe, human-readable Redis status without exposing its URL or credentials."""
        now = time.monotonic()
        if self._health_cache and now - self._health_cache[0] < cache_seconds:
            return self._health_cache[1].copy()

        if not self._redis_configured:
            result = {
                "status": "degraded",
                "detail": "Redis no está configurado; la aplicación usa memoria local.",
                "recommendation": (
                    "Configura REDIS_URL para compartir límites y estado entre instancias; "
                    "los datos en memoria se pierden al reiniciar."
                ),
            }
        elif self._redis is None:
            result = {
                "status": "degraded",
                "detail": "Redis está configurado, pero no se pudo establecer la conexión.",
                "recommendation": "Revisa que Redis esté activo y accesible desde la red del backend.",
            }
        else:
            try:
                self._redis.ping()
                result = {
                    "status": "operational",
                    "detail": "Redis responde y el estado compartido está disponible.",
                }
            except Exception:
                result = {
                    "status": "degraded",
                    "detail": "Redis está configurado, pero no responde; se usa memoria local temporal.",
                    "recommendation": "Revisa el estado de Redis, la red del backend y sus credenciales.",
                }

        self._health_cache = (now, result)
        return result.copy()

    # --- Rate limiting helpers ---

    def increment_with_expiry(self, key: str, amount: int = 1, ttl: int = 3600) -> int:
        """Increment a counter and set TTL. Returns the new value."""
        if self._redis:
            try:
                val = self._redis.incrby(key, amount)
                if self._redis.ttl(key) < 0:
                    self._redis.expire(key, ttl)
                return int(val)
            except Exception as e:
                logger.warning("Redis incr failed, using in-memory: %s", e)

        # In-memory fallback
        now = time.time()
        exp = self._in_memory_expiry.get(key)
        if exp and now > exp:
            self._in_memory[key] = 0
        val = self._in_memory.get(key, 0) + amount
        self._in_memory[key] = val
        self._in_memory_expiry[key] = now + ttl
        return val

    def get_counter(self, key: str) -> int:
        """Get current counter value."""
        if self._redis:
            try:
                val = self._redis.get(key)
                return int(val) if val else 0
            except Exception:
                pass

        now = time.time()
        exp = self._in_memory_expiry.get(key)
        if exp and now > exp:
            return 0
        return self._in_memory.get(key, 0)

    # --- Token storage (set/get/delete with expiry) ---

    def set_token(self, key: str, data: dict, ttl: int = 900) -> None:
        """Store a token with expiry. Data is JSON-serialized."""
        if self._redis:
            try:
                self._redis.setex(key, ttl, json.dumps(data))
                return
            except Exception as e:
                logger.warning("Redis setex failed, using in-memory: %s", e)

        self._in_memory[key] = data
        self._in_memory_expiry[key] = time.time() + ttl

    def set_shared_token(self, key: str, data: dict, ttl: int = 900) -> None:
        """Store a one-time token in Redis without falling back to process memory."""
        if self._redis is None:
            raise RedisUnavailableError("Redis is required for shared one-time state")
        try:
            self._redis.setex(key, ttl, json.dumps(data))
        except Exception as error:  # noqa: BLE001
            raise RedisUnavailableError("Redis is unavailable for shared one-time state") from error

    def get_token(self, key: str) -> dict | None:
        """Retrieve a token. Returns None if not found or expired."""
        if self._redis:
            try:
                val = self._redis.get(key)
                return json.loads(val) if val else None
            except Exception:
                pass

        now = time.time()
        exp = self._in_memory_expiry.get(key)
        if exp and now > exp:
            self._in_memory.pop(key, None)
            return None
        return self._in_memory.get(key)

    def consume_token(self, key: str) -> dict | None:
        """Atomically retrieve and delete a token, if it has not expired."""
        if self._redis:
            try:
                value = self._redis.eval(
                    "local value = redis.call('GET', KEYS[1]); "
                    "if value then redis.call('DEL', KEYS[1]); end; return value",
                    1,
                    key,
                )
                if value:
                    return json.loads(value)
            except Exception as e:
                logger.warning("Redis token consume failed, using in-memory: %s", e)

        with self._memory_token_lock:
            expires_at = self._in_memory_expiry.get(key)
            if expires_at and time.time() > expires_at:
                self._in_memory.pop(key, None)
                self._in_memory_expiry.pop(key, None)
                return None
            data = self._in_memory.pop(key, None)
            self._in_memory_expiry.pop(key, None)
            return data

    def consume_shared_token(self, key: str) -> dict | None:
        """Consume a one-time token in Redis; never accept process-local fallback state."""
        if self._redis is None:
            raise RedisUnavailableError("Redis is required for shared one-time state")
        try:
            value = self._redis.eval(
                "local value = redis.call('GET', KEYS[1]); "
                "if value then redis.call('DEL', KEYS[1]); end; return value",
                1,
                key,
            )
        except Exception as error:  # noqa: BLE001
            raise RedisUnavailableError("Redis is unavailable for shared one-time state") from error
        return json.loads(value) if value else None

    def delete_token(self, key: str) -> dict | None:
        """Consume-once: get and delete a token. Returns data or None."""
        return self.consume_token(key)

    # --- Idempotency sets ---

    def add_to_set(self, key: str, member: str, ttl: int = 86400) -> bool:
        """Add a member to a set. Returns True if added (not duplicate)."""
        if self._redis:
            try:
                added = self._redis.sadd(key, member)
                self._redis.expire(key, ttl)
                return bool(added)
            except Exception as e:
                logger.warning("Redis sadd failed, using in-memory: %s", e)

        # In-memory fallback
        if key not in self._in_memory:
            self._in_memory[key] = set()
        s = self._in_memory[key]
        if member in s:
            return False
        s.add(member)
        self._in_memory_expiry[key] = time.time() + ttl
        return True

    def is_in_set(self, key: str, member: str) -> bool:
        """Check if a member exists in a set."""
        if self._redis:
            try:
                return bool(self._redis.sismember(key, member))
            except Exception:
                pass

        s = self._in_memory.get(key)
        if s is None:
            return False
        return member in s

    def set_size(self, key: str) -> int:
        """Get the size of a set."""
        if self._redis:
            try:
                return self._redis.scard(key)
            except Exception:
                pass

        return len(self._in_memory.get(key, set()))

    def clear_set(self, key: str) -> None:
        """Clear all members from a set."""
        if self._redis:
            try:
                self._redis.delete(key)
                return
            except Exception:
                pass

        self._in_memory.pop(key, None)

    # --- Ordered lists ---

    def append_to_list(self, key: str, item: dict, max_len: int = 500) -> int:
        """Append an item to a list. Returns new length."""
        if self._redis:
            try:
                val = self._redis.rpush(key, json.dumps(item))
                if val > max_len:
                    self._redis.ltrim(key, 0, max_len - 1)
                return val
            except Exception as e:
                logger.warning("Redis rpush failed, using in-memory: %s", e)

        if key not in self._in_memory:
            self._in_memory[key] = []
        lst = self._in_memory[key]
        lst.append(item)
        if len(lst) > max_len:
            self._in_memory[key] = lst[-max_len:]
        return len(self._in_memory[key])

    def get_list(self, key: str, max_count: int = 100, reverse: bool = True) -> list[dict]:
        """Get items from a list. Newest first by default."""
        if self._redis:
            try:
                start = 0
                end = start + max_count - 1
                vals = self._redis.lrange(key, start, end)
                items = [json.loads(v) for v in vals]
                if reverse:
                    items.reverse()
                return items
            except Exception:
                pass

        lst = self._in_memory.get(key, [])
        result = list(lst[-max_count:])
        if reverse:
            result.reverse()
        return result

    def clear_list(self, key: str) -> int:
        """Clear a list. Returns count of cleared items."""
        count = 0
        if self._redis:
            try:
                count = self._redis.llen(key)
                self._redis.delete(key)
                return count
            except Exception:
                pass

        lst = self._in_memory.pop(key, [])
        return len(lst)

    # --- Generic ---

    def delete(self, key: str) -> None:
        """Delete a key."""
        if self._redis:
            try:
                self._redis.delete(key)
            except Exception:
                pass
        self._in_memory.pop(key, None)
        self._in_memory_expiry.pop(key, None)

    def cleanup_expired(self) -> int:
        """Remove expired in-memory entries. Returns count cleaned."""
        if self._redis:
            return 0
        now = time.time()
        expired = [k for k, exp in self._in_memory_expiry.items() if now > exp]
        for k in expired:
            self._in_memory.pop(k, None)
            self._in_memory_expiry.pop(k, None)
        return len(expired)


# Module-level singleton — initialized on first import
_store: RedisStore | None = None


def get_store(redis_url: str | None = None) -> RedisStore:
    """Get or create the RedisStore singleton, configuring it in place when needed.

    The module-level ``store`` may already have been imported by API modules before
    application startup. Reconfigure that same object so those references also use Redis.
    """
    global _store
    if _store is None:
        _store = RedisStore(redis_url)
    elif redis_url and _store._redis_url != redis_url:
        _store.configure(redis_url)
    return _store


# Initialize a shared instance at import; startup configures it with the runtime URL.
store = get_store(None)
