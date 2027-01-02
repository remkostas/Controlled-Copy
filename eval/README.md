# Evaluation

Real-model checks, run by hand (never in CI; a few cents per run). The runner drives the app through its HTTP interface, like a visitor.

| Set | Cases | What it checks |
| :--- | :--- | :--- |
| Generic | G-01 to G-06 | The NotebookLM path on a public 48-page PDF (NIST AI 100-1): answers, a refusal, citations, a Briefing |
| Resolution Cards | E-01 to E-17 | Situations on the synthetic Inbound Operations workspace. E-15 to E-17 (codes the way people type them) were added in December 2026 |
| Reworded | H-01 to H-11 | Paraphrases written before their first run, so the card prompt was not tuned to them |

Every check is mechanical, no model judging a model: answer or refusal as expected, every quote found word for word in its source, the expected pages and terms, and for cards the status, the documents used and excluded, and the actions a correct card must give and must not give.

The [transcript fixtures](transcripts/README.md) for #93 are separate from these runs. See the [local retrieval comparison](results/2027-01-01-transcripts-comparison.md), [long-source follow-up](results/2027-01-01-long-transcripts-comparison.md), [context, parent and query comparison](results/2027-01-01-context-comparison.md) and [page boundary comparison](results/2027-01-01-pages-comparison.md).

## Local pilot for #93

Run from the repository root with Python 3.13 and a clean checkout. Use a
separate virtual environment. On macOS or Linux:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-dev.txt
.venv/bin/python -m pip install onnxruntime==1.32.0 tokenizers==0.22.2
PYTHONPATH=src .venv/bin/python eval/run_pilot.py --suite apollo
```

This rehearsal downloads public NIST and NASA inputs plus the two pinned
ranking models into eval/.cache and verifies their hashes. It uses fake
embedding and answer calls, not OpenRouter. A miss in this mode is not a
quality result. Omit --suite to exercise everything without a key.

For the paid comparison, create a dedicated [OpenRouter key](https://openrouter.ai/settings/keys)
with at most **$1 total credit limit, no reset**. Do not use it elsewhere.
The script prompts in your terminal, not in chat. It does not use a key from
.env. Run the following once. This sends public and synthetic evaluation
material, including the demo workspace, to OpenRouter.

```sh
PYTHONPATH=src .venv/bin/python eval/run_pilot.py --live
```

The pilot checks the key limit and remaining credit before inference. It pins
GPT-6 Luna (including retries) and BGE-M3. Per-million price caps in USD are
0.10 prompt, 0.50 completion and 0.01 embedding. A shared ledger reserves each
request before sending, including retries, and keeps the reservation if cost
is unknown. It stops rather than raising the cap. The booked total may exceed
actual charges. Check OpenRouter for the final bill. On errors, check partial
results before restarting: a new run does not resume a previous one.

Each suite runs original search, previous-plus-current MiniLM and the same
scorer with equal-size ColBERT fusion. Retrieval stays inside the app's selected
source sets, including separate governance searches. Keep the original floor,
protected hits and passage count. Only the search inputs are truncated for
local model limits. No production code is changed. The generic Briefing has
no retrieval step and is a repeated control. These are individual runs, not
statistically independent samples or proof of answer quality.

The suites are ferry, loom, apollo, generic, governed and governed_holdout.
Restrict a run with repeated --suite flags. Each question starts fresh. For
ferry, loom and Apollo we supply page strings at PDF extraction, not a real
PDF file. Apollo reuses the 56-passage NASA HTML reconstruction, not the
reported PDF. Its fourth run (oracle) supplies only the known original passage
and bypasses the floor to isolate answer generation. Never pool that control
with retrieval scores. The regular transcript answer checks require keywords
in the statement and the anchor in a verified quote, ignoring its final period.
A correct paraphrase with a shorter quote can fail this strict test.

The printed eval/runs/pilot-... directory contains run.json (provenance),
cases.jsonl (one outcome per case and arm, including search checks and elapsed
seconds with ingestion) and summary.json (completion, costs and pass counts).
Share those three files for review, not the model cache, local settings or
terminal history. The directory is ignored by Git.

## Newest results

2026-12-23, GPT-6 Luna with the default settings:

| Set | Result | Commit | Note |
| :--- | :--- | :--- | :--- |
| Generic | 6 of 6 | `aa2a9ed` | [Result file](results/2026-12-23_134650-openai_gpt-6-luna-generic.md). The only later code change is the status rule for Resolution Cards |
| Resolution Cards | 15 of 17 | `f9f2fa8` | [Result file](results/2026-12-23_154215-openai_gpt-6-luna-governed.md). E-05 (unreadable barcode) and E-14 (tolerance figures) chose "context incomplete" instead of "supported" |
| Reworded | 10 of 11 | `f9f2fa8` | [Result file](results/2026-12-23_154128-openai_gpt-6-luna-holdout.md). H-07 (barcode, draft revision) chose "context incomplete" instead of "supported" |

In all three misses the card held the required actions, and the model also listed a fact that the situation did not raise. That is a more cautious status, and a known weak spot: the same question can get a different card from one run to the next.

An earlier run that day, on `aa2a9ed`, scored [15 of 17](results/2026-12-23_134804-openai_gpt-6-luna-governed.md) and [11 of 11](results/2026-12-23_134737-openai_gpt-6-luna-holdout.md), with other misses: E-01 and E-09. Repeated ten times each, E-01 passed every time and E-09 three times ([repeats](results/2026-12-23-repeats-E-01-E-09.md)). E-09 showed a mistake in the status rule, which `f9f2fa8` corrects (D-059).

A pass means the expected sources, quotes and actions are there, not that a person confirmed every statement, and the sets are small, so the numbers are indicative. Each run writes a file with every case, every check, the commit and a hash of the case file; the October 2026 release (commit `535a152`: 6 of 6, 13 of 14 and 11 of 11) is kept with [commit `6043168`](https://github.com/remkostas/Controlled-Copy/tree/6043168b0d4a7831c496c1119267f1589769d262/eval/results), and the runs made during development are in the Git history.

## Run it

Needs `OPENROUTER_API_KEY` in `.env`. Results go to `eval/results/`; only the published ones are committed.

```
python eval/run_eval.py generic
python eval/run_eval.py governed
python eval/run_eval.py holdout
```

The public document is downloaded from NIST at run time, checked against its SHA-256 (`sources.json`) and not redistributed. `corpus-extra/` holds one evaluation-only document (a prompt-injection note for E-13).
