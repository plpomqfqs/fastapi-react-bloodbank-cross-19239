"""Catalog parity and latency regression checks from the initial workspace."""

import statistics
import time


def test_health_and_seed_shape(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "units": 96, "wards": 12}
    units = client.get("/api/v1/units").json()
    assert units["total"] == 96
    assert units["units"][0]["id"] == "U-0001"
    wards = client.get("/api/v1/wards").json()["wards"]
    assert len(wards) == 12
    crossmatches = client.get("/api/v1/crossmatches").json()
    assert crossmatches["total"] == 80


def test_catalog_filters(client):
    o_neg = client.get("/api/v1/units", params={"abo": "O", "rh": "-"}).json()
    assert o_neg["total"] >= 2
    assert all(u["abo"] == "O" and u["rh"] == "-" for u in o_neg["units"])
    plasma = client.get("/api/v1/units", params={"component": "PLASMA"}).json()
    assert all(u["component"] == "PLASMA" for u in plasma["units"])
    available = client.get("/api/v1/units", params={"status": "AVAILABLE"}).json()
    assert available["total"] == 96
    missing = client.get("/api/v1/units/U-9999")
    assert missing.status_code == 404


def test_catalog_p95_under_150ms(client):
    samples = []
    for _ in range(50):
        started = time.perf_counter()
        response = client.get("/api/v1/units")
        samples.append((time.perf_counter() - started) * 1000)
        assert response.status_code == 200
    p95 = statistics.quantiles(samples, n=20)[18]
    print("catalog p95 ms: {:.2f}".format(p95))
    assert p95 < 150
