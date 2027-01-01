# Offline reader test for #93

Freeze two new synthetic page sources, ferry and loom, before inference. Each
has four cross-turn positives, four literal controls and eight unsupported
contrasts. No tuning. Report the 11 previously seen sources separately using
frozen selections in 2027-01-01-matched-ranking.json. No Apollo decision.

Use the matched comparison's original, context and equal-size ColBERT arms.
Preserve protections, gate and original evidence. Sort selected originals in
source order. Group consecutive selected passages only, up to 512 tokens
including question and specials. Never insert an unselected passage. Reader:
optimum/roberta-base-squad2 db07770d7fa024df076e60947b445b0b3290f8eb.
Take the best within-passage span up to 30 tokens across blocks by sum of
start/end logits minus the block CLS null sum. Require positive margin.
No tuning or generation. Refuse when baseline gate closes or reader abstains.

Verify the containing original line(s) with find_quote and original offsets.
Invalid spans and failed verification are not refusals. Require target anchor
in the cited passage, prediction inside its anchor, and the required keywords
in the extracted answer (case and punctuation insensitive). For seen cases
without keywords use the frozen supplement. Record unsupported answers even
if the text is real. Report both gate and reader refusals, incorrect answers,
invalid outputs, calls, input tokens and local time. No claim of full semantic
correctness or deployed parity. Require more verified correct extractions on
fresh sources without lost correct cases, additional wrong or unsupported
answers or invalid results before recommending further adoption testing.
