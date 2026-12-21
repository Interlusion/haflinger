# ITEM-017: The Factur-X EXTENDED terms an ERP system fills

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-08: reading ([REQ-003-PRS-F015](../../specs/req-003-incoming-invoices.md#req-003-prs-f015-factur-x-extended-terms)) and writing with EXTENDED as a target profile ([REQ-004-PRS-F002](../../specs/req-004-outgoing-invoices.md#req-004-prs-f002-supported-target-profiles), [REQ-004-PRS-F013](../../specs/req-004-outgoing-invoices.md#req-004-prs-f013-factur-x-extended-terms)) |
| **Type** | feature |
| **Origin** | Maintainer, 2026-12-07, after comparing what ALYF's European e-Invoice app (`alyf-de/eu_einvoice`) writes as EXTENDED |
| **Created** | 2026-12-07 |
| **Author** | loxy (drafted with Claude) |

## Summary

Read and write the few terms of Factur-X EXTENDED that an ERP system such as ERPNext has data for, and add EXTENDED as a third target profile, instead of EXTENDED as a whole.

## Context / Motivation

- **What Haflinger does with EXTENDED today.** It reads an EXTENDED invoice's EN 16931 part, which is what booking it needs, and validates it with FeRD's EXTENDED rules and XML Schema ([REQ-002-PRS-F003](../../specs/req-002-conformance.md#req-002-prs-f003-rule-sets)). Some content beyond EN 16931 is left out with a `HAFL-DROPPED` finding ([REQ-003-PRS-F002](../../specs/req-003-incoming-invoices.md#req-003-prs-f002-reading-choices)): a term the model holds once that the invoice repeats, such as each further payment term's due date (BT-9) and description (BT-20); a tax other than VAT; a charge on a line's price; an item attribute's type code or measured value. The rest of it stays in the original without a finding ([ADR-007](../../arc42/adr/ADR-007-model-scope-and-editions.md): extensions aren't modelled). Writing targets EN 16931 and XRechnung 3.0 only.
- **Sub-lines and logistics service charges.** EXTENDED gives a line a subtype (`BT-X-8`), `DETAIL`, or `GROUP` and `INFORMATION` for a line that groups others, and FeRD's rules count only `DETAIL` lines in the totals (`BR-FXEXT-CO-13`); a logistics service charge (`BG-X-42`) counts in the totals and the VAT breakdown. Since 2026-12-07 reading leaves out a line that isn't `DETAIL` and a logistics service charge with a `HAFL-DROPPED` finding each, so that the model no longer misleads without one ([ITEM-018](item-018-extended-sub-lines-logistics.md)).
- **EXTENDED as a whole is large.** FeRD's XML Schemas of Factur-X 1.09.2 hold 320 values (leaf elements) in the EN 16931 profile and 1,083 in EXTENDED: about 760 more, among them nine further party roles at document level of about 33 values each, line-level delivery and agreement (about 200), product details and sub-lines, several payment terms, advance payments and logistics charges. Modelling them all would cost several times the mapping done so far, for content that ERPNext, and the app below, don't fill.
- **What invoices labelled EXTENDED carry in practice.** ALYF's European e-Invoice app (`alyf-de/eu_einvoice`, commit `932fa2b`, 2026-12-04) makes EXTENDED a new customer's profile by default. Beyond EN 16931 it writes these values only: the purchase order's date; the sales order's date, beside its reference (BT-14), which it writes for EXTENDED only, though BT-14 is EN 16931's; a line's delivery note reference and date; the contacts' fax number; logistics service charges (from ERPNext's taxes of type "Actual"); and structured early-payment discounts (`ram:ApplicableTradePaymentDiscountTerms`). It writes several payment terms with partial amounts, one for each row of a payment schedule of more than one row, in every profile, EN 16931 and XRechnung too, so each further due date (BT-9) and description (BT-20) gets Haflinger's `HAFL-DROPPED` whatever the profile. Its import reads several payment terms with their partial amounts, and the structured discounts of those only: a single payment term's discount it doesn't read. Invoices to the new customers of ERPNext systems running it reach Haflinger's callers as EXTENDED, unless the profile is changed. Haflinger reads BT-14 and the first payment term's due date (BT-9), and none of the values beyond EN 16931: a structured early-payment discount, which the person paying needs, is lost from the model.
- **The terms have IDs.** FeRD names EXTENDED's terms `BT-X-n` and `BG-X-n` (FeRD's EXTENDED rules cite, for example, the logistics service charge `BG-X-42` and its amount `BT-X-272`), so they can enter REQ-001 by ID, as EN 16931's terms do. The full list is in FeRD's specification, which Haflinger doesn't vendor.

## Options

- **The subset above**, read and written, with EXTENDED as a target profile of `write_cii` and `haflinger.pdf.embed`, and an amendment of ADR-007 that models EXTENDED terms an ERP system fills, by need. Estimated at 1 to 2 weeks of sessions, each term through REQ-001, tests and code as Skonto went ([ITEM-011](item-011-skonto.md)); a guess until specified.
- **Sub-lines and logistics service charges first**: a finding for each. Done on 2026-12-07 ([ITEM-018](item-018-extended-sub-lines-logistics.md)).
- **Reading only**: the structured discounts and the payment terms first, which matter for paying a received invoice; writing waits for a caller who sends EXTENDED.
- **EXTENDED as a whole**: rejected above.
- **Nothing, but say it**: since 2026-12-07 the README's known limits say that an EXTENDED invoice is read as its EN 16931 part, whichever option is taken.

## Decision

Taken on 2026-12-07, to align with ALYF's app, whose users Haflinger Saddle means to serve: the subset above, read and written, by FeRD's IDs, which FeRD's EXTENDED rules cite for some and independent libraries give alike for the others (FeRD's own table of IDs is in its package, not vendored). First reading, in every profile, as the app writes several payment terms in each: the payment schedule with partial amounts and discount terms, which Haflinger Saddle needs to fill a purchase invoice's payment schedule, the order dates, fax numbers, a line's delivery note and logistics service charges ([REQ-003-PRS-F015](../../specs/req-003-incoming-invoices.md#req-003-prs-f015-factur-x-extended-terms)); writing refuses them until EXTENDED is a target profile. Then writing, with EXTENDED as a target profile of `write_cii` and `haflinger.pdf.embed`.

## Open Questions

- Which of the values do Haflinger Saddle's users need first, on receiving and on sending? Saddle would map the same subset to ERPNext.
- How does the model hold several payment terms (EXTENDED) beside EN 16931's single due date (BT-9) and payment terms text (BT-20), and how do structured discounts relate to XRechnung's Skonto lines in BT-20 ([REQ-001-PRS-F008](../../specs/req-001-core.md#req-001-prs-f008-skonto))?
- Does FeRD's specification give each value of the subset a `BT-X` ID? Its rules cite only some; the specification is the source to check.
- Do the KoSIT test suite and the ZUGFeRD corpus hold EXTENDED files with these values, or are test files to be written from FeRD's examples?
