"""Catalog filtering, searching, sorting, and pagination.

The route layer stays thin by delegating every list decision here. Filter
values are validated against the shared vocabularies in schemas.py so a
typo from a client returns a typed 422 instead of a silently empty page
that staff could misread as an empty shelf.
"""

from __future__ import annotations

from errors import invalid_filter
from schemas import ABO_GROUPS, COMPONENTS, RH_FACTORS, SORT_KEYS, UNIT_STATUSES


def _check(field: str, value: str | None, allowed: tuple) -> None:
    if value is not None and value not in allowed:
        raise invalid_filter(field, value, allowed)


def filter_units(
    units: list[dict],
    abo: str | None = None,
    rh: str | None = None,
    component: str | None = None,
    status: str | None = None,
    shelf: str | None = None,
    irradiated: bool | None = None,
    search: str | None = None,
) -> list[dict]:
    """Apply every supplied catalog filter, preserving identifier order."""
    _check("abo", abo, ABO_GROUPS)
    _check("rh", rh, RH_FACTORS)
    _check("component", component, COMPONENTS)
    _check("status", status, UNIT_STATUSES)
    rows = list(units)
    if abo:
        rows = [unit for unit in rows if unit["abo"] == abo]
    if rh:
        rows = [unit for unit in rows if unit["rh"] == rh]
    if component:
        rows = [unit for unit in rows if unit["component"] == component]
    if status:
        rows = [unit for unit in rows if unit["status"] == status]
    if shelf:
        rows = [unit for unit in rows if unit["shelf"] == shelf]
    if irradiated is not None:
        rows = [unit for unit in rows if unit["irradiated"] is irradiated]
    if search:
        needle = search.strip().lower()
        rows = [
            unit
            for unit in rows
            if needle in unit["id"].lower()
            or needle in unit["shelf"].lower()
            or needle == (unit["abo"] + unit["rh"]).lower()
        ]
    return rows


def sort_units(units: list[dict], sort: str = "id", descending: bool = False) -> list[dict]:
    _check("sort", sort, SORT_KEYS)
    key = {
        "id": lambda unit: unit["id"],
        "expires_at": lambda unit: (unit["expires_at"], unit["id"]),
        "volume_ml": lambda unit: (unit["volume_ml"], unit["id"]),
        "shelf": lambda unit: (unit["shelf"], unit["id"]),
    }[sort]
    return sorted(units, key=key, reverse=descending)


def paginate(rows: list[dict], limit: int, offset: int) -> tuple[list[dict], int]:
    """Slice one page and report the unpaged total alongside it."""
    total = len(rows)
    start = max(0, offset)
    return rows[start : start + limit], total


def group_label(unit: dict) -> str:
    """Render a unit blood group the way staff write it, for example O-."""
    return unit["abo"] + unit["rh"]
