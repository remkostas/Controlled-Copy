# Transcript retrieval, 2027-01-01 (#93)

Runner: `8fbeb1d`, clean tree. Original cases: `e83fd76`. See the [protocol and model revisions](../transcripts/README.md). Local quantized BGE-M3, no paid calls. These runs test D-009 selection and D-034's 0.52 floor, not the hosted embedding service or GPT-6 Luna. No application defaults changed.

## Selection before generation

[Development traces](2027-01-01-transcripts-development.json) and [held-out traces](2027-01-01-transcripts-holdout.json), both on `8fbeb1d`. Each split has equal numbers of covered and unsupported questions. Selected means the exact span reached the shortlist. Both means selected and the search passed the floor. Unsupported through means an unsupported question passed the floor, not that a real model answered it.

| Split and method | Selected | Both | Unsupported through | Index tokens | Mean ms/question |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Development, baseline | 7/8 | 6/8 | 6/8 | 906 | 97 |
| Development, previous | 8/8 | 7/8 | 5/8 | 1698 | 102 |
| Development, pairs | 7/8 | 5/8 | 4/8 | 1764 | 112 |
| Development, speakers | 8/8 | 7/8 | 7/8 | 956 | 101 |
| Development, rerank | 6/8 | 5/8 | 6/8 | 906 | 300 |
| Holdout, baseline | 3/4 | 3/4 | 4/4 | 430 | 116 |
| Holdout, previous | 4/4 | 4/4 | 4/4 | 806 | 104 |

The preceding-section window recovered T2-01A on development and T3-02A on holdout. Both baseline misses ranked below the shortlist despite a high best cosine elsewhere. T1-02A was selected but below the floor in every variant. Pairs lost T1-01A and blocked T2-01A. Reranking missed T1-01A and T2-01A. Speakers matched the selection improvement but passed more unsupported questions than baseline. Only the preceding-section variant was taken forward. Do not tune on the now-seen holdout.

Lowering the floor to 0.48 on the recorded development scores for previous would admit one more covered question but also all eight unsupported questions. Raising it to 0.56 would leave six covered questions with the right evidence and pass three unsupported ones. Neither is a reason to change a global setting.

## Simulation limits

The fake provider quotes the opening sentence rather than answering semantically. It scored zero correct covered answers across these runs. With previous, it gave seven wrong and five unsupported answers and four floor refusals on development. On holdout it gave four wrong and four unsupported answers, no refusals. The baseline gave seven wrong and six unsupported answers and three floor refusals on development, with the same holdout outcomes. Every emitted citation matched the original source slice. This is not a browser replay of these citations or a real answer-quality measurement.

The JSON records include per-question calls, tokens, latency, ranks and misses. Indexing used one forward pass per original passage. MiniLM added 192 calls on development. Timing is indicative only: CPU runs overlapped and include fake generation when the floor passed. The previous window nearly doubled indexing tokens.

## External replay and decision

[External traces](2027-01-01-transcripts-external.json), commit `8fbeb1d`. Used the reported first-words question and target from [#93](https://github.com/remkostas/Controlled-Copy/issues/93). The source was the [NASA technical transcript](https://www.nasa.gov/wp-content/uploads/static/history/alsj/a11/a11transcript_tec.html), not the reporter's PDF. Read the HTML as Latin-1, split at GOSS NET 1 tape/page headers, took sections 365 through 389, split each at double br tags, stripped tags, decoded entities, trimmed and joined nonempty turns with blank lines. This produced 56 passages rather than the issue's 51, so scores are not an exact reproduction.

Neither method placed the target in its first 20 vector or full-text candidates. Both passed the floor on other evidence (baseline 0.522279, previous 0.540695). Both fake answers were wrong. Reranking only this candidate pool cannot recover an absent span.

**Do not ship the window or change the floor.** The short sources have only 12 passages each. They show a shortlist benefit, not recovery from candidate exhaustion. Next, freeze independent long transcripts with more passages than the candidate limit, then test candidate recall before ranking. Do not spend on generation to diagnose missing candidates. Hosted answer quality and generic and governed real-model regressions remain unmeasured.
