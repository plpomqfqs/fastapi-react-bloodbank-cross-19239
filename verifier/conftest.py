"""Behavior only verifier fixtures.

Tests talk to the application through HTTP and read the frontend source as
a user facing contract. They never import store internals, so a second
correct architecture passes unchanged. BB_WORKSPACE points the suite at a
candidate workspace copy; the default is the repository workspace.
"""

from __future__ import annotations

import importlib
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = Path(os.environ.get("BB_WORKSPACE", REPO_ROOT / "workspace")).resolve()
BACKEND = WORKSPACE / "backend"
FRONTEND_SRC = WORKSPACE / "frontend" / "src"

FIXTURE_NOW = datetime(2027, 1, 4, 8, 0, 0, tzinfo=timezone.utc)


def load_app():
    for name in ("main", "store", "domain", "seed_bloodbank"):
        sys.modules.pop(name, None)
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))
    module = importlib.import_module("main")
    app = module.create_app()
    app.state.clock.set(FIXTURE_NOW)
    return app


@pytest.fixture()
def app():
    return load_app()


@pytest.fixture()
def client(app):
    return TestClient(app)


@pytest.fixture()
def reserve(client):
    def _reserve(unit_id="U-0001", abo="O", rh="-", irradiated=False, ward="W-01"):
        return client.post(
            "/api/v1/reservations",
            json={
                "unit_id": unit_id,
                "ward_id": ward,
                "patient_abo": abo,
                "patient_rh": rh,
                "requires_irradiated": irradiated,
                "requested_by": "verifier-nurse",
            },
        )

    return _reserve
