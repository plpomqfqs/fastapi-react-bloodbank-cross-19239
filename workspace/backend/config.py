"""Runtime settings for the blood bank catalog service.

Settings come from environment variables so the same image runs in three
shapes without code changes: a plain offline process with the embedded
catalog, a compose stack where PostgreSQL holds the catalog rows and Redis
holds cached catalog reads, and a deployed stack with the same two services
provided by the platform. Empty database and cache URLs select the embedded
implementations, which keeps local development and automated checks free of
external services while the deployed path exercises the real drivers.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _bounded_int(raw: str | None, default: int, low: int, high: int) -> int:
    """Parse an integer setting and clamp it into a sane operating range."""
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(low, min(high, value))


@dataclass(frozen=True)
class Settings:
    """Immutable service settings resolved once at process start."""

    service_name: str = "Blood Bank Catalog"
    service_version: str = "1.0.0"
    database_url: str = ""
    redis_url: str = ""
    cache_ttl_seconds: int = 30
    catalog_default_limit: int = 200
    catalog_max_limit: int = 500
    connect_attempts: int = 15
    connect_delay_seconds: float = 1.0

    @property
    def database_mode(self) -> str:
        return "postgresql" if self.database_url else "embedded"

    @property
    def cache_mode(self) -> str:
        return "redis" if self.redis_url else "memory"

    @classmethod
    def from_env(cls, environ: dict | None = None) -> "Settings":
        env = os.environ if environ is None else environ
        return cls(
            database_url=env.get("DATABASE_URL", "").strip(),
            redis_url=env.get("REDIS_URL", "").strip(),
            cache_ttl_seconds=_bounded_int(env.get("BB_CACHE_TTL_SECONDS"), 30, 1, 3600),
            catalog_default_limit=_bounded_int(env.get("BB_CATALOG_LIMIT"), 200, 1, 500),
            connect_attempts=_bounded_int(env.get("BB_CONNECT_ATTEMPTS"), 15, 1, 60),
        )

    def describe(self) -> dict:
        """Return a log safe summary that never echoes connection strings."""
        return {
            "service": self.service_name,
            "version": self.service_version,
            "database_mode": self.database_mode,
            "cache_mode": self.cache_mode,
            "cache_ttl_seconds": self.cache_ttl_seconds,
        }
