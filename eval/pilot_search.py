"""Evaluation-only replacement for the two imported retrieve aliases. Never changes the app."""

from dataclasses import replace
from functools import lru_cache
from unittest.mock import patch

import numpy as np

from controlled_copy.retrieval import search
from pilot_assets import ROOT
from run_reader import Interaction
from run_transcripts import LocalModel


class PilotSearch:
    def __init__(self):
        self.rank = LocalModel(ROOT / "rank")
        self.rank.tokenizer.enable_truncation(max_length=512, strategy="only_second")
        self.li = Interaction(ROOT / "li")
        self.li.tokenizer.enable_truncation(max_length=299)
        self.document = lru_cache(maxsize=256)(self.li.encode)
        self.arm = "original"
        self.anchor = None
        self.events = []

    def __call__(self, services, source_ids, query, top_k=None, query_vector=None):
        with patch.object(search, "select_top", wraps=search.select_top) as select:
            result = search.retrieve(services, source_ids, query, top_k, query_vector)
        (fts, dense), k = select.call_args.args
        original = [p.chunk_id for p in result.passages]
        keep = set(fts[: min(2, k)] + dense[: min(2, k)])
        pool = [i for i, _ in search.rrf([fts, dense])]
        rows = {r["id"]: r for r in services.repo.chunks_for_sources(source_ids)}
        gate = result.above_floor(services.settings.evidence_floor)
        selected = original
        if self.arm == "oracle":
            (target,) = [i for i, r in rows.items() if self.anchor and self.anchor in r["text"]]
            # This positive control bypasses search and the gate, not verification.
            result.passages = [search.Passage.from_row(rows[target])]
            result.best_cosine = 1.0
            selected = [target]
        elif self.arm != "original" and original:
            if self.arm == "colbert":
                # Shorten only the token search inputs, never the evidence strings.
                self.li.tokenizer.enable_truncation(max_length=31)
                try:
                    q = self.li.encode(query, True)
                finally:
                    self.li.tokenizer.enable_truncation(max_length=299)
                scores = {
                    i: float((q @ self.document(r["text"]).T).max(axis=1).sum()) for i, r in rows.items()
                }
                token = sorted(scores, key=lambda i: (-scores[i], i))[:20]
                merged = search.rrf([fts, dense, token])
                pool = sorted(keep) + [i for i, _ in merged if i not in keep][: len(pool) - len(keep)]
            by_position = {(r["source_id"], r["ordinal"]): r for r in rows.values()}
            logits = {}
            for i in pool:
                r = rows[i]
                prev = by_position.get((r["source_id"], r["ordinal"] - 1))
                context = prev["text"] + "\n\n" if prev else ""
                logits[i] = float(self.rank.run(query, context + r["text"]))
            selected = (
                sorted(keep)
                + sorted(set(pool) - keep, key=lambda i: (-logits[i], i))[: len(original) - len(keep)]
            )
            if len(selected) != len(original) or not keep.issubset(selected):
                raise ValueError("Passage budget or protected slots changed")
            ids, mat = services.repo.vectors_for_sources(source_ids, services.settings.model_embedding)
            cosines = {}
            if ids:
                vector = result.query_vector
                norms = np.linalg.norm(mat, axis=1) * (np.linalg.norm(vector) or 1.0)
                norms[norms == 0] = 1.0
                cosines = dict(zip(ids, (mat @ vector) / norms, strict=True))
            fused = dict(search.rrf([fts, dense]))
            result = replace(
                result,
                passages=[
                    search.Passage.from_row(rows[i], float(cosines.get(i, 0)), fused.get(i, 0))
                    for i in selected
                ],
            )
            if result.above_floor(services.settings.evidence_floor) != gate:
                raise ValueError("Original evidence gate changed")
        self.events.append(
            dict(
                gate=gate,
                oracle=self.arm == "oracle",
                pool=len(pool),
                selected=len(selected),
                anchor_in_pool=any(self.anchor in rows[i]["text"] for i in pool) if self.anchor else None,
                anchor_selected=any(self.anchor in rows[i]["text"] for i in selected)
                if self.anchor
                else None,
            )
        )
        return result
