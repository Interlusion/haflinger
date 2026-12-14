# ITEM-020: Terms for rules whose text names none

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-14: `PEPPOL-EN16931-R010`, `-R020` and `-R061` name BT-49, BT-34 and BT-89 ([REQ-002-PRS-F016](../../specs/req-002-conformance.md#req-002-prs-f016-the-terms-of-a-finding)) |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle, 2026-12-14; [REQ-002-PRS-F016](../../specs/req-002-conformance.md#req-002-prs-f016-the-terms-of-a-finding) |
| **Created** | 2026-12-14 |
| **Author** | loxy (drafted with Claude) |

## Summary

The findings of `PEPPOL-EN16931-R010`, `-R020` and `-R061` carry the business terms they concern, BT-49, BT-34 and BT-89, from a short table of rules whose text names no term, consulted before the terms of the element the location selects ([REQ-002-PRS-F016](../../specs/req-002-conformance.md#req-002-prs-f016-the-terms-of-a-finding)).

## Context / Motivation

- **A finding's terms let a caller name its own field.** Haflinger Saddle shows each finding at the ERPNext field it maps from a term; a finding without terms it can only show as text.
- **These three findings come without terms.** REQ-002-PRS-F016 takes a rule's terms from its text, else from the fields read from the element its location selects. Peppol's rule texts name no term, and the three rules fire on an element no field is read from:

| Rule | Text | Fires on (CII) | Term |
| :- | :- | :- | :- |
| `PEPPOL-EN16931-R010` | Buyer electronic address MUST be provided | `ram:BuyerTradeParty` | BT-49 |
| `PEPPOL-EN16931-R020` | Seller electronic address MUST be provided | `ram:SellerTradeParty` | BT-34 |
| `PEPPOL-EN16931-R061` | Mandate reference MUST be provided for direct debit. | `ram:SpecifiedTradeSettlementPaymentMeans` of code 49 or 59 (direct debit) | BT-89 |

- **XRechnung 3.0 refuses an invoice without them.** The rules come with XRechnung 3.0.2's Peppol rules, flagged `fatal`. Found by Haflinger Saddle on its staging system: an XRechnung invoice whose buyer has no e-mail address was refused with R010 and no terms.
- **Mostly Peppol's rules come without terms.** Of the blocking rules of XRechnung-CII 3.0.2, CEN's EN 16931 CII rules and Factur-X EN 16931, leaving out syntax and code-list rules, those whose text names no term are Peppol's, apart from KoSIT's checks of attachment file names and scheme identifiers (`BR-DE-22`, `BR-DEX-04` to `-08`). Most of Peppol's others check values a caller computes, such as an allowance's amount from its base and percentage (`PEPPOL-EN16931-R040`), or ones Haflinger writes itself, as the business process (`PEPPOL-EN16931-R001`); an allowance's terms also depend on where the rule fires, the document's or a line's, an allowance's or a charge's.

## Options

- **A table of rule → terms, for rules whose text names none** (suggested): consulted after the text and before the location; three rows, kept next to the code that reads the findings.
- **The terms of the element's children too**: the buyer's element has many fields below it, so R010 would name them all, not BT-49.
- **Leave it to the caller**: each caller would keep its own table of Peppol rules, though the terms belong to the rules, not to a caller.

## Open Questions

- Peppol's other rules whose findings name no term, such as a line period outside the invoice period (`PEPPOL-EN16931-R110`, `-R111`)? A row each, as a caller meets them.
