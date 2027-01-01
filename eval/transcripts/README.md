# Transcript retrieval (#93)

These are original fictional radio and rehearsal logs. Each JSON file follows the generic answer checks in run_eval.py. Its document path is relative to eval/. Use one Markdown file per fresh notebook. Keep the time headings: each marks a passage under D-009. The twelve passages exceed the usual six fused hits, but not the twenty candidates per search. This small set tests selection, not long-document candidate exhaustion.

Use harbour and rehearsal for development. Reserve survey, including its whole source, until the approach and settings are fixed. Do not send case metadata to retrieval or generation. Only the question goes to the app. These files are not part of the current run_eval.py CLI.

Each A case has an R contrast asking for an unstated fact. In pairs 01 and 02 the preceding section supplies context. The target section shares no significant search terms with the question. Pairs 03 and 04 are literal controls. The exact quote_must_contain string occurs once in the source. It anchors the expected span, not a required wording for the answer itself.

## Comparison plan

- Pin the commit, model, retrieval settings and source hashes. Start with D-009 and D-034 (floor 0.52). Change one factor at a time.
- Before the floor, record whether a selected passage covers the full target span in the original text. Count protected hits too. Record best cosine and floor outcome separately, including for R cases. A refusal is not a retrieval miss by definition.
- After generation, use the generic statement keywords and verified citation checks. Check the original source slice at each citation offset and confirm the viewer highlights it. Report correct answers, refusals by kind, answers on unsupported questions and errors separately.
- Record provider calls by operation, token usage and elapsed time per case. Report unavailable values as unknown. Keep misses in the result file. Break out cross-section and control results by source and split.
- Compare generic and governed evaluations before proposing a default change. Get cost approval before any paid runs.

## Local runner

Run from the repository root in an isolated development environment. In addition to requirements-dev.txt, install onnxruntime==1.32.0 and tokenizers==0.22.2. The runner has no download step. In each model directory put tokenizer.json and onnx/model_quantized.onnx (as model_quantized.onnx) from the indicated Hugging Face revision:

- Encoder: Xenova/bge-m3 at 4de13258303883538bd53b696b452bf8099f0858.
- Reranker: Xenova/ms-marco-MiniLM-L-6-v2 at a09144355adeed5f58c8ed011d209bf8ee5a1fec.

```sh
PYTHONPATH=src python eval/run_transcripts.py /path/to/encoder --ranker /path/to/ranker \
  --variants baseline previous pairs speakers rerank > development.json
PYTHONPATH=src python eval/run_transcripts.py /path/to/encoder --holdout \
  --variants baseline previous > holdout.json
```

The development comparison selected **previous** before the first holdout run. Compare only that variant to baseline on the reserved source. For an independent page replay use --external FILE instead of --holdout. Give it a JSON manifest with document (label), split, cases and pages (ordered array of extracted page strings). The runner joins them using the PDF ingestion functions. Do not commit external source material.

The baseline uses the first BGE-M3 token vector per passage and question, CPU inference, SQLite FTS5, D-009 fusion and the D-034 floor. The other variants are isolated experiments:

- previous: embed the preceding section followed by the current one. The first is unchanged.
- pairs: embed non-overlapping pairs and assign the same vector to both originals.
- speakers: expand turn labels for simple role declarations in the opening section. This is a limited pattern check, not general speaker identification.
- rerank: score each fused candidate with MiniLM and keep as many as the original shortlist, without reserved slots. The floor is still the baseline gate. Fused ranks are before reranking.

No variant rewrites stored text, FTS input or citation offsets. A null rank means outside that candidate list. Selection is measured independently of passing the floor. All timings are elapsed milliseconds, including local inference but excluding model loading. Indexing and question costs are separate. Each local forward pass counts as a call. Token counts for embeddings and reranking include special tokens. The fake provider estimates tokens from characters.

This probes one search and one optional generation, not conversation rewriting or retries. The fake provider quotes the first sentence of the first passage. Its outcomes test scoring and verification, not real model quality. A correct fake answer needs statement keywords and an original verified span containing the target (edge punctuation ignored as in the verifier). The runner checks source slices, not browser rendering. Keep real generation, browser checks and regression evaluations separate.

## Long-source round (#93)

Freeze rail and greenhouse for development and museum as a fresh holdout. Each has 48 or more timestamp sections, six cross-section questions, two literal controls and eight unsupported contrasts. All are original fictional logs. Unlike the first round, some relevant context is several turns away.

Compare the unmodified baseline, one preceding section and two preceding sections in the embedding only. Measure full vector and lexical rank, candidate inclusion and actual selection at 20, 40 and all candidates per search. Keep D-009 fusion, six plus protected hits and D-034's 0.52 gate fixed. Separate improvements in candidate inclusion from quotation selection and from selection with the gate open. Do not select a wider pool on candidate inclusion alone.

Before opening museum, choose one challenger by covered quotations selected with the gate open, then fewer unsupported gates, then smaller pool and shorter window. Keep the baseline as comparator. Report the two development sources separately. Use the same frozen comparison on the external replay. No production change on these synthetic results alone.

Run the long development comparison with the same model directories as above:

```sh
PYTHONPATH=src python eval/run_transcripts.py /path/to/encoder --long \
  --variants baseline previous previous_two > long-development.json
```

