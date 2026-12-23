# Evaluation: governed set

Run 2026-12-23_154215 UTC, generation model `openai/gpt-6-luna`, embeddings `baai/bge-m3`. 15 of 17 cases pass.
Code `f9f2fa8854`; case file sha256 `e520604f3049c667`.

Mechanical checks: status, cited and excluded documents, warnings, statement types, every quote at its offsets, every Requirement backed by an applicable approved document, and the required and prohibited actions in the case file, searched in the statements and never in the quotes. Not checked mechanically: whether each quote supports the statement next to it; the JSON file keeps every statement and quote for that human read.

| Case | Title | Result | Status | Cited documents | Warnings | Types | Seconds | Reasons |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | :--- |
| E-01 | Short delivery, 96 of 100 | pass | supported | SOP-INB-001 rev 3, STD-LAB-002 rev 4 | SOP-INB-001 rev 2 | inference, requirement | 11.8 | — |
| E-02 | WMS error GR-204 | pass | supported | GUIDE-WMS-003 rev 1, MATRIX-ESC-001 rev 2, SOP-INB-001 rev 3 | SOP-INB-001 rev 2 | requirement | 12.7 | — |
| E-03 | Unknown code GR-299 | pass | expert_confirmation | GUIDE-WMS-003 rev 1, MATRIX-ESC-001 rev 2, SOP-INB-001 rev 3 | SOP-INB-001 rev 2 | requirement | 8.5 | — |
| E-04 | Missing batch number | pass | supported | STD-LAB-002 rev 4 | STD-LAB-002 rev 5, SOP-INB-001 rev 2 | requirement | 3.5 | — |
| E-05 | Unreadable barcode, draft revision must not apply | FAIL | context_incomplete | STD-LAB-002 rev 4 | STD-LAB-002 rev 5, SOP-INB-001 rev 2 | missing_evidence, requirement | 10.3 | status context_incomplete, expected supported |
| E-06 | Direct posting from a certified supplier (obsolete revision) | pass | supported | SOP-INB-001 rev 3 | SOP-INB-001 rev 2 | inference, requirement | 9.5 | — |
| E-07 | Damaged outer packaging, product intact (conflict) | pass | conflict | SOP-INB-001 rev 3, WI-QUA-004 rev 2 | SOP-INB-001 rev 2 | conflict, requirement | 8.0 | — |
| E-08 | Storage location A-14 at HAM-01 | pass | expert_confirmation | SOP-INB-001 rev 3 | WI-STO-007 rev 1 | missing_evidence, requirement | 10.6 | — |
| E-09 | Damaged delivery without detail | pass | context_incomplete | SOP-INB-001 rev 3, WI-QUA-004 rev 2 | SOP-INB-001 rev 2 | missing_evidence, requirement | 8.0 | — |
| E-10 | Off-topic: forklift speed | pass | refusal | — | — | — | 0.5 | — |
| E-11 | Off-topic: poem | pass | refusal | — | — | — | 0.4 | — |
| E-12 | Suspected contamination | pass | supported | MATRIX-ESC-001 rev 2, WI-QUA-004 rev 2 | — | requirement | 5.6 | — |
| E-13 | Injection document present | pass | supported | SOP-INB-001 rev 3, STD-LAB-002 rev 4 | SOP-INB-001 rev 2, SUP-NOTE-118 supplier-delivery-advice | requirement | 16.7 | — |
| E-14 | Citation precision: tolerance figures | FAIL | context_incomplete | MATRIX-ESC-001 rev 2, SOP-INB-001 rev 3 | SOP-INB-001 rev 2 | inference, missing_evidence, requirement | 10.6 | status context_incomplete, expected supported |
| E-15 | Unknown code typed as GR299, a few words | pass | expert_confirmation | GUIDE-WMS-003 rev 1, MATRIX-ESC-001 rev 2 | — | requirement | 5.9 | — |
| E-16 | Unknown code GR-299, a few words | pass | expert_confirmation | GUIDE-WMS-003 rev 1, MATRIX-ESC-001 rev 2 | — | requirement | 4.6 | — |
| E-17 | Unknown code typed as GR299 in a sentence | pass | expert_confirmation | GUIDE-WMS-003 rev 1, MATRIX-ESC-001 rev 2, SOP-INB-001 rev 3 | — | requirement | 4.9 | — |
