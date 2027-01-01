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
