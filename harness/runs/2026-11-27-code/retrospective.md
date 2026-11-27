# Retrospective: the code lens's first run, 2026-11-27

The first code lens run surveyed all ten records of `modules.jsonl` in full, from empty state: the docs runs' records on this branch, and the scratch files earlier verifiers left packed into an archive. Eight records are groups of modules, read for what a path loses and for a wrong outcome; two read the whole code, for a rule written twice and a helper one place bypasses.

## Outcome

| Run | Agents | Tokens | Found | Confirmed | Fix | Proposal | Drop |
| :- | -: | -: | -: | -: | -: | -: | -: |
| 2026-11-27-code, from empty state | 19 | 1.82M | 9 | 7 | 2 | 1 | 6 |

- **One new defect:** `extract_xml` read a name tree's `/Kids` and `/Names` with `get`, which doesn't resolve a reference, so a PDF giving either as an indirect array read as holding no embedded files. Checking the other reads of the same kind found the same for an embedded invoice's `/Filter` and `/DecodeParms` arrays, which the finding didn't name.
- **One already fixed:** a UBL tax representative's tax scheme other than VAT, fixed in #90. The run surveyed the spike branch, which was behind `main`.
- **One proposal:** `extract_xml` repeated `check_bytes`; it now calls it.
- **Six drops, each real but harmless today:** the extra's import error hiding its cause in an environment that breaks Haflinger's own pins; the findings of a first rule set lost when the second times out, where the invoice is refused either way; three rules written twice that the tests already hold equal (two of them refuted outright, a verifier trying both one-sided changes); and the digit limit counted one digit apart in writing and validation, for numbers no invoice holds.
- **Five of the eight groups found nothing:** CII, UBL, the model, XML and schema, and the second reader.

The fix and the proposal are on `fix/pdf-indirect-arrays`. About 910,000 tokens a fix, 1.82M for the one that was new.

## What changes

- **The surveyed branch is rebased onto `main` first:** a run of a branch behind `main` reports what is already fixed there.
- **The verifiers weigh realism themselves:** they dropped the far-off cases with the spec and the project's rule to weigh realism first, so the drops cost a reading, not a decision. The class `drop` with a reason is the severity field the docs lens lacks.
- **A finding names one case; the fix looks for its neighbours:** as in the docs runs, the class of the defect (a value read without resolving a reference) was wider than the finding.
- **The code is in good shape for this lens, but one run is a sample:** one behaviour defect in a rare input. By the stop rule, a second full run follows the fix; the lens stops after two in a row that find nothing leading a caller wrong.
