"""FR-RET-04 (issue #67): an answer found with one source is still found after a second one is added."""

import pytest

from tests.helpers.pdf import make_pdf
from tests.helpers.responders import quote_passage_containing

pytestmark = [pytest.mark.integration, pytest.mark.stage1]

QUESTION = "What is the company motto?"
QUOTE = "Slogan: count twice."


@pytest.fixture
def meaning(fake, monkeypatch):
    """The embedding model knows that a slogan is a motto; full-text search does not."""
    embed = fake.embed
    monkeypatch.setattr(
        fake,
        "embed",
        lambda texts, *, model: embed([t.replace("Slogan", "motto") for t in texts], model=model),
    )


def test_tc_ret_004_a_second_source_does_not_push_the_quote_out(visitor, fake, meaning):
    """Eight pages of the second PDF share words with the question, so they are in both ranked
    lists. The right passage is the best match by meaning only, and used to lose its place."""
    fake.responder = quote_passage_containing(QUOTE, "The motto is to count twice.")
    visitor.upload("handbook.pdf", make_pdf([QUOTE]))
    first = visitor.ask(QUESTION).json()["answer"]
    assert first["kind"] == "answer"

    pages = [
        f"Company motto archive, folder {n}: letters, visits, budgets, travel, furniture, parking,"
        " catering, printers, badges, keys, lamps, plants, posters and seating."
        for n in range(8)
    ]
    visitor.upload("archive.pdf", make_pdf(pages))
    visitor.client.post(f"/notebooks/{visitor.notebook_id}/chat/clear", headers=visitor.headers)
    second = visitor.ask(QUESTION).json()["answer"]
    assert second["kind"] == "answer"
    assert second["citations"][0]["quote"] == first["citations"][0]["quote"]
