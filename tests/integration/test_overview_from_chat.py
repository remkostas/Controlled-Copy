"""FR-STU-10: a refusal offers the Summary (issue #59)."""

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.stage1]


def refusal_button(page: str) -> str:
    return page.split('class="refusal"', 1)[1].split("data-chat-summary", 1)[1].split(">", 1)[0]


def test_tc_stu_010_the_offer_is_off_when_the_daily_budget_is_used(visitor, settings):
    visitor.paste("Dock rules", "Inbound trucks are unloaded at dock two.")
    assert visitor.ask("Fasse das Dokument zusammen").json()["answer"]["kind"] == "refusal"
    button = refusal_button(visitor.refresh().page)
    assert f'hx-post="/notebooks/{visitor.notebook_id}/studio/summary"' in button
    assert 'hx-include="#source-list-wrap"' in button and " disabled" not in button
    settings.model_calls_per_day = 0
    assert " disabled" in refusal_button(visitor.refresh().page)
