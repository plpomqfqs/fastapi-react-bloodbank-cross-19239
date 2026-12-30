"""Cross container live check for the compose stack.

Runs inside the verify service on the internal compose network. It talks
to the api service over HTTP, then confirms the same catalog through a
direct PostgreSQL query with pg8000 and a direct Redis ping plus cache key
inspection with redis-py. Beyond catalog wiring it drives the solved
reservation workflow end to end through the real api, database, and cache
path: expiry and compatibility refusals, an exclusive hold, a conflicting
second hold, an idempotent issue with custody replay, and the issued unit
visible in catalog reads. The initial catalog only workspace has no
reservation routes, so this check fails there and passes only once the
workflow is implemented. The summary prints as one JSON object and any
failure exits nonzero with the reason on stderr.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from urllib.parse import unquote, urlsplit


def fetch_json(base_url: str, path: str):
    with urllib.request.urlopen(base_url + path, timeout=10) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def call_json(base_url: str, method: str, path: str, payload=None, headers=None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(base_url + path, data=body, method=method)
    if body is not None:
        request.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8")
        try:
            return error.code, json.loads(raw)
        except ValueError:
            return error.code, {"raw": raw}


def error_code(body) -> str:
    if isinstance(body, dict):
        detail = body.get("detail")
        if isinstance(detail, dict):
            return str(detail.get("code", ""))
    return ""


def reserve_payload(unit_id: str, ward_id: str, abo: str, rh: str,
                    irradiated: bool) -> dict:
    return {
        "unit_id": unit_id,
        "ward_id": ward_id,
        "patient_abo": abo,
        "patient_rh": rh,
        "requires_irradiated": irradiated,
        "requested_by": "live-check-nurse",
    }


def check_api(base_url: str, expect_database: bool, expect_cache: bool) -> dict:
    status, health = fetch_json(base_url, "/health")
    assert status == 200 and health == {"status": "ok", "units": 96, "wards": 12}, health
    status, ready = fetch_json(base_url, "/health/ready")
    assert status == 200 and ready["status"] == "ready", ready
    if expect_database:
        assert ready["database"]["mode"] == "postgresql", ready
        assert ready["database"]["connected"] is True, ready
        assert ready["database"]["detail"]["blood_units"] == 96, ready
    if expect_cache:
        assert ready["cache"]["mode"] == "redis", ready
        assert ready["cache"]["connected"] is True, ready
    status, catalog = fetch_json(base_url, "/api/v1/units?limit=500")
    assert status == 200 and catalog["total"] == 96, catalog.get("total")
    assert catalog["units"][0]["id"] == "U-0001", catalog["units"][0]
    status, summary = fetch_json(base_url, "/api/v1/stats/inventory")
    assert status == 200 and summary["total_units"] == 96, summary.get("total_units")
    # Second catalog read should be served through the cache layer.
    status, again = fetch_json(base_url, "/api/v1/units?limit=500")
    assert status == 200 and again["total"] == 96, again.get("total")
    return {"health": health, "ready_status": ready["status"]}


def pick_candidate(base_url: str) -> str:
    status, catalog = fetch_json(base_url, "/api/v1/units?limit=500")
    assert status == 200 and catalog["total"] == 96, catalog.get("total")
    candidates = [
        unit for unit in catalog["units"]
        if unit["status"] == "AVAILABLE"
        and unit["component"] == "RBC"
        and unit["rh"] == "-"
        and unit["irradiated"] is True
        and unit["expires_at"] > "2027-01-06"
    ]
    assert candidates, "no available irradiated Rh negative red cell unit"
    candidates.sort(key=lambda unit: (unit["id"] != "U-0007", unit["id"]))
    return candidates[0]["id"]


def check_workflow(base_url: str) -> dict:
    # Refusals first, while the seeded hand placed units are untouched.
    status, body = call_json(
        base_url, "POST", "/api/v1/reservations",
        reserve_payload("U-0004", "W-01", "AB", "+", False),
    )
    assert status == 403 and error_code(body) == "UNIT_EXPIRED", (status, body)
    status, body = call_json(
        base_url, "POST", "/api/v1/reservations",
        reserve_payload("U-0002", "W-01", "A", "-", False),
    )
    assert status == 422 and error_code(body) == "INCOMPATIBLE_GROUP", (status, body)

    unit_id = pick_candidate(base_url)
    status, reservation = call_json(
        base_url, "POST", "/api/v1/reservations",
        reserve_payload(unit_id, "W-01", "AB", "-", True),
    )
    assert status == 201, (status, reservation)
    assert reservation["status"] == "RESERVED", reservation
    assert reservation["unit_id"] == unit_id, reservation
    created = datetime.fromisoformat(reservation["created_at"])
    hold = datetime.fromisoformat(reservation["hold_expires_at"])
    assert hold - created == timedelta(hours=48), reservation
    reservation_id = reservation["id"]

    status, body = call_json(
        base_url, "POST", "/api/v1/reservations",
        reserve_payload(unit_id, "W-02", "AB", "-", True),
    )
    assert status == 409 and error_code(body) == "UNIT_ALREADY_HELD", (status, body)

    status, unit = fetch_json(base_url, "/api/v1/units/" + unit_id)
    assert status == 200 and unit["status"] == "RESERVED", unit

    issue_path = "/api/v1/reservations/" + reservation_id + "/issue"
    status, body = call_json(
        base_url, "POST", issue_path, {"actor": "live-check-tech"}
    )
    assert status == 400, (status, body)
    assert error_code(body) == "IDEMPOTENCY_KEY_REQUIRED", body

    key = "live-check-issue-" + reservation_id
    status, issued = call_json(
        base_url, "POST", issue_path, {"actor": "live-check-tech"},
        {"Idempotency-Key": key},
    )
    assert status == 201, (status, issued)
    assert issued["replayed"] is False, issued
    assert issued["custody"]["action"] == "ISSUED", issued
    assert issued["custody"]["unit_id"] == unit_id, issued

    status, replay = call_json(
        base_url, "POST", issue_path, {"actor": "live-check-tech"},
        {"Idempotency-Key": key},
    )
    assert status == 200 and replay["replayed"] is True, (status, replay)
    assert replay["custody"]["id"] == issued["custody"]["id"], replay

    status, fetched = fetch_json(
        base_url, "/api/v1/reservations/" + reservation_id
    )
    assert status == 200 and fetched["status"] == "ISSUED", fetched
    status, unit = fetch_json(base_url, "/api/v1/units/" + unit_id)
    assert status == 200 and unit["status"] == "ISSUED", unit
    status, custody = fetch_json(base_url, "/api/v1/custody")
    assert status == 200 and custody["total"] >= 1, custody
    assert any(
        row["id"] == issued["custody"]["id"] for row in custody["custody"]
    ), custody
    # A catalog read after the movement must not serve stale stock and
    # must repopulate the cache for the direct Redis inspection below.
    status, catalog = fetch_json(base_url, "/api/v1/units?limit=500")
    assert status == 200 and catalog["total"] == 96, catalog.get("total")
    moved = [row for row in catalog["units"] if row["id"] == unit_id]
    assert moved and moved[0]["status"] == "ISSUED", moved
    return {
        "unit_id": unit_id,
        "reservation_id": reservation_id,
        "custody_id": issued["custody"]["id"],
        "expired_refusal": 403,
        "incompatible_refusal": 422,
        "conflict_refusal": 409,
    }


def check_database(database_url: str) -> dict:
    import pg8000.dbapi

    parts = urlsplit(database_url)
    connection = pg8000.dbapi.connect(
        user=unquote(parts.username or "postgres"),
        password=unquote(parts.password or ""),
        host=parts.hostname or "localhost",
        port=parts.port or 5432,
        database=(parts.path or "/postgres").lstrip("/") or "postgres",
    )
    try:
        cursor = connection.cursor()
        counts = {}
        for table in ("blood_units", "wards", "crossmatches",
                      "reservations", "custody_ledger"):
            cursor.execute("SELECT COUNT(*) FROM " + table)
            counts[table] = int(cursor.fetchone()[0])
        cursor.execute(
            "SELECT status FROM blood_units WHERE id = %s", ("U-0001",)
        )
        counts["u0001_status"] = cursor.fetchone()[0]
        return counts
    finally:
        connection.close()


def check_cache(redis_url: str) -> dict:
    import redis

    client = redis.Redis.from_url(redis_url, decode_responses=True)
    pong = bool(client.ping())
    keys = sorted(client.scan_iter(match="bb:*", count=200))
    return {"ping": pong, "catalog_cache_keys": len(keys)}


def main() -> int:
    base_url = os.environ.get("BB_API_URL", "http://api:8000").rstrip("/")
    database_url = os.environ.get("DATABASE_URL", "")
    redis_url = os.environ.get("REDIS_URL", "")
    try:
        result = {
            "api": check_api(base_url, bool(database_url), bool(redis_url)),
            "workflow": check_workflow(base_url),
        }
        if database_url:
            result["database"] = check_database(database_url)
            assert result["database"]["blood_units"] == 96, result["database"]
            assert result["database"]["wards"] == 12, result["database"]
            assert result["database"]["crossmatches"] == 80, result["database"]
        if redis_url:
            result["cache"] = check_cache(redis_url)
            assert result["cache"]["ping"] is True, result["cache"]
            assert result["cache"]["catalog_cache_keys"] >= 1, result["cache"]
    except Exception as exc:
        print("live check failed: " + repr(exc), file=sys.stderr)
        return 1
    result["result"] = "PASS"
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
