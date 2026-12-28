"""TC-UI-020: source title and displayed type filters."""

import pytest

from tests.conftest import CORPUS
from tests.e2e.test_journey_a import login, upload

pytestmark = [pytest.mark.e2e, pytest.mark.stage1]


def test_tc_ui_020_source_filters_combine_clear_and_keep_hidden_selection(page, server_url):
    page.set_viewport_size({"width": 1440, "height": 900})
    login(page, server_url)
    upload(page, CORPUS / "SOP-INB-001_inbound-receiving_rev3.md")
    page.get_by_role("button", name="Paste text").click()
    page.fill("#paste-title", "Alpha Manual")
    page.fill("#paste-text", "Alpha content.")
    page.click("#paste-form button[type=submit]")
    page.wait_for_selector(".source:has-text('Alpha Manual')")
    page.click("button[data-toggle='paste-form']")
    page.fill("#paste-title", "Beta Notes")
    page.fill("#paste-text", "Beta content.")
    page.click("#paste-form button[type=submit]")
    page.wait_for_selector(".source:nth-child(2)")

    search = page.get_by_role("searchbox", name="Filter sources by name")
    kind = page.get_by_label("Filter sources by type")
    assert kind.locator("option").all_text_contents() == [
        "All types",
        "PDF",
        "Markdown",
        "Text",
        "Pasted text",
    ]
    kind.select_option(label="Markdown")
    assert page.locator(".source:visible").count() == 1
    assert "Markdown" in page.locator(".source:visible").inner_text()
    kind.select_option(label="All types")
    page.locator(".source input[type=checkbox]").nth(1).check()
    search.fill("aLpHa")
    assert page.locator(".source:visible").count() == 1
    assert "Alpha Manual" in page.locator(".source:visible").inner_text()
    assert page.locator("[data-source-filter-status]").get_attribute("role") == "status"
    page.locator(".source:visible .source__title").click()
    page.wait_for_selector("#viewer-slot [data-viewer]")
    page.keyboard.press("Escape")
    assert page.locator(".source:visible").count() == 1
    assert search.input_value() == "aLpHa"

    kind.select_option(label="Pasted text")
    assert page.locator(".source:visible").count() == 1
    assert page.locator(".source input[type=checkbox]:checked").count() == 3
    clear = page.get_by_role("button", name="Clear filters")
    clear.focus()
    clear.press("Enter")
    assert page.locator(".source:visible").count() == 3
    assert page.evaluate("document.activeElement.id") == "source-filter-name"
    assert page.locator(".source input[type=checkbox]:checked").count() == 3

    # An upload swaps the list fragment but keeps the active filters applied.
    search.fill("does not match")
    page.click("button[data-toggle='paste-form']")
    page.fill("#paste-title", "Gamma Draft")
    page.fill("#paste-text", "Gamma content.")
    page.click("#paste-form button[type=submit]")
    page.wait_for_selector(".source:nth-child(4)", state="attached")
    assert page.locator(".source:visible").count() == 0
    assert page.locator(".source input[type=checkbox]:checked").count() == 4

    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("tab", name="Sources").click()
    filter_box = page.locator(".source-filters").bounding_box()
    assert filter_box["x"] + filter_box["width"] <= 390
    search.fill("no such title")
    assert page.locator(".source:visible").count() == 0
    assert "No sources match" in page.locator("[data-source-filter-status]").inner_text()
    assert page.locator(".source").count() == 4
    search.fill("")
    assert page.locator(".source:visible").count() == 4
    assert page.js_errors == []

    page.reload()
    page.get_by_role("tab", name="Sources").click()
    assert page.get_by_role("searchbox", name="Filter sources by name").input_value() == ""
    assert page.locator(".source:visible").count() == 4
    assert page.js_errors == []
