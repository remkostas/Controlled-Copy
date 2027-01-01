"""Offline checks for #93. No model or evaluation cases required."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from controlled_copy.ingestion.chunking import chunk_pdf, join_pages

pytestmark = [pytest.mark.unit, pytest.mark.stage1]


def test_reader_grade_requires_fact_in_original_anchor(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    from run_reader import grade

    text, starts = join_pages(["A red token is missing.", "It was a red coat."])
    chunks = chunk_pdf(text, starts)
    case = dict(quote_must_contain="It was a red coat.", keywords=["red"], min_keywords=1)
    result = grade(case, text, chunks, (4, 1, 9, 12))
    assert result["outcome"] == "correct"
    assert text[slice(*result["span"])] == "red"
    assert text[slice(*result["citation"])] == "It was a red coat"
    assert grade(case, text, chunks, (4, 0, 2, 5))["outcome"] == "wrong"
    assert grade(case, text, chunks, (4, 1, 13, 17))["outcome"] == "wrong"
    assert grade({}, text, chunks, (4, 1, 9, 12))["outcome"] == "unsupported_answer"
    assert grade(case, text, chunks, (0, 1, 9, 12))["outcome"] == "reader_refusal"
    assert grade(case, text, chunks, None)["outcome"] == "invalid"


def test_reader_cannot_join_spans_or_read_unselected_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    from run_reader import best_span, blocks

    text, starts = join_pages(["One", "Two", "Three", "Four"])
    chunks = chunk_pdf(text, starts)
    tokenizer = SimpleNamespace(encode=lambda *_: SimpleNamespace(ids=[1, 2]))
    assert list(blocks(chunks, [3, 0, 2], tokenizer, "?")) == [[0], [2, 3]]
    enc = SimpleNamespace(sequence_ids=[None, 0, 1, 1], offsets=[(0, 0), (0, 1), (0, 3), (5, 8)])
    result = best_span(enc, np.array([1, 50, 5, 0]), np.array([1, 50, 0, 6]), [(0, 0, 3), (1, 5, 8)])
    assert result == (4, 1, 0, 3)
