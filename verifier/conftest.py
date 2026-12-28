"""Behavior only verifier fixtures.

Tests talk to the application through HTTP semantics and read the frontend
source as a user facing contract. They never import store internals, so a
second correct architecture passes unchanged. BB_WORKSPACE points the suite
at a candidate workspace copy; the default is the repository workspace.

The client below is a pure standard library ASGI caller: it invokes
app(scope, receive, send) directly via asyncio.run, so the verifier needs
no third party HTTP library, opens no port, and is safe to share or
recreate across threads because every request builds its own scope.
"""

from __future__ import annotations

import asyncio
import importlib
import json as jsonlib
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE = Path(os.environ.get("BB_WORKSPACE", REPO_ROOT / "workspace")).resolve()
BACKEND = WORKSPACE / "backend"
FRONTEND_SRC = WORKSPACE / "frontend" / "src"

FIXTURE_NOW = datetime(2027, 1, 4, 8, 0, 0, tzinfo=timezone.utc)


class AsgiResponse:
    def __init__(self, status_code, headers, content):
        self.status_code, self.headers, self.content = status_code, headers, content
        self.text = content.decode("utf-8", errors="replace")

    def json(self):
        return jsonlib.loads(self.text)


class AsgiClient:
    """Minimal synchronous ASGI client: get/post with params, json, headers."""

    def __init__(self, app):
        self.app = app

    def get(self, path, params=None, headers=None):
        return self.request("GET", path, params=params, headers=headers)

    def post(self, path, json=None, params=None, headers=None):
        return self.request("POST", path, params=params, json=json, headers=headers)

    def request(self, method, path, params=None, json=None, headers=None):
        parts = urlsplit(path)
        query = parts.query or (urlencode(params) if params else "")
        body = jsonlib.dumps(json).encode() if json is not None else b""
        raw = {"host": "testserver", "content-length": str(len(body))}
        if json is not None:
            raw["content-type"] = "application/json"
        raw.update({k.lower(): v for k, v in (headers or {}).items()})
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                 "method": method, "scheme": "http", "path": parts.path,
                 "raw_path": parts.path.encode(), "query_string": query.encode(),
                 "root_path": "", "headers": [[k.encode(), v.encode()] for k, v in raw.items()],
                 "client": ("testclient", 50000), "server": ("testserver", 80)}
        sent, delivered = [], False

        async def receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        asyncio.run(self.app(scope, receive, send))
        start = next(m for m in sent if m["type"] == "http.response.start")
        content = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
        resp_headers = {k.decode().lower(): v.decode() for k, v in start.get("headers", [])}
        return AsgiResponse(start["status"], resp_headers, content)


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
    return AsgiClient(app)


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
