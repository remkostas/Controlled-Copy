# Two independent tests for [#93](https://github.com/remkostas/Controlled-Copy/issues/93)

Keep D-009 and D-034 unchanged. Test contextual reranking next. Do not treat a relevance score as proof that a question is answerable.

## Provenance and scope

[Decision rules](../transcripts/decision-probe.md) and two new source holdouts committed at `26ceacd` before first use. Both traces below ran at clean `617906b` with the [local models](../transcripts/README.md), no reader or paid provider. The new fixtures are synthetic short turns on separate pages. They vary context distance, not real PDF extraction. All these cases are now seen. No choice or tuning on Apollo. The older page development set was run separately after the new sources did not exercise the fallback. It is not independent confirmation.

Use the isolated environment in the README with Playwright Chromium installed. Use the actual NASA manifest only if its hash matches. Omit the last argument to reproduce only the fresh tests. Run each command from the repo root, redirecting stdout to the linked file. On this machine set PLAYWRIGHT_NODEJS_PATH to the system Node executable.

```sh
PYTHONPATH=src python eval/run_decision_probe.py /tmp/bge93 /tmp/rank93 eval/transcripts/orchard.json eval/transcripts/observatory.json /tmp/apollo93.json
PYTHONPATH=src python eval/run_decision_probe.py /tmp/bge93 /tmp/rank93 eval/transcripts/bakery.json eval/transcripts/rescue.json
```

## Results before answering

Each row has six covered and six unsupported questions. Pool is the union of the first 20 lexical and 20 vector candidates. Cells with a slash show selected anchors / selected anchors with gate open, **not fractions**. Gate only uses the original shortlist. Both ranking tests keep the original gate (0.52 or exact identifier), original passage count and first two protected hits per search. All other slots are filled by raw MiniLM score on previous plus current text, returning only current originals. All scores use at most 512 tokens, truncating the passage side. Exhaustive scoring removes pool misses, not ranking errors.

| Trace at `617906b` | Pool hits | Original | Gate only | Same pool reranked | Exhaustive reranked | Unsupported open, original to fallback |
|---|---:|---:|---:|---:|---:|---:|
| [Orchard](2027-01-01-decision-probe.json) | 6 | 3 / 3 | 3 / 3 | 5 / 5 | 5 / 5 | 6 to 6 |
| [Observatory](2027-01-01-decision-probe.json) | 6 | 4 / 4 | 4 / 4 | 6 / 6 | 6 / 6 | 6 to 6 |
| [Bakery, development](2027-01-01-decision-probe-development.json) | 5 | 3 / 2 | 3 / 2 | 5 / 2 | 6 / 3 | 0 to 0 |
| [Rescue, development](2027-01-01-decision-probe-development.json) | 6 | 4 / 2 | 4 / 3 | 6 / 3 | 6 / 3 | 0 to 0 |

**Gate.** Only on blocked questions, accept if the maximum MiniLM logit on selected originals is nonnegative. It never ran on the new holdouts. It opened only rescue A5, a literal control, on development. Bakery A5 stayed blocked. No unsupported development question opened, but even zero in twelve leaves a one-sided 95% binomial upper limit near 22% assuming independent trials. Questions clustered by source do not justify that independence. No holdout evidence for the fallback. The baseline already opens for every unsupported short-turn question. An additive fallback cannot correct this.

**Ranking.** Same-pool scoring gained orchard0A, orchard1A, observatory1A and observatory3A. Among the eight fresh cross-turn targets absent from the lexical list it went from three to seven selections. All four literal controls stayed selected. Orchard2A ranked 13th semantically even in the full scan. An intervening turn separates question and answer. No fresh candidate miss, so no evidence here of better candidate recall. On development the same-pool gains were bakery A0 and A2 and rescue A0 and A3. Only rescue A3 cleared the gate. Bakery A3 was absent from the pool but ranked first exhaustively. No lost targets. The contextual input can identify a reply by the preceding question even if the reply alone is ambiguous. Selection of the anchor is not selection of sufficient context. This tests a bundle, not a causal estimate of the value of context versus plain reranking.

**Diagnostic only.** [Replay](2027-01-01-decision-probe.json), `617906b`: same manifest ae93bf7e9f9f20ed and 56 passages as [round four](2027-01-01-pages-comparison.md), not the 51 in #93. The issue describes those 51 as an earlier NASA text reconstruction, not confirmed reporter PDF bytes. No matching PDF or original extraction found in checkout, available Git history, local research files or linked issue material checked (#67, #89, #93). Request the exact file or ordered extracted pages, page range, extractor version and hashes before claiming reproduction. Baseline best cosine 0.522279, target absent from both lists. Even scoring all passages puts it 39th by contextual logit before slot protection. No selection. This is different from the earlier pair-expanded fused position 25. Neither a gate change nor merely adding the missing candidate solves this replay.

