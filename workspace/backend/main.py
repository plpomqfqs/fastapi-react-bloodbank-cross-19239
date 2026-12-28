"""Blood-bank inventory catalog service (initial workspace).

This is the starting point for the task. It serves a read only catalog of
synthetic blood units, wards, and historical crossmatch rows. The feature
work described in instruction.md adds compatibility gated reservations,
exclusive unit holds, and an idempotent chain of custody ledger on top of
these routes without breaking them.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from seed_bloodbank import FIXTURE_EPOCH, WARDS, build_crossmatches, build_units


class Clock:
    """Fixture epoch clock that advances with real elapsed time.

    Tests may pin the clock with set() so hold window and expiry behaviour
    stay deterministic on any machine.
    """

    def __init__(self, epoch: datetime = FIXTURE_EPOCH):
        self._epoch = epoch
        self._started = time.monotonic()
        self._pinned = None

    def now(self) -> datetime:
        if self._pinned is not None:
            return self._pinned
        return self._epoch + timedelta(seconds=time.monotonic() - self._started)

    def set(self, moment: datetime) -> None:
        self._pinned = moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def create_app() -> FastAPI:
    app = FastAPI(title="Blood Bank Catalog", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.clock = Clock()
    units = build_units()
    crossmatches = build_crossmatches()

    @app.get("/health")
    def health():
        return {"status": "ok", "units": len(units), "wards": len(WARDS)}

    @app.get("/api/v1/units")
    def list_units(
        abo: str | None = Query(default=None),
        rh: str | None = Query(default=None),
        component: str | None = Query(default=None),
        status: str | None = Query(default=None),
        limit: int = Query(default=200, ge=1, le=500),
    ):
        rows = units
        if abo:
            rows = [u for u in rows if u["abo"] == abo]
        if rh:
            rows = [u for u in rows if u["rh"] == rh]
        if component:
            rows = [u for u in rows if u["component"] == component]
        if status:
            rows = [u for u in rows if u["status"] == status]
        return {"units": rows[:limit], "total": len(rows)}

    @app.get("/api/v1/units/{unit_id}")
    def get_unit(unit_id: str):
        for unit in units:
            if unit["id"] == unit_id:
                return unit
        raise HTTPException(status_code=404, detail={"code": "UNIT_NOT_FOUND", "message": "Unknown blood unit"})

    @app.get("/api/v1/wards")
    def list_wards():
        return {"wards": WARDS}

    @app.get("/api/v1/crossmatches")
    def list_crossmatches(limit: int = Query(default=200, ge=1, le=500)):
        return {"crossmatches": crossmatches[:limit], "total": len(crossmatches)}

    dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="spa")
    return app


app = create_app()
