# ITEM-011: Skonto in the payment terms, written and read by XRechnung's convention

| Meta | Value |
| :- | :- |
| **Status** | CANDIDATE |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle (SADL-REQ-002), 2026-11-30 |
| **Created** | 2026-11-30 |
| **Author** | loxy (drafted with Claude) |

## Summary

Write early-payment discounts (Skonto) into the payment terms (BT-20) by XRechnung's text convention, `#SKONTO#TAGE=14#PROZENT=2.00#`, from values a caller passes, and read them back from an incoming invoice's BT-20: a function that formats and one that parses the convention, beside the model, which keeps BT-20 as text.

## Context / Motivation

- **No business term.** EN 16931:2017 has none for a discount for early payment; XRechnung states it in BT-20 as one line per discount, `#SKONTO#TAGE=n#PROZENT=p#`, optionally with `BASISBETRAG=b#`, the text ending with a line feed after the last `#`, which XRechnung's `BR-DE-18` checks ([E-Invoicing 101](../guides/e-invoicing-101.md)).
- **What Haflinger does today.** `write_cii` writes BT-20 as the caller gives it and adds the line feed `BR-DE-18` wants after a closing `#…#` run ([REQ-001](../specs/req-001-core.md)); `read_invoice` reads BT-20 as text. A caller can write Skonto now, but has to know the convention.
- **Why in the library.** The convention is format knowledge, which belongs here ([ADR-001](../arc42/adr/ADR-001-library-and-app.md)), maintained in one place as KoSIT changes it, and of use to every caller. Haflinger Saddle leaves Skonto out of its outgoing invoices until Haflinger writes it.
- **What the app has.** ERPNext 16 gives per row of a payment schedule a discount type (percentage or amount), the discount, and a discount date or a validity in days.
- **The model stays EN 16931's.** A function beside the model keeps the model to the standard's business terms ([ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md)) and BT-20 as text, which may hold other payment terms beside the discounts.

## Options

- **Functions beside the model**, for example `discount_terms(days, percent, base_amount=None) -> str` for one line of BT-20, and a parser that gives an incoming BT-20's discounts with what it couldn't read. The caller joins the lines into BT-20.
- **A structured field in the model**, a tuple of discounts that `write_cii` turns into BT-20's lines: one place for the caller, but a field that is no business term of EN 16931, and two sources for one BT-20.

The first is preferred.

## Open Questions

- Does ZUGFeRD's EN 16931 profile use XRechnung's convention, or none? Its structured discount terms (`ram:ApplicableTradePaymentDiscountTerms`) are in EXTENDED only.
- What do `TAGE` count from, the issue date (BT-2)? A discount date from ERPNext would be turned into days.
- A discount of an amount, which ERPNext allows: the convention gives a percentage; is a percentage of a base amount (`BASISBETRAG`) the way, and with which digits?
- Do XRechnung's other conventions in BT-20, such as one for late payment, belong in the same functions?
- [ADR-003](../arc42/adr/ADR-003-integrate-dont-implement.md) puts Skonto in the app's mapping; once done, the app maps ERPNext's payment schedule to the function's values, and Haflinger writes and reads the convention.
