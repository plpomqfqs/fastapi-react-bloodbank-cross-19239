"""Deterministic synthetic blood bank fixtures (seed 519239).

Every record here is invented for offline evaluation. No patient, donor, or
hospital production data appears anywhere in this module. The fixture epoch
is fixed so expiry behaviour can be verified without depending on the wall
clock of the machine that runs the service.

Hand placed units come first so staff scenarios and automated checks can
name stable identifiers: U-0001 is a rare irradiated O negative red cell
unit, U-0004 is already expired at the epoch, and U-0003 is AB positive
plasma. The generated tail fills the catalog to 96 units, 12 wards, and 80
historical crossmatch rows while staying byte for byte reproducible.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

SEED = 519239
FIXTURE_EPOCH = datetime(2027, 1, 4, 8, 0, 0, tzinfo=timezone.utc)

_WARD_NAMES = [
    ("Cardiac Surgery", "Cardiothoracic operating suites"),
    ("Trauma Bay", "Emergency resuscitation"),
    ("Oncology Day Unit", "Chemotherapy and transfusion support"),
    ("Neonatal Intensive Care", "Newborn intensive care"),
    ("Orthopaedics", "Joint replacement and fracture care"),
    ("General Surgery", "Abdominal and soft tissue surgery"),
    ("Haematology", "Blood disorders and marrow care"),
    ("Obstetrics", "Labour ward and maternity theatre"),
    ("Burns Unit", "Burns surgery and grafting"),
    ("Transplant Ward", "Solid organ transplant recovery"),
    ("Emergency Observation", "Short stay emergency assessment"),
    ("Paediatric Surgery", "Childrens surgical care"),
]

WARDS = [
    {
        "id": "W-{:02d}".format(index + 1),
        "name": name,
        "floor": 2 + (index % 6),
        "specialty": specialty,
    }
    for index, (name, specialty) in enumerate(_WARD_NAMES)
]

SHELVES = {
    "A1": "Red cell cold room, universal donor bay",
    "A2": "Red cell cold room, group A bay",
    "B1": "Red cell cold room, group B bay",
    "C1": "Red cell cold room, rare group bay",
    "P1": "Plasma freezer, AB bay",
    "P2": "Plasma freezer, group O bay",
    "P3": "Plasma freezer, group A bay",
}


def build_wards() -> list[dict]:
    """Return a fresh copy of the ward directory."""
    return [dict(ward) for ward in WARDS]


def _unit(uid, abo, rh, component, irradiated, expires_in_days, shelf):
    return {
        "id": uid,
        "abo": abo,
        "rh": rh,
        "component": component,
        "irradiated": irradiated,
        "expires_at": (FIXTURE_EPOCH + timedelta(days=expires_in_days)).isoformat(),
        "status": "AVAILABLE",
        "shelf": shelf,
        "volume_ml": 280 if component == "RBC" else 220,
    }


_HAND_PLACED = [
    _unit("U-0001", "O", "-", "RBC", True, 21, "A1"),
    _unit("U-0002", "A", "+", "RBC", False, 18, "A2"),
    _unit("U-0003", "AB", "+", "PLASMA", False, 120, "P1"),
    _unit("U-0004", "O", "-", "RBC", True, -2, "A1"),
    _unit("U-0005", "B", "-", "RBC", False, 14, "B1"),
    _unit("U-0006", "O", "+", "PLASMA", False, 90, "P2"),
    _unit("U-0007", "AB", "-", "RBC", True, 9, "C1"),
    _unit("U-0008", "A", "-", "PLASMA", False, 75, "P3"),
]


def build_units() -> list[dict]:
    """Return the 96 unit catalog in identifier order."""
    rng = random.Random(SEED)
    units = [dict(unit) for unit in _HAND_PLACED]
    abo_choices = ["O", "O", "A", "A", "B", "AB"]
    for index in range(len(units) + 1, 97):
        component = "RBC" if rng.random() < 0.72 else "PLASMA"
        units.append(
            _unit(
                "U-{:04d}".format(index),
                rng.choice(abo_choices),
                rng.choice(["+", "+", "+", "-"]),
                component,
                rng.random() < 0.3,
                rng.randint(3, 35) if component == "RBC" else rng.randint(40, 180),
                rng.choice(["A1", "A2", "B1", "C1", "P1", "P2", "P3"]),
            )
        )
    return units


def build_crossmatches() -> list[dict]:
    """Return 80 historical crossmatch rows recorded before the epoch."""
    rng = random.Random(SEED + 7)
    rows = []
    for index in range(1, 81):
        rows.append(
            {
                "id": "XM-{:04d}".format(index),
                "unit_id": "U-{:04d}".format(rng.randint(1, 96)),
                "ward_id": rng.choice(WARDS)["id"],
                "result": rng.choice(
                    ["COMPATIBLE", "COMPATIBLE", "COMPATIBLE", "INCOMPATIBLE"]
                ),
                "recorded_at": (
                    FIXTURE_EPOCH - timedelta(hours=rng.randint(1, 240))
                ).isoformat(),
            }
        )
    return rows


def fixture_counts() -> dict:
    """Report the seeded catalog shape for readiness and smoke checks."""
    return {
        "units": len(build_units()),
        "wards": len(WARDS),
        "crossmatches": len(build_crossmatches()),
        "seed": SEED,
    }
