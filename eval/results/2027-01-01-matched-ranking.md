# Matched retrieval comparison for #93

Keep D-009 and D-034. Contextual reranking is the first challenger to test
with a reader. ColBERT adds three gated hits to that arm, but does not restore
cave C3-04A, a gated hit lost by contextual scoring relative to production logic.

[Trace and paired differences](2027-01-01-matched-ranking.json), clean code
3ac8924c07a8a8e22d5c660177cfa3c54677cf5e. All 11 previously seen synthetic
sources longer than 20 passages in the ColBERT probe, 72 covered and 72
unsupported questions. No new holdout, provider calls or generation. No
conclusion about answer quality or safety. Apollo is separate.

| Method | In pool | Selected | Selected and open | Reranker input tokens across both classes |
| --- | ---: | ---: | ---: | ---: |
| Original local BGE-M3 + FTS | 65 | 41 | 35 | 0 |
| Plain MiniLM | 65 | 47 | 42 | 218580 |
| Context MiniLM | 65 | 60 | 49 | 389532 |
| Context + dense first | 65 | 60 | 49 | 389769 |
| Context + promoted dense tail | 58 | 51 | 42 | 390821 |
| Context + Jina early | 66 | 60 | 49 | 389057 |
| Context + Jina late | 70 | 61 | 50 | 389332 |
| Context + ColBERT | 70 | 63 | 52 | 389594 |
| Context + BGE40, uncapped | 72 | 61 | 50 | 609224 |

## Replay and interpretation

The JSON records the external protocol, input and script hashes, model IDs,
full paired misses, source ordinals, anchor offsets, ranked lists and logits.
To recount, exclude apollo93 and null targets. Check target membership in each
pool and selected list, then intersect selection with gate. Keep null targets
for unsupported admission and cost counts. The gate admitted 61 covered and 54
unsupported questions in every arm. It was never recalibrated.

Each original pool is FTS20 plus BGE20. BGE40 reproduced all first 20 results
and original gate decisions. Protect the original first two per list. Keep the
original candidate count per question (2,979 total) and final passage count.
Dense first fills after protection from BGE40. Tail, Jina and ColBERT fuse a
third list with the two original lists via repository RRF, then fill after
protection. Tail starts ranks 21 to 40 again at one to promote deeper hits.
Wide instead keeps the full FTS20 plus BGE40 union (4,920 total).

The Jina v2 small arms use matched mean pooling before or after encoding
surrounding context. Answer.AI ColBERT-small-v1 uses exact token MaxSim over
all passages. These are additional indexes. Reranker tokens exclude index,
query encoder and storage costs. Plain scores only current text. Context scores
previous through current text, truncating only the second input at a combined
512 tokens. After protected passages, take highest logits then lowest ordinal.
Only original passages count. Reused contextual scores from the ColBERT probe,
computed missing ones locally and reproduced its selections for both the
original and ColBERT pools. No timing claims from this shared host.

Context gained 16 and lost three vs plain. Late gained two and lost one vs
context. ColBERT gained kiln C2-01A, kiln C2-02A and rail L1-05A without
loss vs context. Uncapped deeper BGE gained three but lost two. Gains are
clustered. The known anchor check failed on museum L3-05A (two words), not
an end-to-end citation test.

Apollo HTML replay, not the original PDF: ColBERT ranked the target ninth.
Both ColBERT fusion and uncapped BGE40 recovered it. Neither selected it.
In the ColBERT pool it ranked 19th among unprotected candidates for three
slots. Lowering the floor would not help: it was already open.

Next test an abstaining reader on frozen original selections. Count verified
facts, wrong and unsupported answers, refusals and invalid output separately.
Require fresh independent evidence before adoption.
