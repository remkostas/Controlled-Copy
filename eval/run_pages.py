"""Offline comparison of search units. Only original passages count as evidence."""

import argparse
import json
from contextlib import ExitStack
from dataclasses import replace
from itertools import pairwise, zip_longest
from pathlib import Path
from time import perf_counter

from client import EVAL, provenance
from controlled_copy.ingestion.chunking import _paragraph_spans
from run_transcripts import LocalModel, indexed_source, load_source, probe

ARMS = ("pair", "turn", "blend")


def windows(text, chunks, arm):
    ordinal = 0
    for i, chunk in enumerate(chunks):
        members = (i,)
        spans = [(chunk.char_start, chunk.char_end)]
        if arm == "pair" and len(chunks) > 1:
            if i + 1 == len(chunks):
                break
            members = (i, i + 1)
            spans = [(chunk.char_start, chunks[i + 1].char_end)]
        if arm == "turn":
            turns = _paragraph_spans(text, chunk.char_start, chunk.char_end)
            if len(turns) > 1:
                spans = [(a, d) for (a, _), (_, d) in pairwise(turns)]
        for start, end in spans:
            yield (
                replace(chunk, ordinal=ordinal, char_start=start, char_end=end, text=text[start:end]),
                members,
            )
            ordinal += 1


def expand(ids, mapping):
    return list(dict.fromkeys(i for uid in ids for i in mapping[uid]))


def blend(original, pairs):
    merged = (i for row in zip_longest(original, pairs) for i in row if i is not None)
    return list(dict.fromkeys(merged))[: len(original)]


def run(path, encoder, challengers):
    manifest, text, starts, chunks = load_source(path)
    if not starts or any(c.text != text[c.char_start : c.char_end] for c in chunks):
        raise ValueError("Expected original page slices")
    indexes, costs, rows = {}, {}, []
    with ExitStack() as stack:
        for arm in ["baseline", *challengers]:
            key = "pair" if arm == "blend" else arm
            if key in indexes:
                continue
            start, tokens = perf_counter(), encoder.tokens
            units, groups = zip(*windows(text, chunks, key), strict=True)
            vectors = [encoder.run(u.text) for u in units]
            services, source = stack.enter_context(
                indexed_source(path.stem, text, starts, list(units), vectors)
            )
            stored = services.repo.chunks_for_sources([source])
            indexes[key] = services, source, {r["id"]: groups[r["ordinal"]] for r in stored}
            costs[key] = dict(
                calls=len(units), tokens=encoder.tokens - tokens, seconds=round(perf_counter() - start, 3)
            )
        query_tokens = encoder.tokens
        for case in manifest["cases"]:
            quote = case.get("quote_must_contain")
            targets = {i for i, c in enumerate(chunks) if quote and quote in c.text}
            if case["kind"] != "unsupported" and not targets:
                raise ValueError(case["case_id"])
            question = case["question"]
            vector = encoder.run(question)
            searches = {}
            for key, (services, source, mapping) in indexes.items():
                start = perf_counter()
                result, rankings = probe(services, source, question, vector)
                hits = expand([p.chunk_id for p in result.passages], mapping)
                elapsed = round(1000 * (perf_counter() - start), 3)
                ranks = [
                    next((n for n, i in enumerate(expand(ids, mapping), 1) if i in targets), None)
                    for ids in rankings
                ]
                searches[key] = hits, result.above_floor(services.settings.evidence_floor), ranks, elapsed
            original, gate, _, _ = searches["baseline"]
            for arm in ["baseline", *challengers]:
                key = "pair" if arm == "blend" else arm
                hits, native, ranks, elapsed = searches[key]
                selected = blend(original, hits) if arm == "blend" else hits[: len(original)]
                rows.append(
                    dict(
                        case_id=case["case_id"],
                        kind=case["kind"],
                        arm=arm,
                        index=key,
                        gate=gate,
                        index_gate=native,
                        index_ms=elapsed,
                        index_ranks=ranks,
                        ordinals=selected,
                        chars=sum(len(chunks[i].text) for i in selected),
                        quote_selected=bool(targets.intersection(selected)) if quote else None,
                    )
                )
    return dict(
        provenance=provenance(path),
        source=path.stem,
        passages=len(chunks),
        indexes=costs,
        query_tokens=encoder.tokens - query_tokens,
        rows=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encoder", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--holdout", action="store_true")
    group.add_argument("--external", type=Path)
    parser.add_argument("--challenger", choices=ARMS)
    args = parser.parse_args()
    if bool(args.holdout or args.external) != bool(args.challenger):
        parser.error("Choose one challenger for holdout or external only")
    paths = [EVAL / "transcripts" / f"{name}.json" for name in ("bakery", "rescue")]
    if args.challenger:
        paths = [args.external or EVAL / "transcripts/printing.json"]
    encoder = LocalModel(args.encoder)
    arms = [args.challenger] if args.challenger else ARMS
    print(
        json.dumps(
            dict(
                weights=encoder.hashes, ort=encoder.version, runs=[run(path, encoder, arms) for path in paths]
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
