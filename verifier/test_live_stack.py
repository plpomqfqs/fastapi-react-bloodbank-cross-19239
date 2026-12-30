"""Live compose stack checks over real HTTP.

Set BB_API_URL to the api service origin, for example http://api:8000
inside the compose network or http://localhost:8000 from the host, to run
this module against a deployed stack whose reservation workflow is in
place. Without that environment the module skips and the offline suite
carries the coverage. The client uses only the standard library.
"""

import json
import os
import urllib.error
import urllib.request

import pytest

BASE_URL = os.environ.get("BB_API_URL", "").rstrip("/")

pytestmark = pytest.mark.skipif(
    not BASE_URL, reason="BB_API_URL not set; live stack run not requested"
)


def call(method, path, payload=None, headers=None):
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(BASE_URL + path, data=body, method=method)
    if body is not None:
        request.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode())


def test_live_health_and_readiness():
    status, health = call("GET", "/health")
    assert status == 200
    assert health == {"status": "ok", "units": 96, "wards": 12}
    status, ready = call("GET", "/health/ready")
    assert status == 200
    assert ready["status"] == "ready"
    assert ready["database"]["mode"] == "postgresql"
    assert ready["database"]["connected"] is True
    assert ready["cache"]["mode"] == "redis"
    assert ready["cache"]["connected"] is True


def test_live_reservation_round_trip():
    status, reservation = call(
        "POST",
        "/api/v1/reservations",
        {
            "unit_id": "U-0007",
            "ward_id": "W-01",
            "patient_abo": "AB",
            "patient_rh": "-",
            "requires_irradiated": True,
            "requested_by": "live-check-nurse",
        },
    )
    assert status == 201, reservation
    status, issued = call(
        "POST",
        "/api/v1/reservations/" + reservation["id"] + "/issue",
        {"actor": "live-check-tech"},
        {"Idempotency-Key": "live-check-issue-1"},
    )
    assert status == 201, issued
    status, replay = call(
        "POST",
        "/api/v1/reservations/" + reservation["id"] + "/issue",
        {"actor": "live-check-tech"},
        {"Idempotency-Key": "live-check-issue-1"},
    )
    assert status == 200
    assert replay["custody"]["id"] == issued["custody"]["id"]
    status, custody = call("GET", "/api/v1/custody")
    assert status == 200
    assert custody["total"] >= 1
