# ITEM-015: A refusal of its own for a time limit passed

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-06: `TimeLimitError`, a subclass of `InvoiceReadError`, from `validate` and `check_german_vat` ([REQ-002-PRS-NF004](../../specs/req-002-conformance.md#req-002-prs-nf004-time-limit)) and from `extract_xml` and `read_invoice` ([REQ-003-PRS-F007](../../specs/req-003-incoming-invoices.md#req-003-prs-f007-zugferd-pdfs)) |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle (SADL-REQ-003-PRS-F008), 2026-12-06 |
| **Created** | 2026-12-06 |
| **Author** | loxy (drafted with Claude) |

## Summary

`TimeLimitError`, a subclass of `InvoiceReadError`, wherever reading or validating stops because Haflinger's own time limit has passed: the official rules not ending within `timeout` in `validate` and `check_german_vat`, and looking for the invoice in a PDF taking more than 3 s in `haflinger.pdf.extract_xml` and `read_invoice`.

## Context / Motivation

- **What a caller sees today.** A time limit passed raises the same `InvoiceReadError` as input that can't be read ([REQ-002-PRS-NF004](../../specs/req-002-conformance.md#req-002-prs-nf004-time-limit), [REQ-003-PRS-F007](../../specs/req-003-incoming-invoices.md#req-003-prs-f007-zugferd-pdfs)).
- **Why the difference matters.** A time limit passed is no verdict on the invoice: the rules take seconds on a large invoice, longer on a busy machine, and the same invoice may validate on a later try. A caller retries it, or shows it as such, only when it can tell it from a refusal of the input.
- **The PDF's 3 s.** Looking for the invoice takes milliseconds: a plain PDF of 60 MB, scanned pages, took 12 to 41 ms on the development machine, with 30 to 2,000 pages. The limit stops hostile or malformed PDFs, so a scan doesn't reach it in practice; the class is the same there, so that one rule holds: a time limit passed is a `TimeLimitError`.

## Options

- **A subclass of `InvoiceReadError`**, as `NoInvoiceError` and `InputTooLargeError` ([ITEM-014](item-014-read-error-kinds.md)): code catching `InvoiceReadError` is unchanged.
- **Also for writing**: `write_cii` and `embed` refuse a time limit passed with `InvoiceWriteError`; a class for both would subclass both. No caller has asked: writing runs on the caller's own invoices.

A subclass of `InvoiceReadError`, for reading and validating.

## Open Questions

- Is a worker that dies, can't be started or doesn't stop a time limit passed? **No**: no limit of the call passed, though the worker's stop waits 10 s; it stays `InvoiceReadError`.
- Is a call that waits behind another thread's call past its own `timeout` one? **Yes**: its time limit passed, while the other call's rules ran.
