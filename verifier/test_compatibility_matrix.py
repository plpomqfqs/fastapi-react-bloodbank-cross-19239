"""Exhaustive group matrix, preview reasons, and ledger ordering."""

RBC_ALLOWED = {
    "O": {"O", "A", "B", "AB"},
    "A": {"A", "AB"},
    "B": {"B", "AB"},
    "AB": {"AB"},
}
PLASMA_ALLOWED = {
    "AB": {"O", "A", "B", "AB"},
    "A": {"A", "O"},
    "B": {"B", "O"},
    "O": {"O"},
}


def _unit_for(client, component, abo, rh):
    units = client.get(
        "/api/v1/units", params={"component": component, "abo": abo, "rh": rh}
    ).json()["units"]
    fresh = [u for u in units if u["expires_at"] > "2027-01-04"]
    assert fresh, (component, abo, rh)
    return fresh[0]


def _preview(client, unit_id, abo, rh, irradiated=False):
    response = client.get(
        "/api/v1/compatibility",
        params={
            "unit_id": unit_id,
            "patient_abo": abo,
            "patient_rh": rh,
            "requires_irradiated": irradiated,
        },
    )
    assert response.status_code == 200
    return response.json()


def test_full_rbc_matrix(client):
    checked = 0
    for donor_abo, recipients in RBC_ALLOWED.items():
        unit = _unit_for(client, "RBC", donor_abo, "-")
        for patient_abo in ("O", "A", "B", "AB"):
            report = _preview(client, unit["id"], patient_abo, "-")
            assert report["compatible"] is (patient_abo in recipients), report
            checked += 1
    assert checked == 16


def test_full_plasma_matrix(client):
    checked = 0
    for donor_abo, recipients in PLASMA_ALLOWED.items():
        unit = _unit_for(client, "PLASMA", donor_abo, "+")
        for patient_abo in ("O", "A", "B", "AB"):
            report = _preview(client, unit["id"], patient_abo, "-")
            assert report["compatible"] is (patient_abo in recipients), report
            checked += 1
    assert checked == 16


def test_preview_reports_every_blocking_reason(client, reserve):
    expired = _preview(client, "U-0004", "AB", "+", irradiated=False)
    assert expired["compatible"] is False
    assert "UNIT_EXPIRED" in expired["reasons"]
    plain = _preview(client, "U-0005", "B", "-", irradiated=True)
    assert plain["reasons"] == ["IRRADIATION_REQUIRED"]
    assert reserve().status_code == 201
    held = _preview(client, "U-0001", "O", "-")
    assert held["reasons"] == ["UNIT_ALREADY_HELD"]
    missing = client.get(
        "/api/v1/compatibility",
        params={"unit_id": "U-9999", "patient_abo": "O", "patient_rh": "-"},
    )
    assert missing.status_code == 404


def test_reservation_listing_and_filters(client, reserve):
    first = reserve().json()
    second = reserve(unit_id="U-0002", abo="A", rh="+", ward="W-02").json()
    listed = client.get("/api/v1/reservations").json()
    assert listed["total"] == 2
    assert {row["id"] for row in listed["reservations"]} == {first["id"], second["id"]}
    active = client.get("/api/v1/reservations", params={"status": "RESERVED"}).json()
    assert active["total"] == 2
    by_unit = client.get("/api/v1/reservations", params={"unit_id": "U-0002"}).json()
    assert [row["id"] for row in by_unit["reservations"]] == [second["id"]]
    client.post(
        "/api/v1/reservations/" + first["id"] + "/release", json={"actor": "nurse"}
    )
    released = client.get("/api/v1/reservations", params={"status": "RELEASED"}).json()
    assert [row["id"] for row in released["reservations"]] == [first["id"]]


def test_custody_ledger_preserves_action_order(client, reserve):
    first = reserve().json()
    client.post(
        "/api/v1/reservations/" + first["id"] + "/release", json={"actor": "nurse-a"}
    )
    second = reserve(ward="W-04").json()
    client.post(
        "/api/v1/reservations/" + second["id"] + "/issue",
        json={"actor": "tech-b"},
        headers={"Idempotency-Key": "order-key"},
    )
    custody = client.get("/api/v1/custody").json()["custody"]
    assert [row["action"] for row in custody] == ["RELEASED", "ISSUED"]
    assert [row["actor"] for row in custody] == ["nurse-a", "tech-b"]
    assert all(row["unit_id"] == "U-0001" for row in custody)


def test_issue_after_release_conflicts(client, reserve):
    reservation = reserve().json()
    client.post(
        "/api/v1/reservations/" + reservation["id"] + "/release",
        json={"actor": "nurse"},
    )
    response = client.post(
        "/api/v1/reservations/" + reservation["id"] + "/issue",
        json={"actor": "tech"},
        headers={"Idempotency-Key": "after-release"},
    )
    assert response.status_code == 409
