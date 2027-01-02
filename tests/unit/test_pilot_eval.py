"""No credentials, downloaded models, live providers or holdout questions."""

from pathlib import Path
from unittest.mock import Mock

import pytest

from controlled_copy.providers.openrouter import build_chat_request, build_embedding_request

pytestmark = [pytest.mark.stage1, pytest.mark.unit]


def test_pilot_rejects_uncapped_and_resetting_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    from run_pilot import allowance

    data = dict(limit=1, limit_remaining=0.4, limit_reset=None)
    assert allowance(data) == 0.4
    for overrides in [
        dict(limit=None),
        dict(limit=1.01),
        dict(limit_reset="daily"),
        dict(limit_remaining=None),
        dict(limit_remaining=0),
        dict(limit_remaining=float("nan")),
    ]:
        with pytest.raises(ValueError):
            allowance({**data, **overrides})
    with pytest.raises(ValueError):
        allowance({})


def test_pilot_books_every_attempt_before_sending(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    from run_pilot import BGE, LUNA, Ledger

    ledger = Ledger(0.003)
    chat = build_chat_request([], {}, "answer", LUNA, {"prompt": 0.1, "completion": 0.5})
    embed = build_embedding_request(["sample"], BGE, 0.01)
    send = Mock(side_effect=[{"usage": {"cost": 0.00001}}, {}, TimeoutError])
    ledger.send(send, "/embeddings", None, embed, 5)
    assert ledger.booked == pytest.approx(0.00001)
    ledger.send(send, "/embeddings", None, embed, 5)
    assert ledger.booked > 0.00001
    with pytest.raises(TimeoutError):
        ledger.send(send, "/chat/completions", None, chat, 5)
    assert ledger.booked > 0.002
    with pytest.raises(RuntimeError, match="budget"):
        ledger.send(send, "/chat/completions", None, chat, 5)
    assert send.call_count == 3
    assert ledger.stopped


def test_pilot_rejects_unexpected_provider_prices(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "eval"))
    from run_pilot import BGE, Ledger

    send = Mock()
    ledger = Ledger(1)
    for request in [
        build_embedding_request(["a"], BGE, 0.1),
        build_embedding_request(["a"], "unknown", 0.01),
    ]:
        with pytest.raises(ValueError):
            ledger.send(send, "/embeddings", None, request, 5)
    send.assert_not_called()
