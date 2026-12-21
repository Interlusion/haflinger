# AGENTS.md

Instructions for coding agents working on Haflinger. `CLAUDE.md` imports this file; edit the rules here.

## Project

Haflinger: e-invoicing in Python (ZUGFeRD, XRechnung, Peppol). A library with one model of the EN 16931 business terms, read from CII, UBL and ZUGFeRD PDFs, validated with the official rules, written as CII and ZUGFeRD PDFs. Its first user is Haflinger Saddle, an ERPNext app in its own repository. See `README.md` and the [architecture](docs/arc42/README.md).

## Rules

- **This repository is the library.** Anything about ERPNext (mapping its documents, print formats, the review flow) belongs to the app, in its own repository; the library imports no Frappe or ERPNext code ([ADR-001](docs/arc42/adr/ADR-001-library-and-app.md)).
- **Incoming invoices are outside input.** XML is parsed with `defusedxml`: no DTDs, no entities, no network access.
- **Amounts are `Decimal`, exactly as written.** No floats, no rounding on reading or writing.
- **Integrate, don't implement.** No business rule is reimplemented where an official Schematron covers it; official artefacts run unchanged ([ADR-003](docs/arc42/adr/ADR-003-integrate-dont-implement.md)).
- **Vendored files stay byte for byte.** Official artefacts and test files are pinned to a release, with a provenance README, and never edited ([ADR-008](docs/arc42/adr/ADR-008-vendoring-official-files.md)); updating them: [development guide](docs/guides/development.md#updating-official-files).
- **Official test files are the reference.** Behaviour against them is tested; a file is never edited to make a test pass. Where an official file looks wrong, the test records the exception with a reason.
- The project is **Haflinger** in prose, `haflinger` as an identifier (package, repository), `HAFLINGER_` for variables.
- The names "ERPNext" and "Frappe" don't go into the project or package name (Frappe's trademark policy); descriptions may say "for ERPNext".
- Nothing specific to one company goes into this repository: examples use placeholders such as `Example GmbH`.

## Docs

Start at `docs/README.md`. The specs in `docs/specs/` are the contract: a new business term or a changed behaviour starts there, then tests, then code. Read REQ-001 first, then the spec the placement map in the [specs index](docs/specs/README.md) names. Decisions are ADRs in `docs/arc42/adr/`. How an ADR or a spec changes, before Haflinger 1.0.0 and after, with its date and version: the [ADR index](docs/arc42/adr/README.md) and the [specs index](docs/specs/README.md#changes); requirement IDs are never renumbered or reused.

- **Tests first** where a spec's Definition of Done describes the behaviour: write the failing test from it, run it red, then write the code. Commit the tests before the code (`test:` then `feat:`).
- Write requirement IDs in full (`REQ-003-PRS-F004`, not `PRS-F004`) and each by name, never as a range, and business terms by their EN 16931 ID (`BT-110`, `BG-23`).
- In a spec whose Definition of Done cases have keys, a test names the cases it proves in a comment above it (`# REQ-003-D042`), and the spec names no test ([specs index](docs/specs/README.md#ids)).
- Outside this repository, Haflinger's IDs carry its project code, `HAFL-ADR-010`, as requirement IDs do ([ADR-004](docs/arc42/adr/ADR-004-specs-by-direction.md)). Haflinger knows next to nothing of its callers; where it names a document of Haflinger Saddle, it writes Saddle's project code, `SADL-ITEM-002`, without a link.
- **Analyses are temporary.** `docs/analysis/analysis-NNN-*.md` hold explorations and spike results; once their findings are carried into ADRs, specs, guides or the backlog, they move to `docs/analysis/archive/`. ADRs, specs and guides never link to an analysis: they state the facts they rely on.

## Conventions

- Conventional Commits: `feat`, `fix`, `docs`, `ci`, `chore`, `refactor`, `test`.
- A change a caller notices adds its entry under "Unreleased" in `CHANGELOG.md`; releases follow the [releasing guide](docs/guides/releasing.md) ([ADR-013](docs/arc42/adr/ADR-013-releases.md)).
- Keep scripts and agents off `api.github.com`: use `git ls-remote`, `raw.githubusercontent.com`, `releases.atom`. The two exceptions are CI's coverage comment and the release's GitHub Release, with the workflow's token.
- Markdown: one line per paragraph, no hard wrapping. `mdformat` formats it (config in `.mdformat.toml`). The links of the README and `CHANGELOG.md` are absolute (`https://github.com/Interlusion/haflinger/blob/main/<path>`), as PyPI shows the README and a GitHub Release a changelog section; everywhere else they are relative. In the changelog, names go in backticks, so that no `@name` notifies anyone.
- Checks: `uv run ruff check`, `uv run ruff format --check`, `uv run mdformat --check .`, `uv run basedpyright`, `uv run pytest`, and with Docker `scripts/check-links.sh`, `scripts/check-workflows.sh` and `scripts/check-secrets.sh`, and for a change to `haflinger.pdf` `HAFLINGER_VERAPDF="$PWD/scripts/verapdf.sh" uv run pytest` ([development guide](docs/guides/development.md)).
- Commit or push only when the maintainer asks.
