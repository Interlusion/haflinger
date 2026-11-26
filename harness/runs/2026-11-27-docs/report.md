# Docs lens: 2026-11-27-docs

| Kind | Found | Confirmed |
| :- | -: | -: |
| drift | 1 | 1 |
| all | 1 | 1 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `docs/arc42/README.md:7. Deployment view` |  | The deployment view, as changed in e8d726d, says the worker uses about 180 MiB at its peak as the benchmark measures it. But scripts/benchmark.py reports the worker's peak only for validating the 25.7 MB and 61.1 MB Peppol invoices, and there the worker's peak grows with the invoice to several times that figure; about 180 MiB is the worker's size on a small invoice. | In docs/arc42/README.md §7, say what the figure is and that it grows with the invoice: "...and keeps it: about 180 MiB with a rule set compiled, after a small invoice; validating a large one takes more, as the benchmark's rows for the 25.7 MB and 61.1 MB Peppol invoices show (the worker's peak memory), and the worker keeps what it took...". Alternatively, give the benchmark's worker figure for the 61.1 MB invoice from a run on the real corpus, stating which invoice it belongs to. |

## Proposal (0)

