# ITEM-016: The model as data and back

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-06: `invoice_to_data` and `invoice_from_data` ([REQ-001-PRS-F009](../../specs/req-001-core.md#req-001-prs-f009-the-model-as-data)) |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle (SADL-ADR-004, SADL-ADR-005), 2026-12-06 |
| **Created** | 2026-12-06 |
| **Author** | loxy (drafted with Claude) |

## Summary

`invoice_to_data(invoice)` turns an `Invoice` into plain data that `json.dumps` takes as it is, and `invoice_from_data(data)` turns such data back into the `Invoice`, refusing anything it doesn't write ([REQ-001-PRS-F009](../../specs/req-001-core.md#req-001-prs-f009-the-model-as-data)).

## Context / Motivation

- **Handing the model between processes.** A caller that reads outside input in a child process, so that a crash or a hostile file stays there, has to hand the model back to its parent. Pickle can run code from the data it loads, and data from a child that read outside input is no safer than the input, so the model goes as plain data.
- **Why in Haflinger.** The model's fields and their types are Haflinger's. A converter a caller writes has to mirror them, both ways, and falls behind with each change of the model; one that follows the fields' type annotations, beside the model, takes a new term in without a change.

## Options

- **Keys by the model's field names**, each group an object, repeated groups lists: the data has the model's shape, and the table of [REQ-001-PRS-F001](../../specs/req-001-core.md#req-001-prs-f001-business-terms) maps each path to its business term.
- **Keys by business term ID**: a field such as `Party.name` holds BT-27 for the seller and BT-44 for the buyer, and many groups (`Identifier`, `AllowanceCharge`) share their fields across terms, so the IDs would need a mapping of their own that mirrors the model again.
- **Numbers as JSON numbers**: most JSON readers make them floats, which lose digits; text keeps them ([REQ-001-PRS-F004](../../specs/req-001-core.md#req-001-prs-f004-exact-values)).

Field names, numbers and dates as text, attachments as Base64 or left out.

## Open Questions

- Should `invoice_from_data` take `null` as a missing term? **No**: `invoice_to_data` leaves a missing term out, and one form for it keeps the reader strict.
- Should an attachment's content be replaced by its size, as the first caller does? **No**: the size isn't a term of the model; a caller that keeps the files apart knows their sizes. `contents="omit"` leaves the content out.
