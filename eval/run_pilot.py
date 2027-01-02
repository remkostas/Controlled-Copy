"""Three-way local #93 comparison. Fake provider unless --live is explicit."""

import argparse
import getpass
import hashlib
import http.client
import json
import math
import sys
import threading
from contextlib import ExitStack
from datetime import UTC, datetime
from time import perf_counter
from unittest.mock import patch

from pydantic import SecretStr

from client import EVAL, ROOT, AppClient, eval_settings, fetch_document, provenance
from controlled_copy.answering import answer
from controlled_copy.governance import card
from controlled_copy.ingestion import pipeline
from controlled_copy.limits import worst_case_usd
from controlled_copy.providers.openrouter import OpenRouterProvider
from pilot_assets import prepare
from pilot_search import PilotSearch
from run_eval import check_answer, check_briefing, check_card
from run_reader import ARMS, MATCHED, SOURCES, digest

LUNA = "openai/gpt-6-luna"
BGE = "baai/bge-m3"
BASE = "https://openrouter.ai/api/v1"
SUITES = ("ferry", "loom", "apollo", "generic", "governed", "governed_holdout")


def allowance(data):
    limit = data.get("limit")
    remaining = data.get("limit_remaining")
    if (
        data.get("limit_reset", "missing") is not None
        or not all(type(v) in (int, float) and 0 < v <= 1 for v in (limit, remaining))
        or remaining > limit
    ):
        raise ValueError(
            "Use a dedicated non-resetting OpenRouter key capped at $1 or less, with credit remaining."
        )
    return remaining


def authorize():
    if not sys.stdin.isatty():
        raise ValueError("Use an interactive terminal for the live run")
    key = SecretStr(getpass.getpass("Dedicated OpenRouter key ($1 maximum, no reset): ").strip())
    conn = http.client.HTTPSConnection("openrouter.ai", timeout=15)
    try:
        conn.request("GET", "/api/v1/key", headers={"Authorization": "Bearer " + key.get_secret_value()})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Could not verify key limit. No generation started.")
        return key, allowance(json.load(response)["data"])
    finally:
        conn.close()


class Ledger:
    """One ceiling across suites, even on retries, missing usage and UTC rollover."""

    def __init__(self, cap):
        self.cap = cap
        self.booked = 0.0
        self.calls = []
        self.lock = threading.Lock()
        self.stopped = False

    def send(self, send, path, create, request, timeout):
        chat = path == "/chat/completions"
        if (not chat and path != "/embeddings") or request["model"] != (LUNA if chat else BGE):
            raise ValueError("Unexpected paid route")
        prices = request["extra_body"]["provider"]["max_price"]
        if prices != ({"prompt": 0.1, "completion": 0.5} if chat else {"prompt": 0.01}):
            raise ValueError("Unexpected price caps")
        reserve = worst_case_usd(
            len(json.dumps(request).encode()),
            prices["prompt"],
            request["max_tokens"] if chat else 0,
            prices.get("completion", 0),
        )
        with self.lock:
            if self.stopped or self.booked + reserve > self.cap:
                self.stopped = True
                raise RuntimeError("Pilot budget reached, no more requests")
            self.booked += reserve
            record = dict(model=request["model"], reserve=reserve, cost=None)
            self.calls.append(record)
        result = send(path, create, request, timeout)
        usage = result.get("usage") or {}
        cost = usage.get("cost")
        with self.lock:
            record.update(prompt=usage.get("prompt_tokens"), completion=usage.get("completion_tokens"))
            if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0:
                self.booked += cost - reserve
                record["cost"] = cost
                if cost > reserve:
                    self.stopped = True
                    raise RuntimeError("Provider charge exceeded reservation")
        return result


def cases(nasa, suites):
    for suite in suites:
        if suite == "apollo":
            spec = nasa
        else:
            path = SOURCES / f"{suite}.json" if suite in ("ferry", "loom") else EVAL / f"cases_{suite}.json"
            spec = json.loads(path.read_text())
        for case in spec["cases"]:
            yield suite, spec, case


def run_case(app, suite, spec, case):
    if suite.startswith("governed"):
        notebook, ids = app.reset_workspace()
        if case["notebook"] == "demo-plus-injection":
            extra = ROOT / spec["extra"]
            ids.append(app.upload(notebook, extra.name, extra.read_bytes()))
        status, body = app.card(notebook, case["situation"], ids, spec["default_context"])
        return check_card(case, status, body, app, {})
    notebook = app.new_notebook("Pilot")
    try:
        if suite == "generic":
            source = app.upload(notebook, *fetch_document(spec["document"]))
        else:
            # Substitute only PDF parsing, then use real ingestion, search, prompting and verification.
            with patch.object(pipeline, "extract_pdf", return_value=spec["pages"]):
                source = app.upload(notebook, suite + ".pdf", b"%PDF-1.4\n%%EOF")
            case = {
                **case,
                "expected_pages": [],
                "kind": "answer" if case.get("quote_must_contain") else "refusal",
            }
            if case["kind"] == "answer":
                case["quote_must_contain"] = case["quote_must_contain"].rstrip(".")
        if case["kind"] == "briefing":
            status, body = app.studio(notebook, "briefing", [source])
            return check_briefing(case, status, body, app, {})
        status, body = app.ask(notebook, case["question"], [source])
        return check_answer(case, status, body, app, {})
    finally:
        app.delete_notebook(notebook)


