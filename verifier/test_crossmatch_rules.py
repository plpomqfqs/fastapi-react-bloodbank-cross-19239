"""Compatibility, expiry, irradiation, hold window, and custody rules."""

from datetime import datetime, timedelta, timezone

from conftest import FIXTURE_NOW


def test_universal_donor_reserves_for_any_rbc_patient(reserve):
    response = reserve(unit_id="U-0001", abo="AB", rh="+", irradiated=True)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "RESERVED"
    hold = datetime.fromisoformat(body["hold_expires_at"])
    assert hold - FIXTURE_NOW == timedelta(hours=48)


def test_rh_positive_unit_blocked_for_rh_negative_patient(reserve):
    response = reserve(unit_id="U-0002", abo="A", rh="-")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INCOMPATIBLE_GROUP"


def test_abo_incompatible_rbc_blocked(reserve):
    response = reserve(unit_id="U-0005", abo="A", rh="+")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INCOMPATIBLE_GROUP"


def test_plasma_direction_is_inverted(reserve):
    ok = reserve(unit_id="U-0003", abo="O", rh="-")
    assert ok.status_code == 201
    blocked = reserve(unit_id="U-0006", abo="A", rh="+")
    assert blocked.status_code == 422
    assert blocked.json()["detail"]["code"] == "INCOMPATIBLE_GROUP"


def test_expired_unit_reports_403_before_compatibility(reserve):
    response = reserve(unit_id="U-0004", abo="AB", rh="+")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "UNIT_EXPIRED"


def test_irradiation_requirement_enforced(reserve):
    response = reserve(unit_id="U-0005", abo="B", rh="-", irradiated=True)
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "IRRADIATION_REQUIRED"


def test_unknown_unit_is_404(reserve):
    response = reserve(unit_id="U-9999")
    assert response.status_code == 404


def test_second_hold_on_same_unit_conflicts(client, reserve):
    assert reserve().status_code == 201
    again = reserve(ward="W-02")
    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "UNIT_ALREADY_HELD"
    unit = client.get("/api/v1/units/U-0001").json()
    assert unit["status"] == "RESERVED"


def test_issue_is_idempotent_and_writes_one_custody_row(client, reserve):
    reservation = reserve().json()
    headers = {"Idempotency-Key": "issue-key-1"}
    first = client.post(
        "/api/v1/reservations/" + reservation["id"] + "/issue",
        json={"actor": "blood-bank-tech"},
        headers=headers,
    )
    assert first.status_code == 201
    assert first.json()["replayed"] is False
    replay = client.post(
        "/api/v1/reservations/" + reservation["id"] + "/issue",
        json={"actor": "blood-bank-tech"},
        headers=headers,
    )
    assert replay.status_code == 200
    assert replay.json()["replayed"] is True
    assert replay.json()["custody"]["id"] == first.json()["custody"]["id"]
    custody = client.get("/api/v1/custody").json()
    assert custody["total"] == 1
    assert custody["custody"][0]["action"] == "ISSUED"
    assert client.get("/api/v1/units/U-0001").json()["status"] == "ISSUED"
    fetched = client.get("/api/v1/reservations/" + reservation["id"]).json()
    assert fetched["status"] == "ISSUED"


def test_issue_requires_idempotency_key(client, reserve):
    reservation = reserve().json()
    response = client.post(
        "/api/v1/reservations/" + reservation["id"] + "/issue",
        json={"actor": "blood-bank-tech"},
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"


def test_issue_with_new_key_after_issue_conflicts(client, reserve):
    reservation = reserve().json()
    url = "/api/v1/reservations/" + reservation["id"] + "/issue"
    assert client.post(url, json={"actor": "tech"}, headers={"Idempotency-Key": "k1"}).status_code == 201
    second = client.post(url, json={"actor": "tech"}, headers={"Idempotency-Key": "k2"})
    assert second.status_code == 409


def test_hold_window_closes_after_48_hours(app, client, reserve):
    reservation = reserve().json()
    app.state.clock.set(FIXTURE_NOW + timedelta(hours=48, minutes=1))
    response = client.post(
        "/api/v1/reservations/" + reservation["id"] + "/issue",
        json={"actor": "blood-bank-tech"},
        headers={"Idempotency-Key": "late-key"},
    )
    assert response.status_code == 410
    assert response.json()["detail"]["code"] == "HOLD_EXPIRED"


def test_release_returns_unit_to_stock_and_logs_custody(client, reserve):
    reservation = reserve().json()
    released = client.post(
        "/api/v1/reservations/" + reservation["id"] + "/release",
        json={"actor": "ward-nurse"},
    )
    assert released.status_code == 201
    assert released.json()["custody"]["action"] == "RELEASED"
    assert client.get("/api/v1/units/U-0001").json()["status"] == "AVAILABLE"
    assert reserve(ward="W-03").status_code == 201
    actions = [row["action"] for row in client.get("/api/v1/custody").json()["custody"]]
    assert actions == ["RELEASED"]


def test_release_of_issued_reservation_conflicts(client, reserve):
    reservation = reserve().json()
    client.post(
        "/api/v1/reservations/" + reservation["id"] + "/issue",
        json={"actor": "tech"},
        headers={"Idempotency-Key": "k9"},
    )
    response = client.post(
        "/api/v1/reservations/" + reservation["id"] + "/release",
        json={"actor": "tech"},
    )
    assert response.status_code == 409


def test_invalid_patient_group_is_validation_error(client):
    response = client.post(
        "/api/v1/reservations",
        json={
            "unit_id": "U-0001",
            "ward_id": "W-01",
            "patient_abo": "X",
            "patient_rh": "-",
            "requires_irradiated": False,
            "requested_by": "nurse",
        },
    )
    assert response.status_code == 422
