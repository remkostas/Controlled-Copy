"""Two PDFs for issue #67: the quote is the best match by meaning only, while eight pages of the
second PDF share words with the question and are found by both searches."""

from __future__ import annotations

from typing import Any

from tests.helpers.pdf import make_pdf
from tests.helpers.responders import quote_passage_containing

QUESTION = "What is the company motto?"
QUOTE = "Slogan: count twice."


def handbook() -> bytes:
    return make_pdf([QUOTE])


def archive() -> bytes:
    return make_pdf(
        [
            f"Company motto archive, folder {n}: letters, visits, budgets, travel, furniture, parking,"
            " catering, printers, badges, keys, lamps, plants, posters and seating."
            for n in range(8)
        ]
    )


def script_the_model(fake: Any, monkeypatch: Any) -> None:
    """The embedding model knows that a slogan is a motto (full-text search does not), and the
    generation model quotes the slogan when it is among the passages."""
    embed = fake.embed
    monkeypatch.setattr(
        fake,
        "embed",
        lambda texts, *, model: embed([t.replace("Slogan", "motto") for t in texts], model=model),
    )
    fake.responder = quote_passage_containing(QUOTE, "The motto is to count twice.")