After freezing a challenger, pass --holdout for museum or --external FILE for a page replay, and request only the baseline and chosen window. The row itself is the normal 20-candidate run, including fake generation. candidate_sweep contains two extra searches with 40 and all passages per ranking, reusing the question vector. They use the actual search function, not an estimate based on truncating ranks. Their search_ms excludes embedding and generation. No extra generator calls are made. The all search exposes the full vector rank and, for lexical matches, the full FTS rank. A non-null fused_rank means candidate inclusion, not selection. The protected hits can make the final list longer than six. A window changes only the text embedded, never the stored citation or the text searched by FTS.

## Context and query round (#93)

Freeze festival and kiln as development and cave as an unseen holdout. Each source has four cross-section questions, two literal controls and six unsupported contrasts. Compare the original search against three independent changes:

1. Context: a local model describes the current section using earlier dialogue. Add the description to the embedding input only.
2. Parent-child: search groups of three consecutive sections. Return their original children, in group rank then source order.
3. Query: append a locally generated paraphrase to the query embedding only. Keep the original question for FTS and answering.

Keep the original search's evidence gate, and never let a challenger exceed its passage count. Use 20 candidates, six fused passages plus protected hits and floor 0.52 for the reference. Record the alternative gate separately. Only original source lines may be selected as answers. Test a local extractive reader on the same questions in all arms. Count refusal, invalid output, verified correct and wrong answers, and answers to unsupported questions separately. A verified quote is not by itself a correct answer.

Select one challenger before opening cave. Rank by most covered quotations selected with the original gate open, then fewest unsupported answers, then most correct answers, then least added model calls. Compare that arm with the reference on cave and the previous NASA replay. Report losses as well as gains. Do not tune on either. No model gets expected answers, labels or case IDs. No generated description or paraphrase may serve as evidence.

### Running the context comparison

Use the same isolated encoder setup as the first round plus the CPU wheel for llama-cpp-python==0.3.38. The generator is qwen2.5-0.5b-instruct-q4_k_m.gguf from Qwen/Qwen2.5-0.5B-Instruct-GGUF revision 9217f5db79a29953eb74d5343926648285ec7e67. The runner records the weight hashes. No network or provider key is needed to run it. Do not commit weights.

```sh
PYTHONPATH=src python eval/run_context.py /path/to/encoder /path/to/generator.gguf > development.json
```

After selecting one challenger, add --challenger NAME and either --holdout or --external FILE. Names are context, parent and query. The external format is the same page manifest as in the first round. Run from a clean checkout and keep result files outside the checkout or under eval/results/.

Context gets the current and up to two earlier sections. Descriptions and paraphrases may contain errors. They are never stored as source text, included in the FTS index or supplied to the reader. Each index has an independent in-memory database to isolate lexical scores. Parent groups do not overlap. The original source is required alongside each challenger. The reference gate alone controls reading. native_gate records what the alternative search alone would have admitted. This isolates selection, not calibration. A passing gate says nothing about whether the question is supported.

The local reader selects one nonempty, non-heading line or zero for refusal. Malformed or out-of-range responses count as invalid, not refusals. The repository verifier checks its quotation and source offsets. A correct answer must contain the anchor (ignoring edge punctuation) and required keywords. This reader cannot combine several lines and is not the deployed answer model. Track floor refusals, reader refusals and verification failures separately.

Index, retrieval and reader counters measure local calls, token usage and milliseconds, excluding loading weights. Query reuses the original index. Context and parent reuse the original query vector. Retrieval costs for challengers are incremental to the reference search, not replacements. Each reader cost belongs to one arm only. The prompt cache may be shared across calls. No completion or transcript text is logged in results.

## Round four: page boundaries (#93)

Freeze bakery and rescue for development, printing for one holdout comparison.
These are synthetic page manifests with repetitive background turns, not PDFs.
Each has four answers just across page breaks, two literal controls and six
unsupported contrasts. Subjects differ, layout is shared. No reader this round.

Compare original search to overlapping pairs of consecutive original passages
(pair, expand in source order), overlapping pairs of blank-line turns within
one passage (turn, return that passage), and alternating original and pair
results starting with original (blend). Deduplicate before applying the original
passage count. Keep the reference floor authoritative. Record native gates,
rank in the candidate lists after mapping, original quote selection and costs.
Rank challengers by most answers selected above the reference gate, then most
literal controls selected, then least extra index tokens, then name. Test only
the winner against baseline on printing and separately on the NASA replay.
Report losses even if no challenger improves. No tuning or production changes.

Run from a clean checkout with the same encoder as round one:

```sh
PYTHONPATH=src python eval/run_pages.py /path/to/encoder > /tmp/development.json
```

After selection add --challenger NAME and either --holdout or --external FILE.
Use a different output file for each. The baseline uses 20 candidates per list,
six fused results plus protected hits and floor 0.52. Index ranks are one-based
FTS, vector and fused positions after expanding units to unique original passages.
Null means no mapped hit in that list or no target. Ordinals are zero-based.
For blend, index fields describe the pair search shared with pair, not a third
search. Its selection alternates the two expanded lists before deduplication.
Index seconds include storage. Search milliseconds exclude the shared query
embedding and final mapping to the budget. The baseline index and query are
required for every challenger. Character counts measure evidence size, not
reader tokens. The gate is always the baseline's, even if index_gate differs.