def pilot(live, suites):
    nasa = prepare()
    if (
        hashlib.sha256(json.dumps(nasa).encode()).hexdigest()
        != json.loads(MATCHED.read_text())["manifests"]["apollo93"]
    ):
        raise ValueError("NASA reconstruction changed")
    search = PilotSearch()
    key, cap = authorize() if live else (None, 1)
    ledger = Ledger(cap)
    settings = eval_settings(
        model_provider="openrouter" if live else "fake",
        openrouter_api_key=key,
        openrouter_base_url=BASE,
        model_generation=LUNA,
        model_generation_fallback=LUNA,
        model_embedding=BGE,
        feature_governance=True,
        feature_model_picker=False,
        max_usd_per_day=cap,
        max_price_prompt_per_million=0.1,
        max_price_completion_per_million=0.5,
        max_price_embedding_per_million=0.01,
        retrieval_candidates=20,
        retrieval_top_k=6,
        evidence_floor=0.52,
    )
    folder = EVAL / "runs" / ("pilot-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ"))
    folder.mkdir(parents=True)
    print("Local results:", folder, flush=True)
    header = dict(
        live=live,
        cap=cap,
        suites=suites,
        code=provenance(EVAL / "run_pilot.py"),
        manifests={
            p.name: digest(p)
            for p in [*EVAL.glob("cases_*.json"), SOURCES / "ferry.json", SOURCES / "loom.json"]
        },
    )
    (folder / "run.json").write_text(json.dumps(header, indent=2))
    summary = {}
    complete = False
    original_send = OpenRouterProvider._send

    def guarded(provider, *args):
        if not live:
            raise RuntimeError("Paid inference disabled")
        return ledger.send(original_send.__get__(provider), *args)

    try:
        with ExitStack() as stack:
            stack.enter_context(patch.object(OpenRouterProvider, "_send", guarded))
            stack.enter_context(patch.object(answer, "retrieve", search))
            stack.enter_context(patch.object(card, "retrieve", search))
            app = AppClient(settings)
            stack.callback(app.close)
            output = stack.enter_context((folder / "cases.jsonl").open("x"))
            for suite, spec, case in cases(nasa, suites):
                for arm in (*ARMS, "oracle") if suite == "apollo" else ARMS:
                    search.arm = arm
                    search.anchor = (
                        case.get("quote_must_contain") if suite in ("ferry", "loom", "apollo") else None
                    )
                    search.events = []
                    start = perf_counter()
                    before = len(ledger.calls)
                    result = run_case(app, suite, spec, case)
                    passed = not result["reasons"]
                    row = dict(
                        suite=suite,
                        case=case["case_id"],
                        arm=arm,
                        searches=search.events,
                        seconds=round(perf_counter() - start, 3),
                        passed=passed,
                        kind=result["kind"],
                        checks_failed=len(result["reasons"]),
                        citations=result.get("citations", 0),
                        removed=result.get("removed", 0),
                        model=result.get("model"),
                        keyword_hits=result.get("keywords_found"),
                        anchor_miss=any(
                            reason.startswith("no quote contains") for reason in result["reasons"]
                        ),
                        bad_offsets=sum(
                            "does not match the source text" in reason for reason in result["reasons"]
                        ),
                        provider_calls=ledger.calls[before:],
                        expected=case.get("kind"),
                    )
                    output.write(json.dumps(row) + "\n")
                    output.flush()
                    counter = summary.setdefault(suite + ":" + arm, dict(passed=0, total=0))
                    counter["total"] += 1
                    counter["passed"] += int(passed)
                    if suite in ("ferry", "loom"):
                        if case["kind"] == "unsupported":
                            metric = (
                                "unsupported_answer"
                                if result["kind"] == "answer"
                                else "unsupported_" + result["kind"]
                            )
                        else:
                            metric = "correct" if passed else "covered_" + result["kind"] + "_miss"
                        counter[metric] = counter.get(metric, 0) + 1
                    print(
                        suite,
                        case["case_id"],
                        arm,
                        result["kind"],
                        "pass" if passed else "miss",
                        f"booked ${ledger.booked:.5f}",
                        flush=True,
                    )
                    if ledger.stopped or result["kind"].startswith("error"):
                        raise RuntimeError(
                            "Pilot stopped: budget or application error. Inspect partial results before retrying."
                        )
            complete = True
    finally:
        report = dict(live=live, complete=complete, booked=ledger.booked, calls=ledger.calls, summary=summary)
        (folder / "summary.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(summary, indent=2))
    print("Finished.", "Paid pilot." if live else "Fake provider. Do not interpret scores as model quality.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", action="store_true", help="Use a dedicated capped key supplied at the terminal prompt"
    )
    parser.add_argument("--suite", choices=SUITES, action="append", help="Restrict to one or more suites")
    args = parser.parse_args()
    pilot(args.live, list(dict.fromkeys(args.suite or SUITES)))
