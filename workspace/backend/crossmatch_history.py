"""Historical crossmatch aggregation for the catalog workbench.

The seeded history records how earlier unit and ward pairings tested in
the laboratory. Staff use the rates as context when a ward asks about
stock, and the unit detail panel lists the rows that mention a selected
bag. Aggregation is a pure function of the recorded rows.
"""

from __future__ import annotations

from collections import Counter, defaultdict


def _rate(compatible: int, total: int) -> float | None:
    if total == 0:
        return None
    return round(compatible / total, 4)


def summarise_crossmatches(rows: list[dict]) -> dict:
    """Totals, outcome rates, and the busiest wards in the history."""
    by_result = Counter(row["result"] for row in rows)
    ward_totals: Counter = Counter()
    ward_compatible: Counter = Counter()
    unit_totals: Counter = Counter()
    for row in rows:
        ward_totals[row["ward_id"]] += 1
        unit_totals[row["unit_id"]] += 1
        if row["result"] == "COMPATIBLE":
            ward_compatible[row["ward_id"]] += 1
    return {
        "total": len(rows),
        "by_result": {key: by_result[key] for key in sorted(by_result)},
        "compatible_rate": _rate(by_result.get("COMPATIBLE", 0), len(rows)),
        "wards": [
            {
                "ward_id": ward_id,
                "crossmatches": ward_totals[ward_id],
                "compatible_rate": _rate(ward_compatible[ward_id], ward_totals[ward_id]),
            }
            for ward_id in sorted(ward_totals)
        ],
        "most_tested_units": [
            {"unit_id": unit_id, "crossmatches": count}
            for unit_id, count in unit_totals.most_common(5)
        ],
    }


def rows_for_unit(rows: list[dict], unit_id: str) -> list[dict]:
    return [dict(row) for row in rows if row["unit_id"] == unit_id]


def rows_for_ward(rows: list[dict], ward_id: str) -> list[dict]:
    return [dict(row) for row in rows if row["ward_id"] == ward_id]


def filter_rows(
    rows: list[dict],
    ward_id: str | None = None,
    unit_id: str | None = None,
    result: str | None = None,
) -> list[dict]:
    """Apply history filters in recorded order."""
    selected = list(rows)
    if ward_id:
        selected = [row for row in selected if row["ward_id"] == ward_id]
    if unit_id:
        selected = [row for row in selected if row["unit_id"] == unit_id]
    if result:
        selected = [row for row in selected if row["result"] == result]
    return [dict(row) for row in selected]


def ward_history_index(rows: list[dict]) -> dict[str, dict]:
    """Per ward counts keyed by ward identifier for directory enrichment."""
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["ward_id"]].append(row)
    index = {}
    for ward_id, ward_rows in grouped.items():
        compatible = sum(1 for row in ward_rows if row["result"] == "COMPATIBLE")
        index[ward_id] = {
            "crossmatch_count": len(ward_rows),
            "compatible_rate": _rate(compatible, len(ward_rows)),
        }
    return index
