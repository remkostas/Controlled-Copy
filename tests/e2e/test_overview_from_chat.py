"""FR-STU-10 in a real browser: a refused request for an overview offers the Summary (issue #59)."""

import pytest

from tests.e2e.test_journey_a import CONTRAST_JS, SOP, ask, login, upload

pytestmark = [pytest.mark.e2e, pytest.mark.stage1]


def test_tc_stu_010_a_refused_overview_request_offers_the_summary(page, server_url, fake):
    login(page, server_url)
    upload(page, SOP)
    page.wait_for_selector(".source")
    turn = ask(page, "Fasse das Dokument zusammen")
    assert [c for c in fake.chat_calls if c.schema_name == "answer"] == [], "refused by the search"
    assert page.evaluate(CONTRAST_JS) == []
    turn.locator(".refusal [data-chat-summary]").click()
    page.locator("#output-reader").wait_for()
    assert page.locator(".reader__title").text_content() == "Summary"
    assert page.locator(".reader__body button.cite").count() >= 1
    page.reload()
    assert page.locator(".output-item").count() == 1, "a reload writes no second Summary"
    assert page.locator(".refusal [data-chat-summary]").is_enabled(), "still offered after a reload"
    assert page.js_errors == []
