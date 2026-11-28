# Code lens: 2026-11-28-code-2

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 4 | 4 |
| missed-pattern | 2 | 2 |
| rule-twice | 4 | 3 |
| wrong-outcome | 0 | 0 |
| all | 10 | 9 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (2)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/_worker.py:_Saxon.transform` | REQ-002-PRS-F010 | When one stylesheet of a scenario fails on the invoice, the findings of the scenario's other stylesheets, which ran without error, are dropped. The caller gets only `HAFL-RULES` and never learns, for example, that XRechnung's `BR-DE-15` (missing buyer reference) also fails. | Test: the CII copy above (BT-106 twice, BT-10 removed) gets from `validate` a `HAFL-RULES` finding naming the failing rules and also `BR-DE-15` from XRechnung's stylesheet. Change: transform each executable on its own in the worker, and reply with a status for each stylesheet (its output, or Saxon's message). `_validation._run` then adds the findings of the stylesheets that ran and one `HAFL-RULES` for each that failed, so the invoice stays invalid. |
| `src/haflinger/_cii.py:_MAX_DIGITS` | REQ-004-PRS-F001 | The longest number the official rules are run on is set to 1,000 digits twice: once in the CII writer and once in validate's cost check. If either one is lowered, write_cii hands out invoices that Haflinger's own validate then refuses as too costly, because the writer's rule check (check_rules) never applies validate's limit. | Test: write an invoice whose BT-112 has exactly the writer's maximum number of digits and assert that validate() on the output does not raise InvoiceReadError. Change: keep one constant, for example a public MAX_DIGITS in _validation that _cii imports (or the other way round), so the writer cannot accept more digits than validate takes. |

## Proposal (0)

