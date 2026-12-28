"""Exclusive hold behaviour under concurrent reservation pressure."""

import threading

from fastapi.testclient import TestClient


def test_ten_way_race_for_rare_unit_yields_one_hold(app):
    outcomes = []
    barrier = threading.Barrier(10)

    def attempt(index):
        client = TestClient(app)
        barrier.wait(timeout=10)
        response = client.post(
            "/api/v1/reservations",
            json={
                "unit_id": "U-0001",
                "ward_id": "W-{:02d}".format(index + 1),
                "patient_abo": "O",
                "patient_rh": "-",
                "requires_irradiated": True,
                "requested_by": "racer-{}".format(index),
            },
        )
        outcomes.append(response.status_code)

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert sorted(outcomes) == [201] + [409] * 9
    client = TestClient(app)
    assert client.get("/api/v1/units/U-0001").json()["status"] == "RESERVED"
    assert client.get("/api/v1/custody").json()["total"] == 0
