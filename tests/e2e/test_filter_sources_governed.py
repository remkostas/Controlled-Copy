"""FR-SRC-12 with every layer on: the source filter in the demo notebook, and after an edit of
document control (stage 2)."""

import pytest

from tests.e2e.test_core_functions import GUIDE, SOP, add
from tests.e2e.test_filter_sources import GUIDE_TITLE, status, titles
from tests.e2e.test_journey_a import CONTRAST_JS, login

pytestmark = [pytest.mark.e2e, pytest.mark.stage2]


@pytest.fixture
def settings(settings):
    return settings.model_copy(update={"feature_governance": True, "feature_model_picker": True})


@pytest.mark.parametrize("width", [1366, 390])
def test_tc_src_014_in_the_demo_notebook(page, server_url, width):
    page.set_viewport_size({"width": width, "height": 844})
    login(page, server_url)
    page.select_option("#nb-select", label="Inbound Operations")
    page.wait_for_selector("h1:has-text('Inbound Operations')", state="attached")
    if width < 900:
        page.click(".mobile-tabs [data-tab='sources']")
    assert len(titles(page)) == 8
    page.fill("#filter-name", "error guide")
    assert titles(page) == [GUIDE_TITLE]
    assert status(page) == "1 of 8 shown, 7 hidden still selected"
    page.select_option("#filter-type", "Markdown")
    assert titles(page) == [GUIDE_TITLE]
    assert page.evaluate(CONTRAST_JS) == []
    page.click("[data-clear-filter]")
    assert len(titles(page)) == 8
    assert page.js_errors == []


def test_tc_src_014_kept_after_editing_document_control(page, server_url):
    login(page, server_url)
    add(page, SOP, 1)
    add(page, GUIDE, 2)
    page.fill("#filter-name", "guide")
    page.locator(".source:visible .source__edit").click()
    page.fill("#edit-revision", "9")
    with page.expect_navigation():
        page.click("#edit-doc-control button[type=submit]")
    assert titles(page) == [GUIDE_TITLE] and page.input_value("#filter-name") == "guide"
    assert "Rev 9" in page.locator(".source:visible .badges").inner_text()
    assert page.js_errors == []
