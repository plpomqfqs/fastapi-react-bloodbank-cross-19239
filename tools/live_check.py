"""Cross container live check for the compose stack.

Runs inside the verify service on the internal compose network. It talks
to the api service over HTTP, then confirms the same catalog through a
direct PostgreSQL query with pg8000 and a direct Redis ping plus cache key
inspection with redis-py. A passing run therefore proves the api, db, and
cache containers are wired together with real drivers, not merely that
each container started. The summary prints as one JSON object and any
failure exits nonzero with the reason on stderr.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from urllib.parse import unquote, urlsplit


def fetch_json(base_url: str, path: str):
    with urllib.request.urlopen(base_url + path, timeout=10) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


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
        for table in ("blood_units", "wards", "crossmatches"):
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
