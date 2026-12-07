# ITEM-018: EXTENDED sub-lines and logistics service charges mislead the model

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-07: a line that isn't `DETAIL` and a logistics service charge are left out with a `HAFL-DROPPED` finding ([REQ-003-PRS-F002](../../specs/req-003-incoming-invoices.md#req-003-prs-f002-reading-choices)) |
| **Type** | bug |
| **Origin** | Found in the review of [ITEM-017](../item-017-extended-subset.md), 2026-12-07 |
| **Created** | 2026-12-07 |
| **Author** | loxy (drafted with Claude) |

## Summary

Reading a Factur-X EXTENDED invoice can give a model whose terms say something else than the invoice, without a finding: a sub-line counts as an invoice line, and a logistics service charge is in the totals but not in the model. Report both, so that no model misleads silently ([REQ-001-URS-NF002](../../specs/req-001-core.md#req-001-urs-nf002-refuse-or-report-never-guess)).

## Context / Motivation

- **Sub-lines.** EXTENDED gives a line a subtype (`BT-X-8`, CII's `ram:AssociatedDocumentLineDocument/ram:LineStatusReasonCode`): `DETAIL`, or `GROUP` and `INFORMATION` for a line that groups others, which name it with `ram:ParentLineID`. FeRD's EXTENDED rules count only `DETAIL` lines, and lines without a subtype, in the totals (`BR-FXEXT-CO-13`). Haflinger's reader looks at neither element and reads every line as an invoice line (BG-25): a `GROUP` line's net amount (BT-131) counts beside those of its lines, so their sum differs from BT-106, and the model written as EN 16931 fails CEN's rules.
- **Logistics service charges.** In EXTENDED, a logistics service charge (`BG-X-42`, `ram:ApplicableHeaderTradeSettlement/ram:SpecifiedLogisticsServiceCharge`, its amount `BT-X-272`) counts in the totals and the VAT breakdown as a document charge (BG-21) does (FeRD's rules cite `BT-X-272` beside BT-99). Haflinger ignores it without a finding, so the model's totals (BT-109) and VAT breakdown (BG-23) hold amounts none of its terms gives.
- **Who sends them.** ALYF's European e-Invoice app (`alyf-de/eu_einvoice`) writes a logistics service charge for each ERPNext tax of type "Actual", such as freight, in EXTENDED, its default profile for a new customer ([ITEM-017](../item-017-extended-subset.md)). Sub-lines come from systems with bills of material or sets; no ERPNext app is known to write them.
- **Until 2026-12-07**, the README's known limits named both.

## Options

- **A finding each**, as other content reading leaves out gets one: a `HAFL-DROPPED` naming the line and its subtype for a line that isn't `DETAIL`, read or left out, and one for each logistics service charge, naming its amount. Small: two checks in the CII reader, their tests and REQ-003.
- **Leave out a line that isn't `DETAIL`**, with that finding, so that the model's lines sum to BT-106 again; whether a `GROUP` line's own content (its name, its note) is lost matters, as it's what a person reading the invoice sees.
- **Model them** ([ITEM-017](../item-017-extended-subset.md)): the subtype and the parent line in the invoice line, a logistics service charge as a group of its own. Larger, and only by need.

## Open Questions

- Read a `GROUP` or `INFORMATION` line and report it, or leave it out and report it? **Left out**, so that the model's lines sum to BT-106 as FeRD's rules count them; the finding names its subtype and its identifier (BT-126), and its location selects it in the original.
- Do the ZUGFeRD corpus or FeRD's examples hold EXTENDED invoices with sub-lines and with logistics service charges, for the tests? **Not the vendored files**: the tests construct them from KoSIT's case 01.01a. KoSIT's reading stylesheet, the second reader, reads every line as an invoice line, a group's too; no file the comparison runs over holds one, and one that does will need `_kosit.comparable` to even out the lines Haflinger leaves out.
- Only in EXTENDED? **Yes**: CEN's rules, which other profiles get, count every line and no logistics service charge, and report either element; reading leaves them as before there.
