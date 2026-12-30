"""Blood bank inventory catalog service.

The application factory wires the catalog repository, the read cache, and
the service clock into the HTTP routers, then serves the built React
workbench from the same process when a frontend bundle is present. With
DATABASE_URL and REDIS_URL configured, catalog rows live in PostgreSQL and
cached reads live in Redis; without them the deterministic embedded
catalog and a process local cache serve the identical routes offline.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from cache import make_cache
from clock import Clock
from config import Settings
from errors import register_error_handlers
from repository import make_repository
from routes_catalog import build_catalog_router
from routes_health import build_health_router


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings if settings is not None else Settings.from_env()
    clock = Clock()
    repository = make_repository(resolved)
    cache = make_cache(resolved)

    app = FastAPI(title=resolved.service_name, version=resolved.service_version)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    app.state.settings = resolved
    app.state.clock = clock
    app.state.repository = repository
    app.state.cache = cache

    app.include_router(build_health_router(repository, cache, clock, resolved))
    app.include_router(build_catalog_router(repository, cache, clock, resolved))

    dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="spa")
    return app


app = create_app()
