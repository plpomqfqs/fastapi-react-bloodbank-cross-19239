"""Catalog read cache backed by Redis when configured.

Catalog lists and inventory summaries are read far more often than stock
changes, so the deployed stack caches those JSON payloads in Redis with a
short time to live. A process local cache with the same interface serves
offline runs. Both implementations count hits and misses, support prefix
invalidation after stock movements, and answer a readiness probe, so the
route layer never branches on which backend is active.
"""

from __future__ import annotations

import json
import threading
import time

from config import Settings


class MemoryCache:
    """Thread safe in process cache with per key expiry."""

    mode = "memory"

    def __init__(self):
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[float, str]] = {}
        self.hits = 0
        self.misses = 0

    def get_json(self, key: str):
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None or entry[0] <= now:
                self._entries.pop(key, None)
                self.misses += 1
                return None
            self.hits += 1
            return json.loads(entry[1])

    def set_json(self, key: str, value, ttl_seconds: int) -> None:
        with self._lock:
            self._entries[key] = (time.monotonic() + ttl_seconds, json.dumps(value))

    def invalidate_prefix(self, prefix: str) -> int:
        with self._lock:
            keys = [key for key in self._entries if key.startswith(prefix)]
            for key in keys:
                del self._entries[key]
            return len(keys)

    def probe(self) -> dict:
        with self._lock:
            return {
                "mode": self.mode,
                "connected": True,
                "detail": {
                    "keys": len(self._entries),
                    "hits": self.hits,
                    "misses": self.misses,
                },
            }


class RedisCache:
    """Redis backed cache using the redis-py driver."""

    mode = "redis"

    def __init__(self, redis_url: str, attempts: int = 15, delay: float = 1.0):
        import redis

        self._client = redis.Redis.from_url(
            redis_url, decode_responses=True, socket_connect_timeout=5
        )
        self.hits = 0
        self.misses = 0
        last_error: Exception | None = None
        for _ in range(max(1, attempts)):
            try:
                self._client.ping()
                last_error = None
                break
            except Exception as exc:  # connection refused while cache boots
                last_error = exc
                time.sleep(delay)
        if last_error is not None:
            raise RuntimeError("Redis cache unreachable at startup") from last_error

    def get_json(self, key: str):
        raw = self._client.get(key)
        if raw is None:
            self.misses += 1
            return None
        self.hits += 1
        return json.loads(raw)

    def set_json(self, key: str, value, ttl_seconds: int) -> None:
        self._client.set(key, json.dumps(value), ex=ttl_seconds)

    def invalidate_prefix(self, prefix: str) -> int:
        keys = list(self._client.scan_iter(match=prefix + "*", count=200))
        if keys:
            self._client.delete(*keys)
        return len(keys)

    def probe(self) -> dict:
        try:
            pong = bool(self._client.ping())
            keys = sum(1 for _ in self._client.scan_iter(match="bb:*", count=200))
        except Exception:
            return {"mode": self.mode, "connected": False, "detail": {}}
        return {
            "mode": self.mode,
            "connected": pong,
            "detail": {"keys": keys, "hits": self.hits, "misses": self.misses},
        }


def make_cache(settings: Settings):
    """Build the cache implementation selected by the settings."""
    if settings.redis_url:
        return RedisCache(
            settings.redis_url,
            attempts=settings.connect_attempts,
            delay=settings.connect_delay_seconds,
        )
    return MemoryCache()


def cached_json(cache, key: str, ttl_seconds: int, producer):
    """Return a cached payload, computing and storing it on a miss."""
    cached = cache.get_json(key)
    if cached is not None:
        return cached
    value = producer()
    cache.set_json(key, value, ttl_seconds)
    return value
