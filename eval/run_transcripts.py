"""Offline single-search probe. See transcripts/README.md for model files and scope."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from contextlib import closing, contextmanager
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np

from client import EVAL, provenance
from controlled_copy.answering.answer import _generate_verified
from controlled_copy.answering.verify import EDGE_PUNCTUATION
from controlled_copy.config import Settings
from controlled_copy.ingestion.chunking import chunk_markdown, chunk_pdf, join_pages
from controlled_copy.limits import Budget
from controlled_copy.providers.fake import FakeProvider
from controlled_copy.retrieval import search
from controlled_copy.services import Services
from controlled_copy.storage.db import CORE_MIGRATIONS, apply_migrations, connect
from controlled_copy.storage.repo import NewSource, Repo

VARIANTS = ("baseline", "previous", "previous_two", "pairs", "speakers", "rerank")


class LocalModel:
    def __init__(self, path: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.version = ort.__version__
        files = [path / "tokenizer.json", path / "model_quantized.onnx"]
        self.hashes = {}
        for file in files:
            with file.open("rb") as stream:
                self.hashes[file.name] = hashlib.file_digest(stream, "sha256").hexdigest()
        self.tokenizer = Tokenizer.from_file(str(files[0]))
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(str(files[1]), options, providers=["CPUExecutionProvider"])
        self.calls = self.tokens = 0

    def run(self, text, pair=None):
        encoded = self.tokenizer.encode(text, pair)
        inputs = {
            "input_ids": encoded.ids,
            "attention_mask": encoded.attention_mask,
            "token_type_ids": encoded.type_ids,
        }
        self.calls += 1
        self.tokens += len(encoded.ids)
        feed = {x.name: np.array([inputs[x.name]], dtype=np.int64) for x in self.session.get_inputs()}
        return self.session.run(None, feed)[0][0, 0]


def embedding_texts(chunks, variant):
    texts = [chunk.text for chunk in chunks]
    if variant in {"previous", "previous_two"}:
        depth = 1 if variant == "previous" else 2
        return ["\n\n".join(texts[max(0, i - depth) : i + 1]) for i in range(len(texts))]
    if variant == "pairs":
        return ["\n\n".join(texts[i : i + 2]) for i in range(0, len(texts), 2) for _ in texts[i : i + 2]]
    if variant == "speakers":
        # Only explicit role declarations in the opening section. Never edit stored passages.
        roles = {}
        for line in texts[0].splitlines():
            body = re.sub(r"^[^:/]+[:/]\s*", "", line) if "(" not in line else line
            for role, code in re.findall(r"([A-Za-z ]+?) (?:on |\()([A-Z][A-Z0-9]*)\b", body):
                roles[code] = role.strip().removeprefix("and ")
            for code, role in re.findall(r"\b([A-Z][A-Z0-9]*) is (?:the )?([a-z ]+)", body):
                roles[code] = role.strip()
        return [
            re.sub(r"^(\w+)(?=\s*[:/])", lambda m: roles.get(m[1], m[1]), text, flags=re.M) for text in texts
        ]
    return texts


def probe(services, source, question, query_vector, ranker=None):
    # Observe the real candidate lists without copying the app's cosine or FTS logic.
    with patch.object(search, "select_top", wraps=search.select_top) as select:
        result = search.retrieve(services, [source], question, query_vector=query_vector)
    rankings, _ = select.call_args.args
    fused = [cid for cid, _ in search.rrf(rankings)]
    if ranker:
        rows = services.repo.chunks_by_ids(fused)
        ordered = sorted(fused, key=lambda cid: ranker.run(question, rows[cid]["text"]), reverse=True)
        # Keep the baseline passage budget and floor. Only the ordering changes.
        result.passages = [search.Passage.from_row(rows[cid]) for cid in ordered[: len(result.passages)]]
    return result, (*rankings, fused)


def selection(result, rankings, target, floor):
    metrics = dict(selected=len(result.passages), above_floor=result.above_floor(floor))
    if target is not None:
        for key, ids in zip(("fts_rank", "vector_rank", "fused_rank"), rankings, strict=True):
            metrics[key] = ids.index(target) + 1 if target in ids else None
        metrics["quote_selected"] = any(p.chunk_id == target for p in result.passages)
    return metrics


def evaluate(services, source, text, case, encoder, ranker, sweep=False):
    start = perf_counter()
    tokens = encoder.tokens
    rank_calls, rank_tokens = (ranker.calls, ranker.tokens) if ranker else (0, 0)
    vector = encoder.run(case["question"])
    result, rankings = probe(services, source, case["question"], vector, ranker)
    elapsed = perf_counter() - start
    above = result.above_floor(services.settings.evidence_floor)
    row = dict(
        case_id=case["case_id"],
        kind=case["kind"],
        group=case["title"],
        best_cosine=round(result.best_cosine, 6),
        retrieval_ms=round(elapsed * 1000, 2),
        embedding_calls=1,
        embedding_tokens=encoder.tokens - tokens,
        reranker_calls=ranker.calls - rank_calls if ranker else 0,
        reranker_tokens=ranker.tokens - rank_tokens if ranker else 0,
        fake_calls=int(above),
        fake_input_tokens=0,
        fake_output_tokens=0,
        outcome="floor_refusal",
    )
    if above:
        _, chat, numbering, verified = _generate_verified(services, case["question"], result)
        row.update(
            fake_input_tokens=chat.input_tokens,
            fake_output_tokens=chat.output_tokens,
            verified_citations=len(numbering.flat),
            removed=verified.removed,
        )
        for citation in numbering.flat:
            if text[citation["start"] : citation["end"]] != citation["quote"]:
                raise ValueError("Citation offset mismatch")
        if not verified.statements:
            row["outcome"] = "verification_refusal"
        elif case["kind"] == "refusal":
            row["outcome"] = "unsupported_answer"
        else:
            said = " ".join(s["text"] for s in verified.statements).lower()
            anchor = case["quote_must_contain"].strip(EDGE_PUNCTUATION)
            hit = any(anchor in c["quote"] for c in numbering.flat)
            enough = sum(k.lower() in said for k in case["keywords"]) >= case["min_keywords"]
            row["outcome"] = "correct" if hit and enough else "wrong_answer"
    row["total_ms"] = round((perf_counter() - start) * 1000, 2)
    target = None
    if sweep or case["kind"] == "answer":
        chunks = services.repo.chunks_for_sources([source])
    if case["kind"] == "answer":
        quote = case["quote_must_contain"]
        if text.count(quote) != 1:
            raise ValueError("Expected one exact target span")
        (target,) = [c["id"] for c in chunks if quote in c["text"]]
    floor = services.settings.evidence_floor
    row.update(selection(result, rankings, target, floor))
    if sweep:
        # Diagnostic searches only. Never send extra passages to the generator.
        row["candidate_sweep"] = {}
        for label, width in (("40", 40), ("all", len(chunks))):
            settings = services.settings.model_copy(update={"retrieval_candidates": width})
            wider = replace(services, settings=settings)
            before = perf_counter()
            hits, lists = probe(wider, source, case["question"], vector)
            elapsed_ms = round((perf_counter() - before) * 1000, 2)
            row["candidate_sweep"][label] = dict(
                **selection(hits, lists, target, floor), search_ms=elapsed_ms
            )
    return row


def load_source(path):
    manifest = json.loads(path.read_text())
    pages = manifest.get("pages")
    if pages:
        text, starts = join_pages(pages)
        chunks = chunk_pdf(text, starts)
    else:
        text = (EVAL / manifest["document"]).read_text()
        starts = None
        chunks = chunk_markdown(text)
    return manifest, text, starts, chunks


@contextmanager
def indexed_source(title, text, starts, chunks, vectors):
    settings = Settings(
        _env_file=None,
        retrieval_top_k=6,
        retrieval_candidates=20,
        evidence_floor=0.52,
        model_embedding="local/bge-m3",
    )
    with closing(connect(":memory:")) as conn:
        apply_migrations(conn, CORE_MIGRATIONS)
        repo = Repo(conn)
        sid = repo.create_session()
        notebook = repo.get_notebook(sid, repo.create_notebook(sid, title))
        services = Services(settings, FakeProvider(), repo, Budget(settings, repo), sid)
        source = repo.insert_source(
            NewSource(
                notebook,
                title,
                "pdf" if starts else "md",
                len(text.encode()),
                text,
                len(starts) if starts else None,
                starts,
                [],
                None,
                "none",
                None,
                chunks,
                vectors,
                settings.model_embedding,
            )
        )
        yield services, source


def run(path, variant, encoder, ranker, sweep=False):
    manifest, text, starts, chunks = load_source(path)
    tokens, calls = encoder.tokens, encoder.calls
    start = perf_counter()
    vectors = [encoder.run(t) for t in embedding_texts(chunks, variant)]
    with indexed_source(path.stem, text, starts, chunks, vectors) as (services, source):
        index = dict(
            tokens=encoder.tokens - tokens,
            calls=encoder.calls - calls,
            ms=round((perf_counter() - start) * 1000, 2),
        )
        rows = [evaluate(services, source, text, case, encoder, ranker, sweep) for case in manifest["cases"]]
        return dict(
            **provenance(path),
            document=manifest["document"],
            split=manifest["split"],
            source_sha256=hashlib.sha256(text.encode()).hexdigest(),
            variant=variant,
            index=index,
            rows=rows,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encoder", type=Path)
    parser.add_argument("--ranker", type=Path)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=["baseline"])
    parser.add_argument(
        "--long", action="store_true", help="Use longer transcripts and replay candidate limits"
    )
    split = parser.add_mutually_exclusive_group()
    split.add_argument("--holdout", action="store_true")
    split.add_argument("--external", type=Path, help="Local manifest with extracted pages")
    args = parser.parse_args()
    if "rerank" in args.variants and not args.ranker:
        parser.error("rerank needs --ranker")
    if args.long and "rerank" in args.variants:
        parser.error("Candidate sweeps compare hybrid search without reranking")
    encoder = LocalModel(args.encoder)
    ranker = LocalModel(args.ranker) if args.ranker else None
    names = ["survey"] if args.holdout else ["harbour", "rehearsal"]
    if args.long:
        names = ["museum"] if args.holdout else ["rail", "greenhouse"]
    paths = [args.external] if args.external else [EVAL / "transcripts" / f"{name}.json" for name in names]
    runs = [
        run(path, variant, encoder, ranker if variant == "rerank" else None, args.long)
        for variant in args.variants
        for path in paths
    ]
    print(
        json.dumps(
            dict(
                onnxruntime=encoder.version,
                encoder=encoder.hashes,
                ranker=ranker.hashes if ranker else None,
                floor=0.52,
                candidates=20,
                top_k=6,
                generator="fake",
                runs=runs,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
