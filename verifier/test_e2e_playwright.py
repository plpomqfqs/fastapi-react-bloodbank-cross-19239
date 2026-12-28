"""Browser end to end flow for a deployed stack.

Set BB_E2E_URL to the running workbench origin and install playwright with
its Chromium build to execute this module. Without that environment the
module skips, and the offline UI contract tests carry the coverage.
"""

import os

import pytest

BASE_URL = os.environ.get("BB_E2E_URL", "")

pytestmark = pytest.mark.skipif(
    not BASE_URL, reason="BB_E2E_URL not set; deployed browser run not requested"
)


def test_reserve_and_issue_from_workbench():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.goto(BASE_URL)
        page.get_by_text("Blood Bank Workbench").wait_for()
        page.get_by_role("cell", name="U-0001").click()
        page.get_by_label("Patient blood group").select_option("O-")
        page.get_by_role("button", name="Reserve unit").click()
        page.get_by_role("alert").filter(has_text="Reserved U-0001").wait_for()
        page.get_by_role("button", name="Issue unit").click()
        page.get_by_role("alert").filter(has_text="Issued U-0001").wait_for()
        page.get_by_text("Chain of custody").wait_for()
        browser.close()
