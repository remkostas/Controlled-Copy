# Long transcript candidate retrieval (#93), 2027-01-01

Cases and selection rule frozen at `2375695`. All runs below use clean commit `59baf4d` with the [local model protocol](../transcripts/README.md). [Development traces](2027-01-01-long-transcripts-development.json).

Decision before opening the museum holdout: **previous_two at 20 candidates**. It ties the one-section window on covered hits with the gate open (12/16), admits fewer unsupported questions (14/16 versus 15/16), and gains nothing on that measure from a larger pool. Compare it with the original 20-candidate baseline. Wider rankings in the files are diagnostics only.

## Results before generation

[Development](2027-01-01-long-transcripts-development.json) and [museum holdout](2027-01-01-long-transcripts-holdout.json), commit `59baf4d`. All rows use a limit of 20 per search, D-009 fusion, six plus protected hits and D-034's 0.52 floor. The windows affect embeddings only. Per source, eight questions are covered and eight unsupported. Pool means the answer passage appeared in at least one ranking. Selected means the exact span reached the final shortlist. Open means the question passed the floor, not that it was answered correctly.

| Source | Preceding sections | Pool | Selected | Selected and open | Unsupported open | Index tokens |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| rail | 0 | 5 | 4 | 4 | 8 | 2052 |
| greenhouse | 0 | 8 | 6 | 6 | 8 | 2041 |
| rail | 1 | 7 | 5 | 5 | 8 | 3956 |
| greenhouse | 1 | 8 | 7 | 7 | 7 | 3947 |
| rail | 2 | 6 | 5 | 5 | 8 | 5826 |
| greenhouse | 2 | 7 | 7 | 7 | 6 | 5810 |
| museum | 0 | 7 | 4 | 4 | 8 | 2502 |
| museum | 2 | 7 | 6 | 6 | 8 | 7160 |

All literal controls were selected. On cross-section questions, the two-section window raised selection from 6/12 to 8/12 in development and 2/6 to 4/6 on holdout. The pooled totals hide losses. On rail the window recovered L1-03A and L1-05A but lost L1-06A. Greenhouse recovered L2-01A. Museum recovered L3-01A, L3-02A and L3-05A but lost L3-06A. L3-04A stayed outside the 20-candidate pool, falling from vector rank 23 to 37. The model still admitted every unsupported museum question at the retrieval gate.

## Why a wider search is insufficient

| Development window | Pool at 20 / 40 / all | Selected at 20 / 40 / all |
| :--- | :--- | :--- |
| None | 13 / 16 / 16 | 10 / 9 / 9 |
| One | 15 / 16 / 16 | 12 / 12 / 12 |
| Two | 13 / 15 / 16 | 12 / 12 / 12 |

For L1-06A the baseline vector rank stayed fourth, but the fused rank fell from sixth to eighth at 40 candidates. More candidates changed the competition for the same shortlist. The larger pool recovered missing candidates without getting their quotations to the generator.

The fake generator scored zero correct development answers for all windows. The baseline and two-section window both scored two correct, six wrong and eight unsupported answers on museum. Fake output tests the scorer and exact source slices only. No hosted model or paid regression evaluation ran. Timings in the files include overlapping CPU runs and should not be read as deployment benchmarks.

## External replay and decision

[Baseline](2027-01-01-long-transcripts-apollo-baseline.json) and [two preceding sections](2027-01-01-long-transcripts-apollo-previous-two.json), commit `59baf4d`. The source and manifest hashes match the [first replay](2027-01-01-transcripts-comparison.md). These are the same 56 passages from NASA's published HTML, not the reporter's original PDF.

The target had no FTS match. Under baseline it ranked 35th by vector and 40th after fusion in the exhaustive run. With two preceding sections it ranked 36th and 44th. It was missing from both standard pools and never selected even at 40 or all candidates. Both searches passed the floor using other passages and the fake answers were wrong. Indexing rose from 10,747 to 31,737 tokens.

**Keep the current defaults.** More neighbouring text helped some short exchanges, but it did not solve the reported example, lost previously selected evidence and nearly tripled indexing tokens. Next test an independent search representation built from document-local roles and event descriptions rather than longer windows. Freeze new unseen cases first. Validate improvements in selection and unsupported answers before proposing any deployment change.
