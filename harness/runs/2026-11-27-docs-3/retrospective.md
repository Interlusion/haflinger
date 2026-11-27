# Retrospective: the docs lens's fourth run, 2026-11-27

The fourth run surveyed all nine records in full, after the fixes of the third (#87), with the records of the earlier runs moved out of the repository's tree, as for the third.

## Outcome

| Run | Agents | Tokens | Found | Confirmed |
| :- | -: | -: | -: | -: |
| 2026-11-27-docs-3, from scratch | 17 | 1.83M | 8 | 5 |

- **None of the earlier findings back, and no drift in text a fix wrote:** the fixes of #84 to #87 held, also the sentences widened or narrowed in review.
- **Five drifts in text no fix touched**, which three full runs missed: the model's docstring on who checks a required term; REQ-003-PRS-F003's Definition of Done, which promised a `BR-16` test that never existed; ADR-006 and REQ-002-PRS-F011 on why Saxon keeps a depth limit; REQ-004-PRS-F003 on an allowance with a VAT rate alone; and a UBL reading bug, BT-110 taken from a malformed `cbc:TaxAmount` before the one its `cac:TaxTotal` was chosen by.
- **One of them passed a review:** the review of #84 judged ADR-006's "the rules also run without the XML Schema check, on written invoices" correct. Writing checks the XML Schema first; only CEN's unit-test fragments get the rules without it.
- **A code bug through a spec:** the UBL bug is a value looked up twice, by two different tests, which the code lens's "a rule written twice" is for. The docs lens found it from REQ-003-PRS-F002's promise. Its input fails UBL's XML Schema, which allows one `cbc:TaxAmount` a `cac:TaxTotal`; it was fixed, as the fix was small and reading's promise holds for any input.
- **Refuted (3):** `InvoiceReadError`'s docstring, which the package docstring completes; exponent notation on reading, where the exception, read carefully, holds; and the embedded files' budget of REQ-003-PRS-F007, which counts what the spec leaves open.

All five fixed on `docs/clean-run-findings`. About 366,000 tokens a confirmed finding, against 263,000 in the third run and 118,000 in the first.

## What changes

- **A review checks a sentence against the code paths it names:** the ADR-006 sentence read as plausible in review; the verifier followed `write_cii` to `check_written` and found the schema check before the rules. A fix's review traces each "also" and "only" to the code.
- **A Definition of Done is a claim like any other:** "(tests)" in a Definition of Done stood since the baseline without a test behind it. The docs lens reads it as a promise; a check that each Definition of Done's tests exist would find this kind without agents.
- **The docs lens reaches code bugs but isn't built for them:** a code lens run, once its records are adapted, is the next run, not a fifth full docs run.
- **Full docs runs fall off:** 20, 7, 5 confirmed, at a rising cost. The next docs run takes the diff since the fixes, as the second did; a full one waits until the documents have changed in substance.
