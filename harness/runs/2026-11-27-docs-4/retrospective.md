# Retrospective: the docs lens's fifth run, 2026-11-27

The fifth run surveyed all nine records in full, after the fixes of the fourth (#89), from empty state: the earlier runs' records on the backup branch, and the scratch files earlier verifiers left packed into an archive.

## Outcome

| Run | Agents | Tokens | Found | Confirmed |
| :- | -: | -: | -: | -: |
| 2026-11-27-docs-4, from empty state | 18 | 1.80M | 9 | 5 |

- **None of the earlier findings back:** the fixes of #89 held.
- **Two beside a fix:** `embed`'s docstring, aligned with REQ-004-PRS-F007 in #84, took over the spec's "document information replaced", which has been wrong since 2026-11-01: factur-x adds the invoice's entries to the input's, and a caller's `/Producer` and keys of its own stayed in the result. And #85 made reading report a UBL `cac:PartyTaxScheme` without a scheme ID for three parties, but left one of another tax scheme silent for the tax representative, where CII reports it.
- **Three in untouched text, wording:** the README on ZUGFeRD 1.0, REQ-001's term "KoSIT test suite" on the extension cases, and REQ-004-PRS-F001 on a `datetime`.
- **Refuted (4):** the README's licence sentence, the `haflinger.pdf` docstring on `InvoiceReadError`, the specs index's placement map, and the e-invoicing guide's section 11, each a detail left out where the text points to where it is.

All five fixed on `docs/empty-state-findings`, the `embed` one in the code, with veraPDF. About 360,000 tokens a confirmed finding, as in the fourth run.

## What changes

- **The cost a finding stopped rising, the weight fell:** 20, 7, 5 and 5 confirmed over four full runs; the fourth and fifth cost the same a finding, but the fifth found one behaviour defect and three wording drifts. Tokens a finding alone isn't the gauge; it is read with what the findings are.
- **A text aligned with a spec inherits the spec's errors:** the docstring fix checked the docstring against REQ-004-PRS-F007, not the spec against the code. A fix that copies a claim checks the claim against the code too.
- **A fix for one case checks its neighbours:** the fix of #85 covered the value the finding named (no scheme ID) for every party, not the other values of the same choice (another scheme) for each. A review walks every branch the fixed condition sits in.
- **The docs lens is near its end for now:** the next run is the code lens; the docs lens follows with `--since` after the next fixes, and a full run after a change in substance.
