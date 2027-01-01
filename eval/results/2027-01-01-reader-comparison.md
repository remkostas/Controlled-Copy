# Offline answer verification for #93

Do not change production retrieval or the evidence gate. Fresh cases improved,
but the older cases show lost correct extractions and more unsupported answers.
ColBERT did not add a correct answer over contextual scoring on either split.

[Protocol](../transcripts/reader-probe.md) and fresh fixtures frozen at 75952e2.
All results use clean ce67ad05d63bb9324f85e4998927400406cd5a16. Local BGE-M3,
MiniLM and Answer.AI ColBERT with a fixed extractive RoBERTa reader, not the
production answering model. No paid calls. Counts are question outcomes.

## New synthetic pages

[Selections](2027-01-01-reader-selection.json), [answers](2027-01-01-reader-fresh.json)
and [second pass](2027-01-01-reader-repeat.json). Each arm has 16 answerable
and 16 unsupported questions. All gates opened. Repeating reader inference on
the saved selections reproduced all 96 rows except timing. No retuning.

| Search | Selected | Correct | Wrong | Refused covered | Answered unsupported | Refused unsupported |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 11 | 9 | 1 | 6 | 5 | 11 |
| Context | 16 | 12 | 1 | 3 | 4 | 12 |
| Context + ColBERT | 16 | 12 | 1 | 3 | 3 | 13 |

Both gained ferry A0 and loom A0/A1 without losing a correct answer. All eight
literal controls were correct in all arms. The wrong case changed: ferry A2
originally returned a speaker label. Both challengers refused A2 but returned
the right signal plus a second sentence on A3. This exceeds the frozen anchor
and counts as wrong even though it contains the fact. No fresh invalid outputs
or failed citations. The three persistent unsupported answers included naming
a pattern instead of stating the commission's price (loom U3).

## Previously seen diagnostics

[Answers](2027-01-01-reader-seen.json) on the exact [prior selections](2027-01-01-matched-ranking.json).
Each arm has 72 covered and 72 unsupported. The original gate refused 11 covered
and 18 unsupported per arm. Reader refusals below exclude those gate refusals.

| Search | Selected and open | Correct | Wrong | Verification failed | Reader refused covered | Answered unsupported | Reader refused unsupported |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 35 | 25 | 8 | 1 | 27 | 12 | 42 |
| Context | 49 | 25 | 11 | 0 | 25 | 15 | 39 |
| Context + ColBERT | 52 | 25 | 9 | 0 | 27 | 14 | 40 |

Both gained festival C1-03A, orchard0A and rescue A3 but lost bakery A1,
greenhouse L2-06A and rail L1-06A. Both added unsupported answers on festival
C1-03R, kiln C2-01R, orchard0R and rail L1-01R. No invalid outputs. Original
museum L3-05A failed verification and is neither a refusal nor an accepted answer.

## Integrity and reader cost

[Viewer audit](2027-01-01-reader-viewer.json): all 48 fresh and 144 seen
accepted extractions, including wrong and unsupported ones, were inside a
selected original passage. Recomputed find_quote offsets and rendered each
with run_decision_probe.check_viewer in Chromium. All marks matched. This
checks the viewer template, not navigation or whether the text answers the
question. A verified quotation alone does not establish support.

| Split and search | Reader calls | Tokens | Median / p95 ms per open question |
| --- | ---: | ---: | ---: |
| Fresh original | 163 | 5138 | 337 / 417 |
| Fresh context | 111 | 4646 | 281 / 385 |
| Fresh context + ColBERT | 108 | 4588 | 285 / 359 |
| Seen original | 551 | 38321 | 550 / 1358 |
| Seen context | 435 | 36434 | 533 / 1452 |
| Seen context + ColBERT | 437 | 36567 | 536 / 1333 |

Reader time only, excluding retrieval and index costs. Adjacent selected
passages share calls. The reader chooses a single span, not a synthesized
answer. Strict keyword and span scoring can reject valid paraphrases or longer
answers. These clustered, synthetic cases cannot establish deployed safety.
Next investigate rejection of irrelevant but real spans on a separate calibration
set before independent retesting. No threshold was chosen on these results.
