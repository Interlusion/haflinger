# Docs lens: 2026-11-27-docs-3

| Kind | Found | Confirmed |
| :- | -: | -: |
| drift | 8 | 5 |
| all | 8 | 5 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (3)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/_model.py:module docstring` | REQ-003-PRS-F003 | The model's module docstring says reading checks whether a required term is present. Reading checks no such thing: a required term the invoice lacks is simply missing in the model, with no refusal and no finding, and it is validation (the official rules) that reports it. | "whether a term is required is checked not here: reading leaves a missing term missing without a finding (REQ-003-PRS-F003), `validate`'s rules report it, and writing refuses it (REQ-004-PRS-F001)." |
| `docs/specs/req-003-incoming-invoices.md:REQ-003-PRS-F002 (Malformed values, Repeated values)` | REQ-003-PRS-F002 | The spec says a value whose element holds elements is read as missing with a HAFL-VALUE finding, and that the first value that holds one is read. In UBL, when a cac:TaxTotal has a first cbc:TaxAmount holding an element and a second, well-formed one, choose_vat_totals picks the total by the second amount, but _tax_amount takes the first amount back up by its text. BT-110 then holds the malformed value that the finding calls missing, and the real amount is lost without a word. | Test in tests/unit/test_read.py, next to test_ubl_reads_the_first_tax_amount_holding_a_value: a UBL cac:TaxTotal whose first cbc:TaxAmount holds an element before one of 22.04 reads BT-110 as 22.04, with one HAFL-VALUE finding. Code: give choose_vat_totals the amount node it chooses by, e.g. candidates `((tax_total, amount), amount)`, and pass that node to `_totals` instead of looking it up again with `_tax_amount`. |
| `docs/specs/req-003-incoming-invoices.md:REQ-003-PRS-F003 (Definition of Done)` | REQ-003-PRS-F003 | The Definition of Done promises a test that a constructed EN 16931 invoice without lines reads and that its validation reports BR-16. The reading part is tested, but no test in the repository asserts BR-16, and none ever has. validate does report it: a lineless 01.01a gives ('BR-16', 'fatal'). So the spec claims coverage the tests don't give. | Extend the test in tests/unit/test_read.py, or add one: validate the same lineless copy of 01.01a and assert ('BR-16', 'fatal') in its findings. |

## Proposal (2)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `docs/arc42/adr/ADR-006-validation-with-official-rules.md:Decision, "Saxon parses within the XML Schema check's limits"` | REQ-004-PRS-F004 | ADR-006 says Saxon keeps its depth limit because the rules also run on written invoices without the XML Schema check, but the code checks every written invoice against the XML Schema with libxml2 first and runs the rules only when it passes. The only path that runs the rules without a schema check is `check_rules` on CEN's unit-test fragments. | In ADR-006, replace "and the rules also run without the XML Schema check, on written invoices (REQ-002-PRS-F011)" with "and the rules also run without the XML Schema check, on CEN's unit tests, which are fragments rather than whole invoices (REQ-002-PRS-F011); a written invoice passes libxml2's check, and its 2,048 levels, before the rules". REQ-002-PRS-F011's Rationale makes the same claim ("the rules also run without the check, on the invoices Haflinger writes and on CEN's unit tests") and needs the same correction. |
| `docs/specs/req-004-outgoing-invoices.md:REQ-004-PRS-F003, Allowances and charges (BG-20, BG-21)` | REQ-004-PRS-F003 | The spec says that writing `ram:CategoryTradeTax` only where the allowance or charge holds a VAT category code or rate lets a missing VAT category code reach the official rules (`BR-32`, `BR-37`) instead of failing Factur-X's XML Schema. That holds only when the rate is missing too: with the EN 16931 target, an allowance or charge that has a VAT rate but no VAT category code is refused by Factur-X's XML Schema as `HAFL-XSD`, and the rules never run on it. | Take the exception into the spec, as the item attribute sentence already does (REQ-004-PRS-F003 cannot be met as written: the rate can only go into `ram:CategoryTradeTax`, Factur-X's schema requires `ram:CategoryCode` there, and the rules run only on a schema-valid invoice under REQ-004-PRS-F004 and REQ-002-PRS-F011). Proposed text: "... and, where it holds either, its VAT category code and rate in `ram:CategoryTradeTax` with the type code `VAT`, so that an allowance or charge without either reaches the official rules (`BR-32`, `BR-37`) rather than failing Factur-X's XML Schema; one with a rate but no VAT category code is reported by CEN's rules for XRechnung and, for EN 16931, refused by Factur-X's XML Schema, which requires the code in `ram:CategoryTradeTax` (`HAFL-XSD`)." Then add a test: a rate-only allowance is refused after writing with `BR-32` for XRechnung and with `HAFL-XSD` for EN 16931, and its refusal's document reads back to the model. |
