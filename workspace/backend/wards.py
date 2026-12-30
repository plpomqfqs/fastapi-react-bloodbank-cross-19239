"""Ward directory enrichment.

The directory joins the static ward list with laboratory history so staff
can see which wards order most often and how their historical crossmatches
tested. Floors group wards for porter rounds and delivery planning.
"""

from __future__ import annotations

from collections import defaultdict

from crossmatch_history import ward_history_index
from errors import ward_not_found


def enrich_wards(wards: list[dict], crossmatches: list[dict]) -> list[dict]:
    """Attach history counts to each ward, preserving directory order."""
    index = ward_history_index(crossmatches)
    enriched = []
    for ward in wards:
        history = index.get(
            ward["id"], {"crossmatch_count": 0, "compatible_rate": None}
        )
        enriched.append({**ward, **history})
    return enriched


def find_ward(wards: list[dict], crossmatches: list[dict], ward_id: str) -> dict:
    for ward in enrich_wards(wards, crossmatches):
        if ward["id"] == ward_id:
            return ward
    raise ward_not_found(ward_id)


def wards_by_floor(wards: list[dict]) -> list[dict]:
    """Group ward identifiers by floor for delivery round planning."""
    grouped: dict[int, list[str]] = defaultdict(list)
    for ward in wards:
        grouped[ward["floor"]].append(ward["id"])
    return [
        {"floor": floor, "ward_ids": sorted(grouped[floor])}
        for floor in sorted(grouped)
    ]
