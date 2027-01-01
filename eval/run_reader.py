"""Offline extractive QA on original selections. See transcripts/reader-probe.md."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from time import perf_counter

import numpy as np

from client import EVAL, provenance
from controlled_copy.answering.verify import EDGE_PUNCTUATION, find_quote
from controlled_copy.retrieval.search import rrf
from run_transcripts import LocalModel, indexed_source, load_source, probe

SOURCES = EVAL / "transcripts"
MATCHED = EVAL / "results/2027-01-01-matched-ranking.json"
ARMS = ("original", "context", "colbert")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def session(folder):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    model = ort.InferenceSession(str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"])
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.no_truncation()
    return model, tokenizer


class Interaction:
    """Answer.AI ColBERT-small-v1 token representations, exact scan."""

    def __init__(self, folder):
        self.model, self.tokenizer = session(folder)
        config = json.loads((folder / "onnx_config.json").read_text())
        self.skip = {self.tokenizer.token_to_id(w) for w in config["skiplist_words"]}

    def encode(self, text, query=False):
        ids = self.tokenizer.encode(text).ids
        ids.insert(1, 1 if query else 2)
        limit = 32 if query else 300
        if len(ids) > limit:
            raise ValueError("Unexpected ColBERT truncation")
        mask = [1] * len(ids)
        if query:
            mask += [0] * (limit - len(ids))
            ids += [103] * (limit - len(ids))
        feed = dict(
            input_ids=np.array([ids]),
            attention_mask=np.array([mask]),
            token_type_ids=np.zeros((1, len(ids)), dtype=np.int64),
        )
        x = self.model.run(None, feed)[0][0]
        if not query:
            x = x[[i not in self.skip for i in ids]]
        return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)


def fresh(path, bge, rank, li):
    manifest, text, starts, chunks = load_source(path)
    vectors = [bge.run(c.text) for c in chunks]
    docs = [li.encode(c.text) for c in chunks]
    with indexed_source(path.stem, text, starts, chunks, vectors) as (services, sid):
        ids = {x["id"]: x["ordinal"] for x in services.repo.chunks_for_sources([sid])}
        for case in manifest["cases"]:
            q = case["question"]
            result, ranks = probe(services, sid, q, bge.run(q))
            ft, vec, pool = [[ids[k] for k in r] for r in ranks]
            original = [ids[p.chunk_id] for p in result.passages]
            keep = set(ft[:2] + vec[:2])
            query = li.encode(q, True)
            scores = [float((query @ doc.T).max(axis=1).sum()) for doc in docs]
            extra = sorted(range(len(docs)), key=lambda i: (-scores[i], i))[:20]
            merged = [i for i, _ in rrf([ft, vec, extra]) if i not in keep]
            cap = sorted(keep) + merged[: len(pool) - len(keep)]
            logits = {
                i: float(rank.run(q, text[chunks[max(0, i - 1)].char_start : chunks[i].char_end]))
                for i in sorted(set(pool + cap))
            }

            arms = {"original": original}
            for name, candidates in [("context", pool), ("colbert", cap)]:
                order = sorted(set(candidates) - keep, key=lambda i: (-logits[i], i))
                arms[name] = sorted(keep) + order[: len(original) - len(keep)]
            assert len(cap) == len(pool) and all(
                keep <= set(a) and len(a) == len(original) for a in arms.values()
            )
            yield dict(
                source=path.stem,
                id=case["case_id"],
                gate=result.above_floor(services.settings.evidence_floor),
                arms=arms,
                fts=ft,
                bge=vec,
                li=extra,
                logits=logits,
            )


def blocks(chunks, selected, tokenizer, question):
    """Pack adjacent originals only. Separators contain no source material."""
    group = []
    for i in sorted(selected):
        if group and (
            i != group[-1] + 1
            or len(tokenizer.encode(question, "\n\n".join(chunks[j].text for j in [*group, i])).ids) > 512
        ):
            yield group
            group = []
        group.append(i)
    if group:
        yield group


def best_span(encoded, start, end, ranges):
    if not np.isfinite(start).all() or not np.isfinite(end).all():
        raise ValueError("Non-finite reader output")
    null = float(start[0] + end[0])
    best = None
    sequences, offsets = encoded.sequence_ids, encoded.offsets
    for ordinal, lo, hi in ranges:
        positions = [i for i, (a, b) in enumerate(offsets) if sequences[i] == 1 and lo <= a < b <= hi]
        for i in positions:
            stop = min(i + 30, positions[-1] + 1)
            j = i + int(np.argmax(end[i:stop]))
            margin = float(start[i] + end[j]) - null
            if best is None or margin > best[0]:
                best = (margin, ordinal, offsets[i][0] - lo, offsets[j][1] - lo)
    return best


def predict(reader, question, chunks, selected):
    model, tokenizer = reader
    best = None
    calls = tokens = 0
    for group in blocks(chunks, selected, tokenizer, question):
        context = ""
        ranges = []
        for i in group:
            if context:
                context += "\n\n"
            ranges.append((i, len(context), len(context) + len(chunks[i].text)))
            context += chunks[i].text
        enc = tokenizer.encode(question, context)
        if len(enc.ids) > 512:
            raise ValueError("Passage too long")
        calls += 1
        tokens += len(enc.ids)
        start, end = model.run(
            ["start_logits", "end_logits"],
            dict(input_ids=np.array([enc.ids]), attention_mask=np.array([enc.attention_mask])),
        )
        candidate = best_span(enc, start[0], end[0], ranges)
        if candidate and (not best or candidate[0] > best[0]):
            best = candidate
    return best, calls, tokens


def normalize(text):
    return " " + " ".join(re.findall(r"\w+", text.casefold())) + " "


def grade(case, text, chunks, prediction):
    if prediction is None:
        return dict(outcome="invalid")
    margin, i, a, b = prediction
    result = dict(margin=round(margin, 5))
    if margin <= 0:
        return dict(result, outcome="reader_refusal")
    chunk = chunks[i]
    passage = chunk.text
    answer = passage[a:b].strip(EDGE_PUNCTUATION)
    if not answer or not 0 <= a < b <= len(passage):
        return dict(result, outcome="invalid")
    a = passage.index(answer, a, b)
    b = a + len(answer)
    left = passage.rfind("\n", 0, a) + 1
    right = passage.find("\n", b)
    quote = passage[left : right if right >= 0 else len(passage)]
    match = find_quote(passage, quote)
    offset = chunk.char_start
    result.update(ordinal=i, span=[offset + a, offset + b])
    if not match or not match.start <= a < b <= match.end or text[offset + a : offset + b] != answer:
        return dict(result, outcome="verification_failure")
    result["citation"] = [offset + match.start, offset + match.end]
    anchor = case.get("quote_must_contain")
    if not anchor:
        return dict(result, outcome="unsupported_answer")
    pos = passage.find(anchor)
    facts = sum(normalize(word) in normalize(answer) for word in case["keywords"])
    correct = pos >= 0 and pos <= a < b <= pos + len(anchor) and facts >= case["min_keywords"]
    return dict(result, outcome="correct" if correct else "wrong")


def evaluate(reader, rows):
    supplement = json.loads((SOURCES / "reader-keywords.json").read_text())
    for row in rows:
        name = row["source"]
        manifest, text, _, chunks = load_source(SOURCES / f"{name}.json")
        assert all(text[c.char_start : c.char_end] == c.text for c in chunks)
        case = next(x for x in manifest["cases"] if x["case_id"] == row["id"])
        anchor = case.get("quote_must_contain")
        if anchor and "keywords" not in case:
            words = supplement[name][row["id"]]
            case.update(keywords=words, min_keywords=len(words))
        for arm, selected in row["arms"].items():
            start = perf_counter()
            calls = tokens = 0
            result = dict(outcome="floor_refusal")
            if row["gate"]:
                prediction, calls, tokens = predict(reader, case["question"], chunks, selected)
                result = grade(case, text, chunks, prediction)
            yield dict(
                source=name,
                id=row["id"],
                arm=arm,
                selected=selected,
                gate=row["gate"],
                covered=bool(anchor),
                hit=any(anchor in chunks[i].text for i in selected) if anchor else None,
                calls=calls,
                tokens=tokens,
                ms=round(1000 * (perf_counter() - start), 2),
                **result,
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["retrieve", "seen", "fresh"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--selections", type=Path)
    args = parser.parse_args()
    root = args.root
    previous = json.loads(MATCHED.read_text())
    names = previous["summary"]["sources"] if args.mode == "seen" else ["ferry", "loom"]
    files = {n: SOURCES / f"{n}.json" for n in names}
    data = dict(
        mode=args.mode,
        code=provenance(MATCHED),
        manifests={n: digest(p) for n, p in files.items()},
        supplement=digest(SOURCES / "reader-keywords.json"),
    )
    if args.mode == "retrieve":
        bge, rank = (LocalModel(root / x) for x in ("bge93", "rank93"))
        assert bge.hashes == previous["models"]["bge"] and rank.hashes == previous["models"]["rank"]
        rank.tokenizer.enable_truncation(max_length=512, strategy="only_second")
        folder = root / "cc93-3"
        li = Interaction(folder)
        data["interaction"] = {
            f: digest(folder / f) for f in ("model.onnx", "tokenizer.json", "onnx_config.json")
        }
        data["rows"] = [row for p in files.values() for row in fresh(p, bge, rank, li)]
    else:
        if args.mode == "seen":
            assert all(previous["manifests"][n] == v for n, v in data["manifests"].items())
            rows = [
                dict(
                    source=x["source"],
                    id=x["id"],
                    gate=x["gate"],
                    arms={k: x["arms"][k]["selected"] for k in ARMS},
                )
                for x in previous["rows"]
                if x["source"] in names
            ]
        else:
            saved = json.loads(args.selections.read_text())
            assert saved["manifests"] == data["manifests"] and saved["mode"] == "retrieve"
            rows = saved["rows"]
            data["selections"] = digest(args.selections)
        folder = root / "reader93"
        data["reader"] = {f: digest(folder / f) for f in ("tokenizer.json", "model.onnx")}
        data["rows"] = list(evaluate(session(folder), rows))
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
