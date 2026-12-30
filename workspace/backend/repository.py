"""Catalog repository with embedded and PostgreSQL implementations.

Routes depend only on this interface. The embedded implementation serves
the deterministic fixtures from process memory for offline work, while the
PostgreSQL implementation reads and writes the same rows through db.py in
the deployed stack. Stock status updates flow through update_unit_status
in both shapes, so a movement recorded by any workflow module is visible
to the next catalog read and survives restarts when PostgreSQL is active.
"""

from __future__ import annotations

import threading

import db
from config import Settings
from seed_bloodbank import build_crossmatches, build_units, build_wards


class EmbeddedRepository:
    """In process catalog seeded from the deterministic fixtures."""

    mode = "embedded"

    def __init__(self):
        self._lock = threading.Lock()
        self._units = build_units()
        self._wards = build_wards()
        self._crossmatches = build_crossmatches()

    def list_units(self) -> list[dict]:
        with self._lock:
            return [dict(unit) for unit in self._units]

    def get_unit(self, unit_id: str) -> dict | None:
        with self._lock:
            for unit in self._units:
                if unit["id"] == unit_id:
                    return dict(unit)
        return None

    def list_wards(self) -> list[dict]:
        with self._lock:
            return [dict(ward) for ward in self._wards]

    def list_crossmatches(self) -> list[dict]:
        with self._lock:
            return [dict(row) for row in self._crossmatches]

    def update_unit_status(self, unit_id: str, status: str) -> None:
        with self._lock:
            for unit in self._units:
                if unit["id"] == unit_id:
                    unit["status"] = status
                    return

    def counts(self) -> dict:
        with self._lock:
            return {
                "blood_units": len(self._units),
                "wards": len(self._wards),
                "crossmatches": len(self._crossmatches),
            }

    def probe(self) -> dict:
        return {"mode": self.mode, "connected": True, "detail": self.counts()}


class PostgresRepository:
    """Catalog rows held in PostgreSQL through the pg8000 driver."""

    mode = "postgresql"

    def __init__(self, settings: Settings):
        self._url = settings.database_url
        db.bootstrap(
            self._url,
            attempts=settings.connect_attempts,
            delay=settings.connect_delay_seconds,
        )

    def list_units(self) -> list[dict]:
        return db.fetch_units(self._url)

    def get_unit(self, unit_id: str) -> dict | None:
        return db.fetch_unit(self._url, unit_id)

    def list_wards(self) -> list[dict]:
        return db.fetch_wards(self._url)

    def list_crossmatches(self) -> list[dict]:
        return db.fetch_crossmatches(self._url)

    def update_unit_status(self, unit_id: str, status: str) -> None:
        db.update_unit_status(self._url, unit_id, status)

    def counts(self) -> dict:
        return db.counts(self._url)

    def probe(self) -> dict:
        try:
            detail = self.counts()
        except Exception:
            return {"mode": self.mode, "connected": False, "detail": {}}
        return {"mode": self.mode, "connected": True, "detail": detail}


def make_repository(settings: Settings):
    """Build the repository implementation selected by the settings."""
    if settings.database_url:
        return PostgresRepository(settings)
    return EmbeddedRepository()
