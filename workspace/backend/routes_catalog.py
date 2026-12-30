"""Catalog HTTP routes: units, wards, crossmatch history, statistics.

List and statistics payloads pass through the read cache keyed by their
full filter set, while unit detail reads go straight to the repository so
a stock movement is visible immediately. Cache entries carry the bb:
prefix, letting workflow modules invalidate every catalog payload after a
movement with one prefix sweep.
"""

from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, Query

from analytics import inventory_summary, scarce_groups
from cache import cached_json
from catalog import filter_units, paginate, sort_units
from clock import Clock
from config import Settings
from crossmatch_history import filter_rows, rows_for_unit, summarise_crossmatches
from errors import invalid_filter, unit_not_found
from expiry import summarise_expiry
from schemas import (
    CROSSMATCH_RESULTS,
    CrossmatchPage,
    UnitOut,
    UnitPage,
    WardOut,
    WardPage,
)
from wards import enrich_wards, find_ward, wards_by_floor

CACHE_PREFIX = "bb:"


def _cache_key(name: str, params: dict) -> str:
    digest = hashlib.sha256(
        json.dumps(params, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]
    return CACHE_PREFIX + name + ":" + digest


def build_catalog_router(repository, cache, clock: Clock, settings: Settings) -> APIRouter:
    router = APIRouter(tags=["catalog"])
    ttl = settings.cache_ttl_seconds

    @router.get("/api/v1/units", response_model=UnitPage)
    def list_units(
        abo: str | None = Query(default=None),
        rh: str | None = Query(default=None),
        component: str | None = Query(default=None),
        status: str | None = Query(default=None),
        shelf: str | None = Query(default=None),
        irradiated: bool | None = Query(default=None),
        search: str | None = Query(default=None),
        sort: str = Query(default="id"),
        descending: bool = Query(default=False),
        limit: int = Query(default=200, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ):
        params = {
            "abo": abo, "rh": rh, "component": component, "status": status,
            "shelf": shelf, "irradiated": irradiated, "search": search,
            "sort": sort, "descending": descending,
            "limit": limit, "offset": offset,
        }

        def produce():
            rows = filter_units(
                repository.list_units(), abo=abo, rh=rh, component=component,
                status=status, shelf=shelf, irradiated=irradiated, search=search,
            )
            rows = sort_units(rows, sort=sort, descending=descending)
            page, total = paginate(rows, limit, offset)
            return {"units": page, "total": total, "limit": limit, "offset": offset}

        return cached_json(cache, _cache_key("units", params), ttl, produce)

    @router.get("/api/v1/units/{unit_id}", response_model=UnitOut)
    def get_unit(unit_id: str):
        unit = repository.get_unit(unit_id)
        if unit is None:
            raise unit_not_found(unit_id)
        return unit

    @router.get("/api/v1/units/{unit_id}/crossmatches", response_model=CrossmatchPage)
    def unit_crossmatches(
        unit_id: str,
        limit: int = Query(default=200, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ):
        if repository.get_unit(unit_id) is None:
            raise unit_not_found(unit_id)
        rows = rows_for_unit(repository.list_crossmatches(), unit_id)
        page, total = paginate(rows, limit, offset)
        return {
            "crossmatches": page, "total": total, "limit": limit, "offset": offset
        }

    @router.get("/api/v1/wards", response_model=WardPage)
    def list_wards():
        def produce():
            wards = enrich_wards(
                repository.list_wards(), repository.list_crossmatches()
            )
            return {"wards": wards, "total": len(wards)}

        return cached_json(cache, _cache_key("wards", {}), ttl, produce)

    @router.get("/api/v1/wards/{ward_id}", response_model=WardOut)
    def get_ward(ward_id: str):
        return find_ward(
            repository.list_wards(), repository.list_crossmatches(), ward_id
        )

    @router.get("/api/v1/crossmatches", response_model=CrossmatchPage)
    def list_crossmatches(
        ward_id: str | None = Query(default=None),
        unit_id: str | None = Query(default=None),
        result: str | None = Query(default=None),
        limit: int = Query(default=200, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ):
        if result is not None and result not in CROSSMATCH_RESULTS:
            raise invalid_filter("result", result, CROSSMATCH_RESULTS)
        rows = filter_rows(
            repository.list_crossmatches(),
            ward_id=ward_id, unit_id=unit_id, result=result,
        )
        page, total = paginate(rows, limit, offset)
        return {
            "crossmatches": page, "total": total, "limit": limit, "offset": offset
        }

    @router.get("/api/v1/stats/inventory")
    def stats_inventory():
        def produce():
            units = repository.list_units()
            summary = inventory_summary(units, clock.now())
            summary["scarce_groups"] = scarce_groups(units)
            summary["wards_by_floor"] = wards_by_floor(repository.list_wards())
            return summary

        return cached_json(cache, _cache_key("stats-inventory", {}), ttl, produce)

    @router.get("/api/v1/stats/expiry")
    def stats_expiry():
        return summarise_expiry(repository.list_units(), clock.now())

    @router.get("/api/v1/stats/crossmatches")
    def stats_crossmatches():
        return summarise_crossmatches(repository.list_crossmatches())

    return router
