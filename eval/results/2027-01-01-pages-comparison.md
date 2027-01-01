# Page boundaries, issue #93

Keep production unchanged. Searching overlapping pages recovered missing passages,
but the improvement did not survive the original evidence gate on the holdout.
This measures retrieval, not correct answers, refusals or verified citations.

All traces ran on clean commit 9f47f9ed39 with local BGE-M3, no reader and $0
in provider calls. [Protocol](../transcripts/README.md#round-four-page-boundaries-93)
and synthetic fixtures frozen at e3a9cfa. Each row counts original passages
containing the target quote, once per question. Gated means also above the
baseline floor. Unsupported passes use that same gate, not the alternative index.

| Trace | Search | Selected | Gated | Unsupported passes | Extra index tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| [Development](2027-01-01-pages-development.json) | Baseline | 7/12 | 4/12 | 0/12 | 0 |
| Development | Pair | 12/12 | 6/12 | 0/12 | 17,722 |
| Development | Turn | 8/12 | 4/12 | 0/12 | 16,955 |
| Development | Blend | 12/12 | 6/12 | 0/12 | 17,722 |
| [Printing](2027-01-01-pages-holdout.json) | Baseline | 4/6 | 1/6 | 0/6 | 0 |
| Printing | Blend | 6/6 | 1/6 | 0/6 | 8,823 |
| [NASA replay](2027-01-01-pages-external.json) | Baseline | 0/1 | 0/1 | n/a | 0 |
| NASA replay | Blend | 0/1 | 0/1 | n/a | 21,114 |

Pair and blend kept all four development literal controls and tied on cost.
The name tie-break picked blend. No variant lost a baseline hit. Turn alone
would admit three unsupported rescue questions under its own gate. The new
fixtures reuse a repetitive layout and put answers immediately after prompts.
They do not establish that unsupported questions are generally safe.

Printing A0 and A1 were recovered but blocked. Only A2 passed. Switching to
the pair gate would lose A2 while opening A1 and A5. The blend needs both
indexes, 13,426 tokens versus 4,603 on printing, for no gated gain.

The NASA HTML replay matches round three's manifest hash ae93bf7e9f9f20ed.
It has 56 passages, not the reported PDF's 51. The original search missed the
target in both candidate lists. Pair expansion placed it at lexical position
13 and fused position 25, outside the final six. Neither vector list reached
it. Both gates passed. Lowering the floor cannot repair this miss. The blend
also returned 4,672 characters versus 3,869 despite the same passage count.

Before further tuning, reproduce the original extraction if available. Evaluate
evidence calibration separately on varied real layouts and unsupported questions.
