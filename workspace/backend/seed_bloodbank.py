"""Deterministic synthetic blood-bank fixtures (seed 519239).

Every record here is invented for offline evaluation. No patient, donor, or
hospital production data appears anywhere in this module. The fixture epoch
is fixed so expiry behaviour can be verified without depending on the wall
clock of the machine that runs the tests.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

SEED = 519239
FIXTURE_EPOCH = datetime(2027, 1, 4, 8, 0, 0, tzinfo=timezone.utc)

WARDS = [
    {"id": "W-{:02d}".format(i + 1), "name": name, "floor": 2 + (i % 6)}
    for i, name in enumerate(
        [
            "Cardiac Surgery",
            "Trauma Bay",
            "Oncology Day Unit",
            "Neonatal Intensive Care",
            "Orthopaedics",
            "General Surgery",
            "Haematology",
            "Obstetrics",
            "Burns Unit",
            "Transplant Ward",
            "Emergency Observation",
            "Paediatric Surgery",
        ]
    )
]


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


# Hand placed fixtures come first so verifier scenarios can name stable ids.
# The generated tail fills the catalog to a realistic size while staying
# byte for byte reproducible from the seed.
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


def build_units():
    rng = random.Random(SEED)
    units = [dict(u) for u in _HAND_PLACED]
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


def build_crossmatches():
    rng = random.Random(SEED + 7)
    rows = []
    for index in range(1, 81):
        rows.append(
            {
                "id": "XM-{:04d}".format(index),
                "unit_id": "U-{:04d}".format(rng.randint(1, 96)),
                "ward_id": rng.choice(WARDS)["id"],
                "result": rng.choice(["COMPATIBLE", "COMPATIBLE", "COMPATIBLE", "INCOMPATIBLE"]),
                "recorded_at": (FIXTURE_EPOCH - timedelta(hours=rng.randint(1, 240))).isoformat(),
            }
        )
    return rows
