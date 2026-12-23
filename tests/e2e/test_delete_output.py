"""FR-STU-09 in a real browser: delete a single Studio output (issue #71)."""

import pytest

from tests.e2e.conftest import confirm
from tests.e2e.test_journey_a import CONTRAST_JS, SOP, login, upload

pytestmark = [pytest.mark.e2e, pytest.mark.stage1]


def make(page, name: str) -> None:
    before = page.locator(".output-item").count()
    page.click(f".studio-action:has-text('{name}')")
    page.wait_for_function("n => document.querySelectorAll('.output-item').length === n", arg=before + 1)
    page.locator("#output-reader").wait_for()


def test_tc_stu_009_delete_one_output_then_the_last(page, server_url):
    login(page, server_url)
    upload(page, SOP)
    page.wait_for_selector(".source")
    assert page.locator("#outputs-empty").is_visible()
    make(page, "Briefing")
    page.click("[data-reader-close]")
    make(page, "FAQ")
    assert page.locator("#outputs-empty").is_hidden()
    assert page.locator("#output-reader [data-delete-output]").count() == 0

    # Delete the output that is being read, from the list next to it.
    item = page.locator(".output-item", has=page.locator(".output__name", has_text="FAQ"))
    item.locator("summary").click()
    item.locator("[data-delete-output]").click()
    page.locator("#confirm-dialog[open] button[value=cancel]").click()
    assert page.locator(".output-item").count() == 2, "Cancel changes nothing"
    item.locator("[data-delete-output]").click()
    confirm(page, "Delete")
    page.wait_for_function("() => document.querySelectorAll('.output-item').length === 1")
    assert page.locator("#output-reader").is_hidden(), "nothing left to read"
    assert page.locator(".output__name").inner_text() == "Briefing"
    assert page.evaluate("document.activeElement.id") == "outputs-title"

    if not page.locator("[data-delete-output]").is_visible():
        page.locator(".output-item summary").click()
    assert page.evaluate(CONTRAST_JS) == []
    page.locator("[data-delete-output]").click()
    confirm(page, "Delete")
    page.locator("#outputs-empty").wait_for()
    page.reload()
    assert page.locator(".output-item").count() == 0
    assert page.js_errors == []
