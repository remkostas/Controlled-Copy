"""FR-RET-04 (issue #67): an answer found with one source is still found after a second one is added."""

import pytest

from tests.helpers.responders import all_quotes_invalid
from tests.helpers.second_source import QUESTION, QUOTE, archive, handbook, script_the_model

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


@pytest.mark.parametrize("invalid_quote", [False, True])
def test_tc_fup_005_strong_rewrite_finds_only_the_second_pdf(visitor, fake, monkeypatch, invalid_quote):
    script_the_model(fake, monkeypatch)
    answer = fake.responder
    rewrite = "Which company motto is in the archive folder?"

    def respond(request):
        if request.schema_name == "rewrite":
            return {"search_question": rewrite}
        if invalid_quote and not any(QUOTE in text for _, text in request.passages()):
            return all_quotes_invalid()(request)
        return answer(request)

    fake.responder = respond
    visitor.upload("handbook.pdf", handbook())
    first = visitor.ask(QUESTION).json()["answer"]
    assert first["kind"] == "answer"
    visitor.upload("archive.pdf", archive())
    fake.chat_calls.clear()
    second = visitor.ask(QUESTION).json()["answer"]
    assert not any(QUOTE in text for _, text in fake.chat_calls[1].passages())
    assert second["kind"] == "answer"
    assert [c["quote"] for c in second["citations"]] == [first["citations"][0]["quote"]]
    assert [call.schema_name for call in fake.chat_calls] == ["rewrite", "answer", "answer"]
    assert rewrite in fake.chat_calls[-1].user


def test_tc_fup_005_same_passages_do_not_trigger_another_answer(visitor, fake, monkeypatch):
    script_the_model(fake, monkeypatch)
    visitor.upload("handbook.pdf", handbook())
    assert visitor.ask(QUESTION).json()["answer"]["kind"] == "answer"
    fake.chat_calls.clear()
    invalid = all_quotes_invalid()
    fake.responder = lambda request: (
        {"search_question": "What is the motto?"} if request.schema_name == "rewrite" else invalid(request)
    )
    answer = visitor.ask(QUESTION).json()["answer"]
    assert answer["kind"] == "refusal"
    assert answer["removed"] > 0
    assert [call.schema_name for call in fake.chat_calls] == ["rewrite", "answer"]
