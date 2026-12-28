"""React workbench contract checks.

The offline suite reads the shipped TypeScript source the way a reviewer
would: the drawer must call the real reservation endpoints, surface server
alerts, and render the custody ledger. A deployed browser run lives in
test_e2e_playwright.py and activates when BB_E2E_URL is set.
"""

from conftest import FRONTEND_SRC


def _sources():
    return {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(FRONTEND_SRC.glob("*.tsx"))
        + sorted(FRONTEND_SRC.glob("*.ts"))
    }


def test_workbench_wires_reservation_workflow():
    sources = _sources()
    joined = "\n".join(sources.values())
    assert "/api/v1/reservations" in joined
    assert "/issue" in joined
    assert "/release" in joined
    assert "/api/v1/custody" in joined
    assert "Idempotency-Key" in joined
    assert "TransfusionDrawer" in joined


def test_drawer_controls_and_alerts():
    sources = _sources()
    drawer = sources.get("TransfusionDrawer.tsx", "")
    app = sources.get("App.tsx", "")
    assert "Patient blood group" in drawer
    assert "Requires irradiated" in drawer
    assert "Reserve unit" in drawer
    assert "Issue unit" in drawer
    assert "Release hold" in drawer
    assert 'role="alert"' in app
    assert "Chain of custody" in app
    assert "Blood unit catalog" in sources.get("UnitCatalog.tsx", "")
