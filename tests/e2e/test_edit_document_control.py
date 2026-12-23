"""FR-META-03 in a real browser: edit document control after upload (issue #53)."""

import pytest

from tests.e2e.test_journey_a import CONTRAST_JS, SOP, upload
from tests.e2e.test_metadata_form import login, pytestmark, settings  # noqa: F401


def test_tc_meta_003_move_a_draft_to_approved(page, server_url):
    login(page, server_url)
    page.click("[data-toggle='paste-form']")
    page.fill("#paste-title", "Dock rule")
    page.fill("#paste-text", "Every damaged pallet is photographed before unloading.")
    page.click("#paste-form button[type=submit]")
    source = page.locator(".source:has-text('Dock rule')")
    source.wait_for()

    def open_form(label: str) -> None:
        source.get_by_role("button", name=f"{label} document control of Dock rule").click()
        page.locator("#edit-doc-control").wait_for()

    def save() -> None:
        with page.expect_navigation():
            page.click("#edit-doc-control button[type=submit]")

    open_form("Add")
    assert page.locator("#source-browser").is_hidden()
    page.fill("#edit-id", "DOCK-RULE-1")
    page.click("#edit-doc-control button[type=submit]")
    page.locator("#edit-doc-status .notice--error", has_text="Choose a status").wait_for()
    assert page.input_value("#edit-id") == "DOCK-RULE-1", "typed values stay after an error"
    page.js_errors.clear()  # the browser logs the refused request itself
    page.select_option("#edit-status", "draft")
    save()
    assert source.locator(".status").text_content() == "draft"

    page.fill("#situation", "A damaged pallet arrived at the dock.")
    page.click(".card-form button[type=submit]")
    page.locator("#output-reader").wait_for()
    page.click("[data-reader-close]")

    open_form("Edit")
    assert page.input_value("#edit-id") == "DOCK-RULE-1" and page.input_value("#edit-status") == "draft"
    assert page.evaluate(CONTRAST_JS) == []
    page.select_option("#edit-status", "approved")
    save()
    assert source.locator(".status").text_content() == "approved"
    assert "Outdated" in page.locator(".output__meta").text_content()
    if not page.locator(".output__outdated").is_visible():
        page.locator(".output summary").first.click()
    assert page.locator(".output__outdated").is_visible()
    assert page.evaluate(CONTRAST_JS) == []
    assert page.js_errors == []


@pytest.mark.parametrize("width", [1366, 390, 320])
def test_tc_meta_003_the_form_fits_the_panel(page, server_url, width):
    page.set_viewport_size({"width": width, "height": 844})
    login(page, server_url)
    if width < 900:
        page.click(".mobile-tabs [data-tab='sources']")
    upload(page, SOP)
    page.click(".source__edit")
    page.locator("#edit-doc-control").wait_for()
    panel = page.locator("#sources-panel .panel__body").bounding_box()
    for box in page.locator("#edit-doc-control .input, #edit-doc-control button").all():
        rect = box.bounding_box()
        assert rect["x"] >= panel["x"] and rect["x"] + rect["width"] <= panel["x"] + panel["width"] + 1
