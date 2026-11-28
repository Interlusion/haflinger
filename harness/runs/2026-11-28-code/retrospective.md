# Retrospective: the code lens's second run, 2026-11-28

The second code lens run surveyed all ten records of `modules.jsonl` in full, after #91, on a spike branch rebased onto `main`, with the first run's scratch files packed into an archive.

## Outcome

| Run | Agents | Tokens | Found | Confirmed | Fix | Proposal | Drop |
| :- | -: | -: | -: | -: | -: | -: | -: |
| 2026-11-27-code, from empty state | 19 | 1.82M | 9 | 7 | 2 | 1 | 6 |
| 2026-11-28-code, after #91 | 21 | 1.89M | 11 | 8 | 2 | 1 | 8 |

- **One defect #91 left:** #91 resolved the decode parameters, but not the entries within them, so a `/Predictor` of 1 given as a reference was still refused.
- **One new defect:** the schema check stripped an XML declaration that spans lines whole, and a `HAFL-XSD` finding located at a line then named the line above.
- **One proposal, taken as a test:** FeRD's schema paths are written in `_xsd` and again in `_validation`; a test now holds every scenario's schema among `_xsd.SCHEMAS`, without writing the paths once.
- **Eight drops:**
  - The findings of CEN's rules are lost when FeRD's then time out, a race whose cost is a retry.
  - The second reader recognises an IBAN only under the prefix `ram:`, which every official file uses, and another prefix would fail the comparison loudly.
  - Three rules written twice that the tests already hold equal, refuted.
  - BG-13's terms written in `_DELIVERY` and in the reads, with no realistic cause to drift.
  - `write_cii` and `embed` skip the check of costly shapes that `validate` runs, for inputs no written invoice holds.
  - `embed` quotes a long BT-24 whole in its reason, where everything else shortens it; a one-token change that protects no caller from a wrong outcome.
- **Four of the eight groups found nothing:** CII, UBL, the model, and validation and the worker.

The fixes and the test are #92. About 945,000 tokens a fix.

## What changes

- **A fix's neighbours include the values one level down:** #91 looked for the same read among its siblings and missed the entries inside the dictionary it resolved. #92 checked every value read on the way to the invoice.
- **A test that ties two copies is the cheaper proposal:** of the eight rules written twice the two runs found, six were already held equal by tests and one had no realistic cause to drift; the last needed a test, not one source.
- **The bar holds for drops that cost little to fix:** the verifier weighed the one-token change by what it protects, not by its cost.
- **The stop rule:** this run found two defects that would lead a caller wrong, so a third full run follows #92.
