# ITEM-014: Refusals a caller tells apart: no invoice in a PDF, input too large

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-06: `NoInvoiceError` ([REQ-003-PRS-F007](../../specs/req-003-incoming-invoices.md#req-003-prs-f007-zugferd-pdfs)) and `InputTooLargeError` ([REQ-001-PRS-NF003](../../specs/req-001-core.md#req-001-prs-nf003-size-limit)), subclasses of `InvoiceReadError`; every other refusal stays `InvoiceReadError` |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle, which reads uploaded e-invoices (SADL-REQ-003-PRS-F001, SADL-REQ-003-PRS-F007), 2026-12-06 |
| **Created** | 2026-12-06 |
| **Author** | loxy (drafted with Claude) |

## Summary

Two subclasses of `InvoiceReadError`, so that a caller tells two refusals from the others without matching the reason's text: `NoInvoiceError`, for a readable PDF that holds no embedded invoice, and `InputTooLargeError`, for input, or an invoice embedded in a PDF, larger than `max_size`.

## Context / Motivation

- **What a caller sees today.** `haflinger.pdf.extract_xml` and `read_invoice` raise `InvoiceReadError` for every PDF they refuse ([REQ-003-PRS-F007](../../specs/req-003-incoming-invoices.md#req-003-prs-f007-zugferd-pdfs)): one that isn't readable, holds no invoice, holds two, encodes it otherwise, cuts it off, or exceeds `max_size`.
- **Why the difference matters.** A plain PDF, such as a scanned paper invoice, holds no invoice: it is no e-invoice, and a person handles it as paper. A PDF that holds an invoice Haflinger won't take out is an e-invoice that failed, and the person needs the reason. Haflinger Saddle shows the two differently, and too large again differently; with one exception, it shows a failed e-invoice as no e-invoice.
- **Too large is the caller's limit.** `max_size` is the caller's own setting ([REQ-001-PRS-NF003](../../specs/req-001-core.md#req-001-prs-nf003-size-limit)); a caller can say so, or retry with a higher limit, only when it can tell this refusal from the others.
- **Why not by the text.** The reasons are worded for people and change between releases; a class is part of the API ([ADR-012](../../arc42/adr/ADR-012-public-api.md)).

## Options

- **Subclasses of `InvoiceReadError`**: a caller catching `InvoiceReadError` keeps catching every refusal, so it is an addition, a minor version ([ADR-013](../../arc42/adr/ADR-013-releases.md)).
- **An attribute on `InvoiceReadError`**, such as `kind`: one class, but a caller tests a value instead of catching a class, and the values are a second list to keep.
- **A class for every refusal** (cut off, two invoices, another filter): no caller tells them apart; the reason names them for a person.

Subclasses for the two refusals, the others staying `InvoiceReadError`.

## Open Questions

- Is an XML embedded under another name than the four of REQ-003-PRS-F007, such as `invoice.xml`, no invoice? **Yes**: what Haflinger takes for the invoice is set by those names, and the reason names the files the PDF holds.
- Is a PDF that can't be read at all no invoice? **No**: a broken PDF may have held one, and the reason says what failed.
