"""Exercise the local transcript scorer without weights, network or held-out files."""

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

pytestmark = [pytest.mark.unit, pytest.mark.stage1]


class Encoder:
    def __init__(self) -> None:
        self.calls = self.tokens = 0
        self.inputs: list[str] = []

    def run(self, text: str) -> np.ndarray:
        self.calls += 1
        self.tokens += len(text.split())
        self.inputs.append(text)
        return np.array([0, 1] if text == "Unrelated?" else [1, 0], dtype=np.float32)


def test_selection_is_independent_of_floor_and_fake_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    import run_transcripts

    case: dict[str, Any] = dict(
        title="Example",
        kind="answer",
        quote_must_contain="Solid brass hinge.",
        keywords=["brass"],
        min_keywords=1,
    )
    path = tmp_path / "fixture.json"
    path.write_text(
        json.dumps(
            dict(
                document="sample",
                split="external",
                pages=["Solid brass hinge.", "Locked."],
                cases=[
                    dict(case, case_id="A", question="Unrelated?"),
                    dict(case, case_id="B", question="Which hinge?"),
                    dict(case_id="C", title="Contrast", kind="refusal", question="Who repaired the hinge?"),
                ],
            )
        )
    )
    encoder = Encoder()
    run = run_transcripts.run(path, "previous", encoder, None)
    assert encoder.inputs == [
        "Solid brass hinge.",
        "Solid brass hinge.\n\nLocked.",
        "Unrelated?",
        "Which hinge?",
        "Who repaired the hinge?",
    ]
    low, high, unsupported = run["rows"]
    assert low["quote_selected"] and not low["above_floor"]
    assert low["outcome"] == "floor_refusal" and low["fake_calls"] == 0
    assert high["outcome"] == "correct" and high["verified_citations"] == 1
    assert high["fts_rank"] == high["fused_rank"] == 1
    assert unsupported["outcome"] == "unsupported_answer"
    assert "quote_selected" not in unsupported


def test_candidate_sweep_reuses_query_and_separates_pool_from_selection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    import run_transcripts

    class RankedEncoder(Encoder):
        def run(self, text: str) -> np.ndarray:
            super().run(text)
            if text == "Which object?":
                return np.array([1, 0], dtype=np.float32)
            return np.array([1, int(text.split()[-1])], dtype=np.float32)

    pages = [f"Sample number {i}" for i in range(1, 49)]
    cases = [
        dict(
            case_id=str(i),
            title="Example",
            kind="answer",
            question="Which object?",
            quote_must_contain=pages[i - 1],
            keywords=["sample"],
            min_keywords=1,
        )
        for i in (27, 45)
    ]
    path = tmp_path / "long.json"
    path.write_text(json.dumps(dict(document="long", split="external", pages=pages, cases=cases)))
    encoder = RankedEncoder()
    run = run_transcripts.run(path, "baseline", encoder, None, sweep=True)
    assert encoder.calls == len(pages) + len(cases)
    first, second = run["rows"]
    for row in (first, second):
        assert row["fused_rank"] is None and row["vector_rank"] is None
        assert row["fake_calls"] == 1
        full = row["candidate_sweep"]["all"]
        assert full["vector_rank"] == full["fused_rank"] == int(row["case_id"])
        assert not full["quote_selected"] and full["selected"] == 6
    assert first["candidate_sweep"]["40"]["vector_rank"] == 27
    assert second["candidate_sweep"]["40"]["vector_rank"] is None


class LocalReader:
    def __init__(self) -> None:
        self.calls = self.inputs = self.outputs = 0
        self.prompts: list[str] = []

    def generate(self, prompt: str, limit: int) -> str:
        self.calls += 1
        self.prompts.append(prompt)
        return "1" if limit == 5 else "INVENTED"


def test_context_never_becomes_evidence_or_opens_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    import run_context

    pages = ["Solid brass hinge.", "The lever is stuck.", "Try again tomorrow.", "The final section."]
    path = tmp_path / "context.json"
    path.write_text(
        json.dumps(
            dict(
                document="sample",
                split="external",
                pages=pages,
                cases=[
                    dict(
                        case_id="A",
                        kind="answer",
                        question="Which hinge?",
                        quote_must_contain="Solid brass hinge.",
                        keywords=["brass"],
                        min_keywords=1,
                    ),
                    dict(case_id="B", kind="refusal", question="Unrelated?"),
                ],
            )
        )
    )
    reader = LocalReader()
    encoder = Encoder()
    run = run_context.run(path, encoder, reader, run_context.CHALLENGERS)
    assert any("INVENTED" in t for t in encoder.inputs)
    assert all("INVENTED" not in prompt for prompt in reader.prompts)
    assert run["index"]["parent"]["embedding_calls"] == 2
    for row in run["rows"]:
        assert row["selected"] == 4
        if row["case_id"] == "A":
            assert row["outcome"] == "correct" and row["quote_selected"]
            assert pages[0][row["start"] : row["end"]] == "Solid brass hinge"
        else:
            assert row["outcome"] == "floor_refusal" and not row["gate"]
            assert row["reader"]["local_calls"] == 0
            if row["arm"] == "query":
                assert row["native_gate"]


@pytest.mark.parametrize(
    ("reply", "outcome"), [("0", "reader_refusal"), ("9", "invalid_output"), ("invented", "invalid_output")]
)
def test_context_reader_must_choose_an_existing_line(
    monkeypatch: pytest.MonkeyPatch, reply: str, outcome: str
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    import run_context

    reader = LocalReader()
    monkeypatch.setattr(reader, "generate", lambda prompt, limit: reply)
    assert run_context.read_answer("Question?", [], "", reader) == (outcome, None)


def test_page_windows_keep_original_evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    import run_pages

    path = tmp_path / "pages.json"
    case = dict(case_id="one", kind="literal", question="Unrelated?", quote_must_contain="Brass.")
    path.write_text(json.dumps(dict(pages=["Start.\n\nBrass.\n\nEnd.", "Next.", "Last."], cases=[case])))
    _, text, _, chunks = run_pages.load_source(path)
    turns = list(run_pages.windows(text, chunks, "turn"))
    assert [unit.text for unit, _ in turns] == ["Start.\n\nBrass.", "Brass.\n\nEnd.", "Next.", "Last."]
    assert all(text[u.char_start : u.char_end] == u.text for u, _ in turns)
    assert [ids for _, ids in run_pages.windows(text, chunks, "pair")] == [(0, 1), (1, 2)]
    assert run_pages.blend([0, 2, 3], [0, 1, 4]) == [0, 2, 1]
    rows = run_pages.run(path, Encoder(), run_pages.ARMS)["rows"]
    assert len(rows) == 4
    for row in rows:
        assert not row["gate"] and row["quote_selected"]
        assert len(set(row["ordinals"])) == len(row["ordinals"]) <= len(rows[0]["ordinals"])