**Verification and costs.** In both `617906b` traces every covered anchor, even a miss, passed source-slice, find_quote and Chromium checks on the actual viewer template and segment builder at known offsets, allowing verifier edge punctuation. This is an oracle check of highlight fidelity, not a generated citation, click-through or answer evaluation. No answers, refusals or unsupported answers were measured. CPU totals exclude model startup, final sorting and viewer checks. No extra indexing. Per-query timings are arithmetic means for each trace, not production predictions.

| Trace at `617906b` | Baseline embedding and search | Added same-pool calls / tokens / mean ms | Extra exhaustive mean ms | Fallback only, calls / tokens / mean ms per blocked query |
|---|---:|---:|---:|---:|
| [Fresh, 24 questions](2027-01-01-decision-probe.json) | 88 ms | 480 / 18,686 / 250 | 90 | not exercised |
| [Development, 24 questions](2027-01-01-decision-probe-development.json) | 86 ms | 490 / 141,201 / 1,571 | 578 | 110 / 16,621 / 248 over 18 blocked |
| [HTML diagnostic](2027-01-01-decision-probe.json) | 105 ms | 28 / 10,625 / 3,447 | 3,227 | not exercised |

## Why these choices

- [Round one](2027-01-01-transcripts-comparison.md), `8fbeb1d`: plain MiniLM reranking without protected slots lost evidence. [Long](2027-01-01-long-transcripts-comparison.md), `59baf4d`: more candidates did not mean better final selection. [Context](2027-01-01-context-comparison.md), `3c241aa`: improved selection did not give the small reader correct holdout answers. [Pages](2027-01-01-pages-comparison.md), `9f47f9e`, reported at `449f469`: blend improved printing from 4/6 to 6/6 selected but both gave 1/6 gated. The issue's scores.jsonl at `eb8f6a4` reports that lowering 0.52 to 0.48 added no held-out covered passes and two unsupported passes.
- [Selective QA under domain shift](https://aclanthology.org/2020.acl-main.503/) motivates predicting reader errors across domains instead of trusting raw confidence. [SQuAD 2.0](https://aclanthology.org/P18-2124/) motivates answer-like negatives. Test a local no-answer reader in shadow on the same selected originals, comparing span versus null with supporting context. Fit and calibrate separately by source split, not by turn. Keep the existing floor outside the experiment. Freeze a safety constraint before testing: no additional unsupported answers or lost correct controls, more verified correct answers, and report uncertainty by source. [Conformal risk control](https://arxiv.org/abs/2208.02814) needs appropriate sampling and monotone loss assumptions, not established here.
- [DPR](https://aclanthology.org/2020.emnlp-main.550/) and [BERT reranking](https://arxiv.org/abs/1901.04085) address different stages. First compare original versus contextual MiniLM on identical candidates and protected slots. Batch scoring and measure tail latency. Separately test a candidate union with [late chunking](https://arxiv.org/abs/2409.04701) using a compatible token-level encoder or [ColBERT](https://arxiv.org/abs/2004.12832) with extra index storage. Compare recall at equal budgets and downstream selection with a fixed scorer. Do not substitute pooled BGE scores for token-level representations or transfer the floor to a new score distribution. Keep original offsets, never cite the search representation.

## Before any paid work

Freeze new longer, independently sourced transcripts, blocked positives, hard negatives and a separate calibration partition. Test complete context and output status, verified quotes, required facts, wrong and unsupported answers, invalid output and refusals separately. Include paired generic, governed and reworded suites from [eval](../README.md). Local app gates are not evidence of challenger parity on those suites.

Planning only, no approval or provider inference. [OpenRouter models](https://openrouter.ai/api/v1/models) and [embedding rates](https://openrouter.ai/api/v1/embeddings/models) checked 2027-01-01: Luna $0.10 input and $0.50 output, BGE-M3 $0.01 per million tokens. Illustrative pilot: 40 new questions plus 34 regression cases, two arms, one generation each at 8,000 input and 1,000 output tokens, plus 1 million embedding tokens. Estimated $0.2024 before retries or extra calls. Recheck rates and request explicit approval for a $1 hard stop first. A pilot cannot certify rare-event safety.
