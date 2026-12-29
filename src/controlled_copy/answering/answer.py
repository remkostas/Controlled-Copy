"""Answer a question (or follow-up) from the selected sources of a notebook."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from itertools import zip_longest
from typing import Any

from pydantic import BaseModel, Field

from controlled_copy.answering import prompts
from controlled_copy.answering.citations import (
    CitationNumbering,
    StatementOut,
    VerifiedStatements,
    verify_statements,
)
from controlled_copy.answering.generate import GenerationError, generate
from controlled_copy.clock import berlin_today
from controlled_copy.errors import PROVIDER_UNAVAILABLE, UserFacingError
from controlled_copy.limits import DAILY_LIMIT_MESSAGE, LimitExceeded
from controlled_copy.logs import log_event
from controlled_copy.providers.base import ChatResult, ProviderError
from controlled_copy.retrieval.search import (
    Passage,
    RetrievalResult,
    embed_query,
    extract_identifiers,
    retrieve,
)
from controlled_copy.services import Services
from controlled_copy.storage.repo import CHAT_CLEARED, TOMBSTONE, OwnedNotebook


class AnswerOut(BaseModel):
    statements: list[StatementOut] = Field(max_length=20)
    unanswerable: list[str] = Field(max_length=10)


class RewriteOut(BaseModel):
    search_question: str = Field(max_length=2000)


class AskError(UserFacingError):
    """A question that cannot be answered as asked."""


@dataclass
class TurnResult:
    turn_id: str
    question: str
    search_query: str | None
    answer: dict[str, Any]
    status: str = "ok"


def history_turns(turns: list[sqlite3.Row], limit: int = 2) -> list[tuple[str, str, set[str]]]:
    """The last `limit` live turns: question, answer text and the sources behind them."""
    pairs: list[tuple[str, str, set[str]]] = []
    for turn in turns:
        if turn["status"] == TOMBSTONE:
            continue
        answer = json.loads(turn["answer_json"] or "{}")
        if answer.get("kind") == "answer":
            text = " ".join(s["text"] for s in answer.get("statements", []))
        else:
            text = "(not answered from the sources)"
        pairs.append((turn["question"], text, set(json.loads(turn["lineage_json"] or "[]"))))
    return pairs[-limit:]


def rewrite_question(services: Services, history: list[tuple[str, str]], question: str) -> str:
    payload, _ = generate(
        services,
        prompts.rewrite_messages(history, question),
        schema=prompts.REWRITE_SCHEMA,
        schema_name="rewrite",
        model_cls=RewriteOut,
    )
    rewritten = " ".join(payload.search_question.split())[: services.settings.max_question_chars]
    return rewritten or question


def _same_question(first: str, second: str) -> bool:
    return " ".join(first.lower().split()).rstrip("?.! ") == " ".join(second.lower().split()).rstrip("?.! ")


RETRY_PER_SOURCE = 6
RETRY_TOTAL = 20


def _retry_search(
    services: Services, source_ids: list[str], question: str, first: RetrievalResult
) -> RetrievalResult | None:
    """Recover from a drifted rewrite or a source crowding out another (#67)."""
    if len(source_ids) == 1:
        if first.query == question:
            return None
        retry = retrieve(services, source_ids, question)
    else:
        vector = first.query_vector if first.query == question else embed_query(services, question)
        ranked = [
            retrieve(services, [source_id], question, query_vector=vector).passages[:RETRY_PER_SOURCE]
            for source_id in source_ids
        ]
        # Take one hit from each source before taking any source's next hit.
        ordered = (p for row in zip_longest(*ranked) for p in row if p is not None)
        merged: dict[int, Passage] = {}
        for passage in ordered:
            merged.setdefault(passage.chunk_id, passage)
            if len(merged) == RETRY_TOTAL:
                break
        passages = list(merged.values())
        # A hit outside the cap must not open the gate for the passages we send.
        identifiers = extract_identifiers(question)
        retry = RetrievalResult(
            query=question,
            passages=passages,
            best_cosine=max((p.cosine for p in passages), default=0.0),
            identifiers=identifiers,
            exact_identifier_hit=any(
                code.lower() in p.text.lower() for code in identifiers for p in passages
            ),
        )
    seen = {p.chunk_id for p in first.passages}
    if not retry.above_floor(services.settings.evidence_floor) or all(
        p.chunk_id in seen for p in retry.passages
    ):
        return None
    return retry


def _generate_verified(
    services: Services, query: str, retrieval: RetrievalResult
) -> tuple[AnswerOut, ChatResult, CitationNumbering, VerifiedStatements]:
    messages, mapping = prompts.answer_messages(query, retrieval.passages, today=berlin_today())
    payload, result = generate(
        services, messages, schema=prompts.ANSWER_SCHEMA, schema_name="answer", model_cls=AnswerOut
    )
    numbering = CitationNumbering()
    verified = verify_statements(payload.statements, mapping, numbering)
    return payload, result, numbering, verified


def ask(services: Services, notebook: OwnedNotebook, question: str, selected_ids: list[str]) -> TurnResult:
    settings = services.settings
    repo = services.repo
    question = question.strip()
    if not question:
        raise AskError("Type a question first.", 422)
    if len(question) > settings.max_question_chars:
        raise AskError(f"Questions are limited to {settings.max_question_chars:,} characters.", 422)
    sources = repo.sources_by_ids(notebook, selected_ids)
    if not sources:
        raise AskError("Select at least one source to ask about.", 422)
    if services.budget.read_only():
        raise AskError(DAILY_LIMIT_MESSAGE, 503)
    source_ids = [row["id"] for row in sources]

    try:
        # New chat raises the generation; an answer that started before it is not stored.
        chat_epoch = repo.chat_epoch(notebook)
        turns = history_turns(repo.list_turns(notebook))
        history = [(q, text) for q, text, _ in turns]
        # Every source behind this turn: the selection, and the history a rewrite draws on.
        lineage = set(source_ids) | {s for _, _, sources in turns for s in sources}
        search_query: str | None = None
        if history:
            rewritten = rewrite_question(services, history, question)
            # Only show (and use) a rewrite that actually changed the question.
            search_query = None if _same_question(rewritten, question) else rewritten
        query = search_query or question
        retrieval = retrieve(services, source_ids, query)
        if search_query and not retrieval.above_floor(settings.evidence_floor):
            # The rewrite may have lost the words that match (#67): search the question as typed
            # too. The model still gets the rewrite, the only one that is complete on its own.
            retrieval = retrieve(services, source_ids, question)
        if not retrieval.above_floor(settings.evidence_floor):
            answer = refusal(len(source_ids), query, None)
            log_event(
                "answer",
                session=services.session_id,
                notebook=notebook.id,
                outcome="refused_floor",
                best_cosine=round(retrieval.best_cosine, 3),
                passages=len(retrieval.passages),
            )
            return _store(services, notebook, question, search_query, answer, lineage, chat_epoch)

        payload, result, numbering, verified = _generate_verified(services, query, retrieval)
        if not verified.statements:
            try:
                retry = _retry_search(services, source_ids, question, retrieval)
                if retry is not None:
                    # Keep the standalone question, but verify against the new prompt alone.
                    payload, result, numbering, verified = _generate_verified(services, query, retry)
                    retrieval = retry
            except (GenerationError, ProviderError, LimitExceeded):
                # Recovery is optional. Keep the first refusal if the retry cannot run.
                pass
    except ProviderError as exc:  # from the query embedding; generation errors are already user-facing
        raise AskError(PROVIDER_UNAVAILABLE, 502) from exc

    gaps = [" ".join(g.split())[:300] for g in payload.unanswerable if g.strip()][:5]
    if verified.statements:
        answer = {
            "kind": "answer",
            "statements": verified.statements,
            "citations": numbering.flat,
            "gaps": gaps,
            "removed": verified.removed,
            "searched_sources": len(source_ids),
            "search_query": query,
            "model": result.model,
            "fallback": result.fallback,
        }
    else:
        reason = gaps[0] if gaps else None
        answer = refusal(len(source_ids), query, reason)
        answer["removed"] = verified.removed
    log_event(
        "answer",
        session=services.session_id,
        notebook=notebook.id,
        outcome=answer["kind"],
        statements=len(verified.statements),
        removed=verified.removed,
        removed_citations=verified.removed_citations,
        best_cosine=round(retrieval.best_cosine, 3),
        model=result.model,
    )
    return _store(services, notebook, question, search_query, answer, lineage, chat_epoch)


def refusal(searched_sources: int, query: str, reason: str | None) -> dict[str, Any]:
    return {
        "kind": "refusal",
        "statements": [],
        "citations": [],
        "gaps": [],
        "removed": 0,
        "searched_sources": searched_sources,
        "search_query": query,
        "reason": reason,
    }


def _store(
    services: Services,
    notebook: OwnedNotebook,
    question: str,
    search_query: str | None,
    answer: dict[str, Any],
    lineage: set[str],
    chat_epoch: int,
) -> TurnResult:
    """Persist the turn with its lineage: every selected source and the sources behind the
    history used for a rewrite, so deleting any of them removes the turn (S-05)."""
    stored = services.repo.add_turn(notebook, question, answer, search_query, lineage, "ok", chat_epoch)
    if stored.status == CHAT_CLEARED:
        # New chat ran while the model was answering: nothing was stored, and the visitor is told
        # why (not that a source was deleted).
        return TurnResult(stored.id, "", None, {"kind": "chat_cleared"}, CHAT_CLEARED)
    if stored.status == TOMBSTONE:
        # A source was deleted while the model was answering: answer with what was stored.
        return TurnResult(stored.id, "", None, {"kind": "tombstone"}, TOMBSTONE)
    return TurnResult(stored.id, question, search_query, answer)
