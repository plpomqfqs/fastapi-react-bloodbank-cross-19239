"""Expiry classification for catalog units.

Transfusion staff plan around shelf life, so the catalog groups units by
how soon they expire and can order a shelf first expiry first out. All
comparisons take the service clock reading as an argument, which keeps the
classification deterministic in automated checks and honest in production.
"""

from __future__ import annotations

from datetime import datetime

from clock import parse_iso

BUCKETS = ("expired", "within_7_days", "within_30_days", "beyond_30_days")


def expires_at(unit: dict) -> datetime:
    return parse_iso(unit["expires_at"])


def is_expired(unit: dict, now: datetime) -> bool:
    return expires_at(unit) <= now


def days_remaining(unit: dict, now: datetime) -> float:
    """Whole and fractional days of shelf life left at the given instant."""
    return (expires_at(unit) - now).total_seconds() / 86400.0


def expiry_bucket(unit: dict, now: datetime) -> str:
    remaining = days_remaining(unit, now)
    if remaining <= 0:
        return "expired"
    if remaining <= 7:
        return "within_7_days"
    if remaining <= 30:
        return "within_30_days"
    return "beyond_30_days"


def fefo_order(units: list[dict]) -> list[dict]:
    """First expiry first out ordering, identifier as the stable tiebreak."""
    return sorted(units, key=lambda unit: (unit["expires_at"], unit["id"]))


def summarise_expiry(units: list[dict], now: datetime) -> dict:
    """Bucket counts plus the next units to leave the shelf."""
    buckets = {name: 0 for name in BUCKETS}
    by_component: dict[str, dict[str, int]] = {}
    for unit in units:
        bucket = expiry_bucket(unit, now)
        buckets[bucket] += 1
        component = by_component.setdefault(
            unit["component"], {name: 0 for name in BUCKETS}
        )
        component[bucket] += 1
    upcoming = [
        {
            "id": unit["id"],
            "component": unit["component"],
            "abo": unit["abo"],
            "rh": unit["rh"],
            "expires_at": unit["expires_at"],
            "days_remaining": round(days_remaining(unit, now), 2),
            "status": unit["status"],
        }
        for unit in fefo_order(units)
        if not is_expired(unit, now)
    ][:10]
    return {
        "buckets": buckets,
        "by_component": by_component,
        "expired_unit_ids": [
            unit["id"] for unit in fefo_order(units) if is_expired(unit, now)
        ],
        "next_to_expire": upcoming,
    }
