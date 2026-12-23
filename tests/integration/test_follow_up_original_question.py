"""TC-FUP-005: a rewrite that matches too weakly does not refuse a question that matches itself."""

import pytest

from tests.conftest import corpus_file
from tests.helpers.responders import quote_passage_containing

pytestmark = [pytest.mark.integration, pytest.mark.stage1]

QUESTION = "What is the quantity tolerance?"
DRIFTED = "How much leeway is acceptable?"
QUOTE = "Deviations of up to 2% of the ordered quantity or 2 units"


@pytest.fixture
def drifting(visitor, fake):
    """A chat with one answer, whose next question the model rewrites in other words."""
    name = "SOP-INB-001_inbound-receiving_rev3.md"
    visitor.upload(name, corpus_file(name))
    answer = quote_passage_containing(QUOTE)
    fake.responder = lambda request: (
        {"search_question": DRIFTED} if request.schema_name == "rewrite" else answer(request)
    )
    assert visitor.ask(QUESTION).json()["answer"]["kind"] == "answer"
    fake.chat_calls.clear()
    return visitor


def test_tc_fup_005_the_same_question_is_still_answered(drifting, fake):
    answer = drifting.ask(QUESTION).json()["answer"]
    assert answer["kind"] == "answer"
    assert [c["quote"] for c in answer["citations"]] == [QUOTE]
    # The model is asked the rewritten question: only that one is complete without the chat.
    assert DRIFTED in fake.chat_calls[-1].user


def test_tc_fup_005_a_question_no_source_covers_is_still_refused(drifting, fake):
    answer = drifting.ask("What is the forklift speed limit in the yard?").json()["answer"]
    assert answer["kind"] == "refusal"
    assert [c.schema_name for c in fake.chat_calls] == ["rewrite"], "no answer is generated"
