# Retrospective: the docs lens's second and third runs, 2026-11-27

The second run surveyed all nine records with `--since 352c3b7`, each from the diff since the first run, after its fixes (#84 to #86). The third ran from scratch, all nine records in full, with the records of the earlier runs moved out of the repository's tree, so that no agent read their findings.

## Outcome

| Run | Agents | Tokens | Found | Confirmed |
| :- | -: | -: | -: | -: |
| 2026-11-27-docs, since `352c3b7` | 10 | 0.79M | 1 | 1 |
| 2026-11-27-docs-2, from scratch | 20 | 1.84M | 11 | 7 |

- **Second run:** the one drift was a sentence changed after the review of #86: the deployment view gave the worker's peak on a small invoice, about 180 MiB, as its figure, where the 25.7 MB Peppol invoice takes about 630 MiB. Fixed on `docs/worker-memory`.
- **Third run, none of the first run's findings back:** the fixes held.
- **Third run, one drift in text a fix wrote:** REQ-003-PRS-F007, widened during the review of #84 to refuse only decode parameters "that change its data", where `extract_xml` refuses every parameter but none and a predictor of 1. The spec was narrowed to the code, and the refusal's reason, which said FlateDecode isn't decoded, now names the parameters.
- **Third run, five drifts in text no fix touched**, which the first run missed: the README's limits of validation, `validate`'s and `InvoiceWriteError`'s docstrings, the architecture on who archives the original, and ADR-006 on an incoming ZUGFeRD EN 16931 invoice.
- **Third run, one verdict turned:** that REQ-001-PRS-NF003 doesn't list `check_german_vat`, refuted in the first run and confirmed in the third.
- **Refuted (4):** among them, that a UBL credit note's due date (BT-9) is read from a payment means that reading left out; true, but no spec says where BT-9 comes from, so it isn't a drift.

About 263,000 tokens a confirmed finding in the third run, twice the first run's.

## What changes

- **One full run sees part of what there is:** a survey follows the statements it chooses and reports at most ten, and the third run found five drifts in text the first had read. Full runs are repeated until one finds little that is new.
- **A verifier's verdict isn't stable:** the same question was refuted once and confirmed once. A refuted finding isn't settled; a second run may confirm it.
- **A run after fixes takes the diff:** the second run cost a third of a full run and found the one drift a change had made. It checks the fixes, not what was missed.
- **Fixes are text like any other:** the drift the third run found in a fix came from a sentence widened in review beyond what the code does.
- **A clean run leaves out the earlier runs:** their records, and the scratch files their verifiers left, quote the sentences a survey reads, and an agent that searches the repository finds them.
