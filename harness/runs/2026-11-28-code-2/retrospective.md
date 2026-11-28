# Retrospective: the code lens's third run, 2026-11-28

The third code lens run surveyed all ten records of `modules.jsonl` in full, after #92, on a spike branch rebased onto `main`, with the second run's scratch files packed into an archive. It is dated the same day as the second, so its directory is `2026-11-28-code-2`, as the docs runs named theirs.

## Outcome

| Run | Agents | Tokens | Found | Confirmed | Fix | Proposal | Drop |
| :- | -: | -: | -: | -: | -: | -: | -: |
| 2026-11-27-code, from empty state | 19 | 1.82M | 9 | 7 | 2 | 1 | 6 |
| 2026-11-28-code, after #91 | 21 | 1.89M | 11 | 8 | 2 | 1 | 8 |
| 2026-11-28-code-2, after #92 | 20 | 1.87M | 10 | 9 | 2 | 0 | 7 |

- **One new defect:** XRechnung's rule sets run CEN's stylesheet and KoSIT's together, and where one failed on the invoice, the other's findings were thrown away with it. KoSIT's validator runs each as a step of its own: on the two copies of the existing test, run through `scripts/kosit-validator.sh`, it gives a processing error for CEN's step and `BR-DE-TMP-32` from XRechnung's.
- **One defect the first run dropped:** the writer counted a number below 1 without its leading `0`. The first run's verifier dropped the mismatch between writing and validation as far off; this run's showed `write_cii` handing out an invoice Haflinger's own `validate` refuses, against REQ-004-PRS-F001's wording, and the change was one character.
- **Seven drops, four of them found before:**
  - Found again: CEN's findings lost when FeRD's rules then time out (all three runs), the target profiles' BT-24 written twice (the second run), BG-13's terms in `_DELIVERY` (the second run) and `embed` quoting a long BT-24 whole (the second run).
  - New: a missing FeRD code list reported as `HAFL-RULES`, which only a damaged installation shows; the refusal of a PDF whose file specification can't be read; the German VAT check's scenarios written twice, which the tests hold equal; a UBL drop quoting a value whole, as several others do.
- **Five of the eight groups found nothing:** CII, UBL, the model, XML and schema, and the second reader.

The fixes are on `fix/rules-per-stylesheet-and-digits`. About 935,000 tokens a fix.

## What changes

- **A verifier can run the reference tools:** this run's verifier wrote that KoSIT's validator needs the network to build and judged from memory; `scripts/kosit-validator.sh` builds and runs it here. The brief names the official tools but not how to run them; it can name the scripts.
- **A drop is a judgment on the evidence shown:** the same mismatch was a drop in the first run and a fix in the third, because the third showed the outcome a caller gets. The bar held; the reproduction differed.
- **Drops come back:** four of the seven were found before, one in all three runs, and each is verified again at a verifier's cost. `suppressions.jsonl` sets them aside only after verification; naming the earlier runs' drops in the survey prompt would save that.
- **A failure path has more than one cause:** the fix's first version ran each stylesheet alone where the combined run failed, and two tests showed that a document Saxon can't parse fails every stylesheet alike. The per-commit checks caught it; the neighbours to look for include the other causes of the same error.
- **The stop rule:** this run found two defects that would lead a caller wrong, so a fourth full run follows the fix.
