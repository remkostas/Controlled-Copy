"""FR-OUT-03 in a real browser: copy a chat answer (issue #72)."""

import pytest

from tests.e2e.test_journey_a import CONTRAST_JS, SOP, ask, login, upload

pytestmark = [pytest.mark.e2e, pytest.mark.stage1]


def test_tc_out_003_copy_a_new_answer(page, server_url):
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    login(page, server_url)
    upload(page, SOP)
    page.wait_for_selector(".source")
    turn = ask(page, "What is the purpose of the procedure?")
    assert page.evaluate(CONTRAST_JS) == []
    turn.locator("[data-copy-markdown]").click()
    page.wait_for_selector("#toast .notice:has-text('Copied as Markdown')")
    copied = page.evaluate("navigator.clipboard.readText()")
    assert copied.startswith("# What is the purpose of the procedure?")
    assert "## Sources" in copied and "SOP-INB-001 rev 3" in copied
    assert page.js_errors == []
