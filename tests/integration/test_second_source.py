"""FR-RET-04 (issue #67): an answer found with one source is still found after a second one is added."""

import pytest

from tests.helpers.second_source import QUESTION, archive, handbook, script_the_model

pytestmark = [pytest.mark.integration, pytest.mark.stage1]


def test_tc_ret_004_a_second_source_does_not_push_the_quote_out(visitor, fake, monkeypatch):
    script_the_model(fake, monkeypatch)
    visitor.upload("handbook.pdf", handbook())
    first = visitor.ask(QUESTION).json()["answer"]
    assert first["kind"] == "answer"

    visitor.upload("archive.pdf", archive())
    visitor.client.post(f"/notebooks/{visitor.notebook_id}/chat/clear", headers=visitor.headers)
    second = visitor.ask(QUESTION).json()["answer"]
    assert second["kind"] == "answer"
    assert second["citations"][0]["quote"] == first["citations"][0]["quote"]
