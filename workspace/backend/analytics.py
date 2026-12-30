"""Inventory analytics computed from the live catalog rows.

The workbench header and the statistics endpoints share these summaries so
the numbers staff see always describe the same rows the catalog table
shows. Every summary is a pure function of the unit list and the service
clock reading, which makes the output reproducible for a given fixture.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from catalog import group_label
from expiry import summarise_expiry
from seed_bloodbank import SHELVES


def _counter_dict(counter: Counter) -> dict:
    return {key: counter[key] for key in sorted(counter)}


def inventory_summary(units: list[dict], now: datetime) -> dict:
    """Headline stock picture: groups, components, shelves, and volume."""
    by_group = Counter(group_label(unit) for unit in units)
    by_component = Counter(unit["component"] for unit in units)
    by_status = Counter(unit["status"] for unit in units)
    by_shelf = Counter(unit["shelf"] for unit in units)
    matrix: dict[str, Counter] = {}
    for unit in units:
        matrix.setdefault(group_label(unit), Counter())[unit["component"]] += 1
    available = [unit for unit in units if unit["status"] == "AVAILABLE"]
    return {
        "total_units": len(units),
        "available_units": len(available),
        "irradiated_units": sum(1 for unit in units if unit["irradiated"]),
        "total_volume_ml": sum(unit["volume_ml"] for unit in units),
        "available_volume_ml": sum(unit["volume_ml"] for unit in available),
        "by_group": _counter_dict(by_group),
        "by_component": _counter_dict(by_component),
        "by_status": _counter_dict(by_status),
        "by_shelf": [
            {
                "shelf": shelf,
                "description": SHELVES.get(shelf, "General storage"),
                "units": by_shelf[shelf],
            }
            for shelf in sorted(by_shelf)
        ],
        "group_component_matrix": {
            group: _counter_dict(matrix[group]) for group in sorted(matrix)
        },
        "expiry": summarise_expiry(units, now),
    }


def scarce_groups(units: list[dict], threshold: int = 4) -> list[dict]:
    """Groups whose available stock sits at or below a watch threshold."""
    available = Counter(
        group_label(unit) for unit in units if unit["status"] == "AVAILABLE"
    )
    return [
        {"group": group, "available": available[group]}
        for group in sorted(available)
        if available[group] <= threshold
    ]
