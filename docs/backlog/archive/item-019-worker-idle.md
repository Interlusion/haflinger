# ITEM-019: An idle worker ends

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-08: the worker ends once it has had no request for `HAFLINGER_WORKER_IDLE` seconds, by default 300 ([REQ-002-PRS-NF006](../../specs/req-002-conformance.md#req-002-prs-nf006-one-worker-for-each-calling-process)) |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle, 2026-12-08 |
| **Created** | 2026-12-08 |
| **Author** | loxy (drafted with Claude) |

## Summary

The worker process that runs the official rules ends once it has had no request for an idle time, 5 minutes unless the environment variable `HAFLINGER_WORKER_IDLE` sets another, or 0 for none; the next call starts a new one ([REQ-002-PRS-NF006](../../specs/req-002-conformance.md#req-002-prs-nf006-one-worker-for-each-calling-process), [ADR-010](../../arc42/adr/ADR-010-saxon-in-a-worker-process.md)).

## Context / Motivation

- **A worker is kept as long as its calling process lives.** It is started on the first call that needs the official rules and keeps its compiled rule sets, so that later calls take milliseconds instead of a compile ([ADR-010](../../arc42/adr/ADR-010-saxon-in-a-worker-process.md)).
- **Long-lived hosts pay for it while idle.** In Haflinger Saddle the host is a gunicorn web worker of ERPNext: each that ever wrote an e-invoice keeps a worker of about 215 MB (Pss, measured by Haflinger Saddle with haflinger 0.6.0, and here on 2026-12-08), so a bench of 4 web workers needs up to about 900 MB more, though invoices are submitted rarely. ADR-010's reconsideration trigger 3 names this case.
- **Starting again is cheap for a rare call.** Measured on 2026-12-08 (Linux aarch64, Python 3.14): a cold `validate` of KoSIT's 01.01a as XRechnung takes 0.27 s, a cold `write_cii` of it as EN 16931 0.40 s, where a warm worker takes 0.01 s; compiling FeRD's EXTENDED rules takes up to about 1 s (ADR-010).

## Options

- **An idle time, set by an environment variable** (chosen): the helper thread that alone talks to the worker already wakes once a second while it has no request; it ends a worker that has been idle for longer, as `clear_caches` stops one. A variable, as `HAFLINGER_RULES_TIMEOUT` is, suits a setting of the whole process, which a host sets once; tests that need a warm worker set 0.
- **A keyword argument on each call**: the worker belongs to the process, not to a call, and every entry point would carry it.
- **A function to stop the worker**, called by the host: the host would need a timer of its own, which a gunicorn worker doesn't have.

## Open Questions

- The default? **5 minutes**: a burst of invoices, such as a batch of submits, keeps its worker, and an idle host frees its memory soon after.
