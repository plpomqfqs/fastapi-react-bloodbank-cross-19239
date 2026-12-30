"""Health and readiness routes.

The plain health payload stays minimal for load balancer checks. The
readiness payload reports which database and cache implementations are
active and whether each one answers, which is how an operator confirms a
deployed stack is really talking to PostgreSQL and Redis rather than
falling back to process memory.
"""

from __future__ import annotations

from fastapi import APIRouter

from clock import Clock
from config import Settings
from schemas import HealthOut, ReadinessOut


def build_health_router(repository, cache, clock: Clock, settings: Settings) -> APIRouter:
    router = APIRouter(tags=["health"])

    @router.get("/health", response_model=HealthOut)
    def health():
        counts = repository.counts()
        return {
            "status": "ok",
            "units": counts["blood_units"],
            "wards": counts["wards"],
        }

    @router.get("/health/ready", response_model=ReadinessOut)
    def readiness():
        database = repository.probe()
        cache_probe = cache.probe()
        ready = database["connected"] and cache_probe["connected"]
        return {
            "status": "ready" if ready else "degraded",
            "service": settings.service_name,
            "version": settings.service_version,
            "clock": clock.describe(),
            "database": database,
            "cache": cache_probe,
        }

    return router
