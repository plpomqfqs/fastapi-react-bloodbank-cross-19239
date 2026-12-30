"""Catalog analytics, search, sorting, and readiness behaviour."""


def test_inventory_summary_matches_catalog(client):
    summary = client.get("/api/v1/stats/inventory").json()
    assert summary["total_units"] == 96
    assert summary["available_units"] == 96
    assert sum(summary["by_group"].values()) == 96
    assert sum(summary["by_component"].values()) == 96
    assert summary["expiry"]["buckets"]["expired"] >= 1
    assert "U-0004" in summary["expiry"]["expired_unit_ids"]
    assert summary["by_shelf"]
    assert summary["wards_by_floor"]


def test_expiry_and_crossmatch_statistics(client):
    expiry = client.get("/api/v1/stats/expiry").json()
    assert sum(expiry["buckets"].values()) == 96
    assert expiry["next_to_expire"]
    history = client.get("/api/v1/stats/crossmatches").json()
    assert history["total"] == 80
    assert sum(history["by_result"].values()) == 80
    assert 0 < history["compatible_rate"] < 1


def test_search_sort_and_pagination(client):
    found = client.get("/api/v1/units", params={"search": "U-0001"}).json()
    assert [unit["id"] for unit in found["units"]] == ["U-0001"]
    page = client.get(
        "/api/v1/units", params={"sort": "expires_at", "limit": 5, "offset": 5}
    ).json()
    assert page["total"] == 96
    assert len(page["units"]) == 5
    expiries = [unit["expires_at"] for unit in page["units"]]
    assert expiries == sorted(expiries)
    irradiated = client.get(
        "/api/v1/units", params={"irradiated": True, "limit": 500}
    ).json()
    assert irradiated["total"] > 0
    assert all(unit["irradiated"] for unit in irradiated["units"])


def test_invalid_filter_is_typed_422(client):
    response = client.get("/api/v1/units", params={"abo": "X"})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_FILTER"


def test_ward_detail_and_unit_history(client):
    ward = client.get("/api/v1/wards/W-01").json()
    assert ward["id"] == "W-01"
    assert ward["specialty"]
    assert client.get("/api/v1/wards/W-99").status_code == 404
    wards = client.get("/api/v1/wards").json()
    assert wards["total"] == 12
    history = client.get("/api/v1/units/U-0001/crossmatches").json()
    assert all(row["unit_id"] == "U-0001" for row in history["crossmatches"])
    filtered = client.get(
        "/api/v1/crossmatches", params={"result": "COMPATIBLE"}
    ).json()
    assert all(row["result"] == "COMPATIBLE" for row in filtered["crossmatches"])


def test_readiness_reports_embedded_modes_offline(client):
    ready = client.get("/health/ready").json()
    assert ready["status"] == "ready"
    assert ready["database"]["connected"] is True
    assert ready["cache"]["connected"] is True
    assert ready["database"]["detail"]["blood_units"] == 96
