"""Pinned public inputs for the local #93 pilot. Nothing here needs a key."""

import html
import json
import re
import shutil
import urllib.request
from pathlib import Path

from client import CACHE, EVAL, fetch_document
from controlled_copy.ingestion.chunking import chunk_pdf, join_pages
from run_reader import MATCHED, digest

ROOT = CACHE / "pilot93"
NASA = "https://www.nasa.gov/wp-content/uploads/static/history/alsj/a11/a11transcript_tec.html"
NASA_SHA = "daf141a2c9030b0ca1e8748962af7a4cbfe227ed324f5c5ca085f063db271b3a"
RANK = "Xenova/ms-marco-MiniLM-L-6-v2/resolve/a09144355adeed5f58c8ed011d209bf8ee5a1fec/"
LI = "answerdotai/answerai-colbert-small-v1/resolve/934fa8bb4ce2284f4c2baa232d81aca4d076fa5e/"


def download(url: str, dest: Path, sha: str):
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".partial")
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (evaluation)"})
        with urllib.request.urlopen(request, timeout=120) as response, tmp.open("wb") as out:
            shutil.copyfileobj(response, out)
        if digest(tmp) != sha:
            raise ValueError(f"Unexpected download hash: {dest.name}")
        tmp.replace(dest)
    if digest(dest) != sha:
        raise ValueError(f"Unexpected local hash: {dest.name}")


def reconstruct(data):
    parts = re.split(r"\(GOSS NET 1\) Tape [^\n]*?Page (\d+)\s*\n", data.decode("latin-1"))
    sections = dict(zip(parts[1::2], parts[2::2], strict=True))
    pages = []
    for number in range(365, 390):
        turns = sections[str(number)].split("<br><br>")
        cleaned = [html.unescape(re.sub("<[^>]*>", "", turn)).strip() for turn in turns]
        pages.append("\n\n".join(filter(None, cleaned)))
    case = dict(
        case_id="replay",
        title="Reported question",
        kind="answer",
        question="What were Armstrong's first words on the Moon?",
        quote_must_contain="THAT'S ONE SMALL STEP FOR (A) MAN, ONE GIANT LEAP FOR MANKIND.",
        keywords=["small step", "giant leap"],
        min_keywords=2,
    )
    if (
        len(chunk_pdf(*join_pages(pages))) != 56
        or sum(case["quote_must_contain"] in page for page in pages) != 1
    ):
        raise ValueError("NASA source no longer matches the diagnostic")
    return dict(
        document="NASA technical transcript sections 365-389", split="external", pages=pages, cases=[case]
    )


def prepare():
    previous = json.loads(MATCHED.read_text())
    pinned = json.loads((EVAL / "results/2027-01-01-reader-selection.json").read_text())
    for folder, base, hashes in [
        ("rank", RANK, previous["models"]["rank"]),
        ("li", LI, pinned["interaction"]),
    ]:
        for name, sha in hashes.items():
            remote = "onnx/" + name if name == "model_quantized.onnx" else name
            download("https://huggingface.co/" + base + remote, ROOT / folder / name, sha)
    download(NASA, ROOT / "nasa.html", NASA_SHA)
    nasa = reconstruct((ROOT / "nasa.html").read_bytes())
    fetch_document("nist-ai-rmf")
    return nasa
