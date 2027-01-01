"""Frozen retrieval-only comparisons. See transcripts/decision-probe.md."""

import json
import sys
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright

from client import provenance
from controlled_copy.answering.verify import EDGE_PUNCTUATION, find_quote
from controlled_copy.web.render import make_environment
from controlled_copy.web.segments import build_segments
from run_transcripts import LocalModel, indexed_source, load_source, probe


def measure(model, costs, name, fn):
    start, calls, tokens = perf_counter(), model.calls, model.tokens
    out = fn()
    costs[name] = dict(
        calls=model.calls - calls, tokens=model.tokens - tokens, ms=round(1000 * (perf_counter() - start), 3)
    )
    return out


def check_viewer(page, text, starts, chunk, quote):
    match = find_quote(chunk.text, quote)
    if match is None:
        return False
    offsets = (chunk.char_start + match.start, chunk.char_start + match.end)
    expected = text[slice(*offsets)]
    assert expected == quote.strip(EDGE_PUNCTUATION)
    segments = build_segments(text, offsets, starts)
    html = (
        make_environment()
        .get_template("partials/viewer.html")
        .render(
            s=dict(title="Probe", meta=None, kind_label="PDF", size_label="", created_label=""),
            focus_label="Target",
            segments=segments,
        )
    )
    page.set_content(html)
    mark = page.locator("mark#cited")
    assert mark.is_visible() and mark.text_content() == expected
    return True


def evaluate(case, encoder, ranker, services, source, ids, chunks, text, starts, page):
    q = case["question"]
    timing = {}

    def search():
        return probe(services, source, q, encoder.run(q))

    result, ranks = measure(encoder, timing, "retrieve", search)
    original = [ids[p.chunk_id] for p in result.passages]
    gate = result.above_floor(services.settings.evidence_floor)
    ft, vec, pool = [[ids[k] for k in ranking] for ranking in ranks]
    reserved = set(ft[:2] + vec[:2])
    assert reserved.issubset(original)

    def rescue():
        return max(float(ranker.run(q, chunks[i].text)) for i in original)

    score = None if gate else measure(ranker, timing, "rescue", rescue)

    def score_indices(indices):
        return {
            i: float(ranker.run(q, text[chunks[max(0, i - 1)].char_start : chunks[i].char_end]))
            for i in indices
        }

    scores = measure(ranker, timing, "pool", lambda: score_indices(pool))

    def select():
        order = sorted(scores, key=lambda i: (-scores[i], i))
        free = [i for i in order if i not in reserved][: len(original) - len(reserved)]
        return [i for i in order if i in reserved or i in free]

    same = select()
    rest = [i for i in range(len(chunks)) if i not in scores]
    scores.update(measure(ranker, timing, "extra", lambda: score_indices(rest)))
    selections = dict(original=original, same=same, all=select())
    quote = case.get("quote_must_contain")
    span = None
    target = None
    if quote:
        assert text.count(quote) == 1
        start = text.index(quote)
        span = [start, start + len(quote)]
        (target,) = [i for i, c in enumerate(chunks) if c.char_start <= start and span[1] <= c.char_end]
        c = chunks[target]
        assert c.text[start - c.char_start : span[1] - c.char_start] == quote
    return dict(
        case_id=case["case_id"],
        kind=case["kind"],
        gate=gate,
        best=float(result.best_cosine),
        anchor_verified_and_marked=check_viewer(page, text, starts, chunks[target], quote) if quote else None,
        semantic_rank=sorted(scores, key=lambda i: (-scores[i], i)).index(target) + 1 if quote else None,
        rescue_logit=score,
        alternative_gate=gate or score >= 0,
        span=span,
        target=target,
        pool_size=len(pool),
        ranks=[r.index(target) + 1 if target in r else None for r in (ft, vec, pool)],
        ordinals=selections,
        hits={k: target in v if quote else None for k, v in selections.items()},
        cost=timing,
    )


def run(path, encoder, ranker, page):
    manifest, text, starts, chunks = load_source(path)
    info = provenance(path)
    if info["dirty"] or any(c.text != text[c.char_start : c.char_end] for c in chunks):
        raise ValueError("Expected clean checkout and original slices")
    rows = []
    costs = {}
    vectors = measure(encoder, costs, "index", lambda: [encoder.run(c.text) for c in chunks])
    with indexed_source(path.stem, text, starts, chunks, vectors) as (services, source):
        stored = services.repo.chunks_for_sources([source])
        ids = {r["id"]: r["ordinal"] for r in stored}
        for case in manifest["cases"]:
            rows.append(evaluate(case, encoder, ranker, services, source, ids, chunks, text, starts, page))
    return dict(source=path.stem, provenance=info, passages=len(chunks), cost=costs, rows=rows)


if __name__ == "__main__":
    encoder, ranker = [LocalModel(Path(p)) for p in sys.argv[1:3]]
    ranker.tokenizer.enable_truncation(max_length=512, strategy="only_second")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        runs = [run(Path(p), encoder, ranker, page) for p in sys.argv[3:]]
        browser.close()
    print(
        json.dumps(
            dict(
                encoder=encoder.hashes,
                ranker=ranker.hashes,
                ort=encoder.version,
                runs=runs,
            ),
            indent=2,
        )
    )
