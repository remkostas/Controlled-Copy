"""FR-RET-04 (issue #67): an answer found with one source is still found after a second one is added."""

import pytest

from controlled_copy.providers.base import ProviderError
from tests.helpers.pdf import make_pdf
from tests.helpers.responders import all_quotes_invalid, quote_passage_containing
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


FOURTH_QUOTE = "Company motto: count twice."


def fourth_place_book():
    return make_pdf(["Company motto index."] * 3 + [FOURTH_QUOTE])


def competing_book():
    return make_pdf(["Company motto."] * 7)


@pytest.mark.parametrize("same_chat", [False, True], ids=["new-chat", "same-chat"])
def test_tc_ret_004_fourth_ranked_quote_survives_second_pdf(visitor, fake, settings, same_chat):
    settings.evidence_floor = 0.52
    fake.responder = quote_passage_containing(FOURTH_QUOTE)
    visitor.upload("book.pdf", fourth_place_book())
    first = visitor.ask(QUESTION).json()["answer"]
    assert first["kind"] == "answer"
    assert FOURTH_QUOTE in fake.chat_calls[-1].passages()[3][1]

    visitor.upload("other.pdf", competing_book())
    if not same_chat:
        visitor.client.post(f"/notebooks/{visitor.notebook_id}/chat/clear", headers=visitor.headers)
    fake.chat_calls.clear()
    before = fake.embed_calls
    second = visitor.ask(QUESTION).json()["answer"]
    calls = [r for r in fake.chat_calls if r.schema_name == "answer"]
    assert not any(FOURTH_QUOTE in text for _, text in calls[0].passages())
    assert second["kind"] == "answer"
    assert second["citations"] == first["citations"]
    assert len(calls) == 2
    assert len(fake.chat_calls) == 2 + int(same_chat)
    assert fake.embed_calls == before + 1
    assert len(calls[1].passages()) == 10  # Four from the book, six from the other PDF.


@pytest.mark.parametrize("count", [5, 20])
def test_tc_ret_004_round_robin_retry_is_bounded(visitor, fake, count):
    for i in range(count):
        visitor.upload(f"book{i}.pdf", make_pdf([f"Company motto index {i}."] * 7))
    fake.responder = quote_passage_containing(FOURTH_QUOTE)
    before = fake.embed_calls
    answer = visitor.ask(QUESTION).json()["answer"]
    assert answer["kind"] == "refusal"
    assert fake.embed_calls == before + 1
    assert len(fake.chat_calls) == 2
    passages = [text for _, text in fake.chat_calls[-1].passages()]
    assert passages == [f"Company motto index {i % count}." for i in range(20)]


def test_tc_ret_004_no_retry_for_verified_statement_even_if_irrelevant(visitor, fake):
    visitor.upload("book.pdf", fourth_place_book())
    visitor.upload("other.pdf", make_pdf(["Company motto index."] * 7))
    # The default fake quotes the first passage, which does not answer the question.
    answer = visitor.ask(QUESTION).json()["answer"]
    assert answer["kind"] == "answer"
    assert answer["citations"][0]["quote"] == "Company motto index"
    assert len(fake.chat_calls) == 1


def test_tc_ret_004_weak_search_never_generates(visitor, fake, settings):
    settings.evidence_floor = 0.52
    visitor.upload("book.pdf", fourth_place_book())
    visitor.upload("other.pdf", competing_book())
    answer = visitor.ask("What is the forklift speed limit?").json()["answer"]
    assert answer["kind"] == "refusal"
    assert not fake.chat_calls


def test_tc_ret_004_no_new_chunks_no_second_answer(visitor, fake):
    visitor.paste("Index", "Company motto index.")
    visitor.paste("Folder", "Company motto folder.")
    fake.responder = quote_passage_containing(FOURTH_QUOTE)
    assert visitor.ask(QUESTION).json()["answer"]["kind"] == "refusal"
    assert len(fake.chat_calls) == 1


def test_tc_ret_004_retry_excludes_unselected_source(visitor, fake):
    visitor.upload("book.pdf", fourth_place_book())
    visitor.upload("other.pdf", competing_book())
    visitor.paste("Index", "Company motto index.")
    fake.responder = quote_passage_containing(FOURTH_QUOTE)
    answer = visitor.ask(QUESTION, visitor.sources[1:]).json()["answer"]
    assert answer["kind"] == "refusal"
    assert len(fake.chat_calls) == 2
    assert all(FOURTH_QUOTE not in request.user for request in fake.chat_calls)


def test_tc_ret_004_retry_verifies_again_after_invalid_quotes(visitor, fake):
    visitor.upload("book.pdf", fourth_place_book())
    visitor.upload("other.pdf", competing_book())
    invalid = all_quotes_invalid()
    valid = quote_passage_containing(FOURTH_QUOTE)
    fake.responder = lambda request: invalid(request) if len(fake.chat_calls) == 1 else valid(request)
    answer = visitor.ask(QUESTION).json()["answer"]
    assert len(fake.chat_calls) == 2
    assert answer["kind"] == "answer"
    assert answer["removed"] == 0
    assert [c["quote"] for c in answer["citations"]] == [FOURTH_QUOTE.rstrip(".")]
    assert answer["citations"][0]["source_id"] == visitor.sources[0]


def test_tc_ret_004_failed_retry_keeps_first_refusal(visitor, fake):
    visitor.upload("book.pdf", fourth_place_book())
    visitor.upload("other.pdf", competing_book())
    answer = quote_passage_containing(FOURTH_QUOTE)

    def respond(request):
        if len(fake.chat_calls) > 1:
            raise ProviderError("retry unavailable")
        return answer(request)

    fake.responder = respond
    response = visitor.ask(QUESTION)
    assert response.status_code == 200
    refusal = response.json()["answer"]
    assert refusal["kind"] == "refusal"
    assert refusal["reason"] == "not found"
    assert len(fake.chat_calls) == 3  # First answer, then the retry's primary and fallback.
