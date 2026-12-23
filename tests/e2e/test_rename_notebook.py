"""FR-NB-04 in a real browser: rename a notebook (issue #70)."""

import pytest

from tests.e2e.test_journey_a import CONTRAST_JS, SOP, login, upload

pytestmark = [pytest.mark.e2e, pytest.mark.stage1]


def test_tc_nb_004_rename_a_notebook(page, server_url):
    login(page, server_url)
    # An upload redraws the heading, so the control must work after one too.
    upload(page, SOP)
    page.wait_for_selector(".source")
    page.click("[data-toggle='rename-notebook']")
    assert page.evaluate("document.activeElement.id") == "rename-title"
    assert page.evaluate(CONTRAST_JS) == []
    page.fill("#rename-title", "Dock rules")
    with page.expect_navigation():
        page.press("#rename-title", "Enter")
    assert page.locator(".chat-intro h1").inner_text() == "Dock rules"
    assert page.locator("#nb-select option:checked").inner_text() == "Dock rules"
    assert page.locator("#rename-notebook").is_hidden()
    assert page.locator(".source").count() == 1
    assert page.js_errors == []
