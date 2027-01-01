# Transcript context, parent and query comparison (#93), 2027-01-01

Cases and decision rule: `276efd9`. Clean runner: `3c241aa`. See the [protocol](../transcripts/README.md) and [development traces](2027-01-01-context-development.json).

Decision frozen before the holdout: **parent**. The rule prioritises exact quotation selection with the reference gate open, then fewer unsupported answers, more correct answers and fewer added model calls. A challenger is chosen even when none beats the baseline.

## Selection versus answering

[Development](2027-01-01-context-development.json) covers festival and kiln. The [holdout](2027-01-01-context-holdout.json) is cave. Both ran on `3c241aa`. Each split has equal numbers of covered and unsupported questions. All reference gates opened. Selected means the exact source span reached the reader. Each arm returned six original sections per question. No generated description, paraphrase or parent text was supplied as evidence.

| Split | Search | Selected | Correct | Wrong on covered | Unsupported answers | Reader refusals | Invalid outputs (all questions) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | baseline | 5/12 | 0/12 | 4 | 3/12 | 2 | 15/24 |
| Development | context | 5/12 | 1/12 | 3 | 1/12 | 4 | 15/24 |
| Development | parent | 9/12 | 1/12 | 6 | 4/12 | 3 | 10/24 |
| Development | query | 5/12 | 0/12 | 6 | 2/12 | 2 | 14/24 |
| Holdout | baseline | 4/6 | 0/6 | 1 | 1/6 | 0 | 10/12 |
| Holdout | parent | 6/6 | 0/6 | 1 | 3/6 | 0 | 8/12 |

Parent search gained C1-03A and C1-04A on festival (3/6 to 5/6) and C2-01A and C2-03A on kiln (2/6 to 4/6). It missed C1-02A, C2-02A and C2-04A. On unseen cave it gained C3-01A and C3-02A (4/6 to 6/6). No previously selected target was lost in these comparisons. All literal controls were selected. On cross-section questions alone the change was 1/8 to 5/8 on development and 2/4 to 4/4 on holdout. The large relative difference comes from very small samples.

Generated descriptions lost C1-01A and recovered C2-03A. Query expansion selected exactly the baseline targets. This compares specific prompts and a small local model, not the general usefulness of either approach.

**Do not use the reader as a quality verdict.** Its only correct development answers were C1-05A under context and parent. It returned no correct holdout answer. On unsupported holdout questions the baseline gave one unsupported answer and five invalid outputs. Parent gave three unsupported answers and three invalid outputs. Neither explicitly refused an unsupported holdout question. Invalid outputs include non-numeric and out-of-range responses, not successful refusals. The scorer checked original offsets on every accepted line, not whether the reader's reasoning was sound. No hosted model, real-model regression suite or new viewer replay ran.

## Cost and scope

For the 24 development questions, baseline indexing used 2,909 embedding tokens over 72 passages. The additional parent index used 2,813 embedding tokens in 24 calls. It reused the reference query vectors, adding no description or paraphrase calls. The reference index remains necessary for the gate and passage budget. Context added 72 description calls and 4,600 embedding tokens. Query expansion added 24 paraphrase calls and 24 further embeddings. No paid calls. The JSON files separate per-arm indexing, search and reader counts, input and output tokens and milliseconds. Shared work and prompt caching preclude treating these times as production estimates.

The parent strategy indexes three consecutive sections as a unit and returns their children in source order. It may benefit from where section boundaries fall. These short timestamped sections are not representative of a full-length PDF. The alternatives' own gates are diagnostics and were not used to authorise reading.

## External replay and decision

[External replay](2027-01-01-context-external.json) on `3c241aa` used the same case and source hashes as the [previous baseline](2027-01-01-long-transcripts-apollo-baseline.json). It is the published NASA HTML excerpt, not the reporter's PDF. Neither search selected the target among six original passages. The original best cosine was 0.522279. Parent search scored 0.508682 and would not have passed the floor on its own. Both reader outputs were invalid. The 19 parent groups covered all 56 original passages, but returning children of the highest ranked groups did not recover the quotation.

**Keep production unchanged and #93 open.** Group search merits a follow-up on independent long, page-based sources with varied boundaries. Evaluate evidence selection separately from the reader. A constrained answer format and a stronger reader need a fresh evaluation before drawing any conclusions about answer accuracy or refusals. Do not spend on generation to solve the missing Apollo quotation.
