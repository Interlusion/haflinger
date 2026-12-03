# ITEM-013: Whether an invoice is a credit note, by its type code

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-03: [REQ-001-PRS-F007](../../specs/req-001-core.md#req-001-prs-f007-credit-notes): `is_credit_note(type_code)`, a function beside the model, true for the codes `BR-CL-01` allows in a UBL credit note, 81 included; a test compares them with the bundled rules |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle (SADL-REQ-003-PRS-F015), 2026-12-01 |
| **Created** | 2026-12-01 |
| **Author** | loxy (drafted with Claude) |

## Summary

Tell a caller whether an invoice is a credit note, from its type code (BT-3), by the list of the official rules Haflinger bundles: a function such as `is_credit_note(type_code)` or a property of the model, kept in step with those rules as they are updated.

## Context / Motivation

- **What a credit note is.** A document that reduces or cancels an earlier invoice; BT-3 names the document's kind by a code of UNTDID 1001.
- **The list.** CEN's rule `BR-CL-01`, as bundled, allows in a UBL credit note the codes 81, 83, 261, 262, 296, 308, 381, 396, 420, 458, 502, 503 and 532, and in a UBL invoice its own list; in CII, which has one root for both, it allows both lists together. CEN changes the lists from time to time.
- **What Haflinger does today.** The model holds BT-3 as written ([REQ-001-PRS-F001](../../specs/req-001-core.md#req-001-prs-f001-business-terms)); it doesn't keep whether a UBL invoice's root was `Invoice` or `CreditNote`, which the reader uses to choose its elements.
- **Why in the library.** The list is part of the official rules, which belong here ([ADR-001](../../arc42/adr/ADR-001-library-and-app.md)), and changes with them. Haflinger Saddle turns an incoming credit note into an ERPNext return; without the list, it would keep its own copy of the codes.

## Options

- **A function of the type code**, `is_credit_note(type_code: str) -> bool`, beside the model: simple, the same for an invoice read and one built by the caller.
- **A property of the model**, such as `Invoice.is_credit_note`: one place for the caller, but it adds to the model what is no business term of EN 16931 ([ADR-007](../../arc42/adr/ADR-007-model-scope-and-editions.md)).
- **The list taken from the bundled rules** when the rules are updated, or written out with a test that checks it against them: the test is simpler and fails when CEN changes the list.

## Open Questions

Answered on 2026-12-03:

- Code 81, a credit note related to goods or services, is on both lists: UBL allows it in an invoice too. Is it a credit note? A CII invoice's root can't tell. **Yes**, by its name and its list.
- Should a UBL `CreditNote` root count, where its type code is one of the invoice codes, which `BR-CL-01` rejects? **No**: `is_credit_note` takes the type code alone, and `BR-CL-01` reports the invoice.
- Does the caller need anything else to book a credit note as a return, such as the preceding invoice (BG-3)? **Nothing new**: the model holds BG-3 already (`Invoice.preceding_invoices`), read from both syntaxes.
