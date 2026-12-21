# Requirement Specifications

REQ-001 is the base spec: the personas, stories and terms, the model of the EN 16931 business terms, and the rules every other spec follows. REQ-002 holds conformance: the official artefacts and test files, the profiles, versions and editions, and validation. REQ-003 and REQ-004 hold the two directions an invoice travels. Every spec has an intended use, user stories, its requirement rules, user requirements (URS, what is needed), product requirements (PRS, what is built, each with a Definition of Done), acceptance criteria, assumptions and open questions (kept when empty), and always shows the current state.

| Spec | Area | Status |
| :- | :- | :- |
| [REQ-001](req-001-core.md) | Core: personas, stories and terms, the model, the rules every spec follows | Baselined |
| [REQ-002](req-002-conformance.md) | Conformance: official artefacts and test files, profiles and versions, validation, the German VAT check | Baselined |
| [REQ-003](req-003-incoming-invoices.md) | Incoming invoices: reading CII, UBL and ZUGFeRD PDFs into the model | Baselined |
| [REQ-004](req-004-outgoing-invoices.md) | Outgoing invoices: writing CII and ZUGFeRD PDFs from the model | Baselined |

Why the specs are cut this way: [ADR-004](../arc42/adr/ADR-004-specs-by-direction.md).

## Reading and writing

- **For any task, read REQ-001 first**, then the spec the map below names.
- **Adopting a new release of KoSIT, CEN or FeRD, or adding a profile:** REQ-002.
- **A new business term:** REQ-001 for the model, then REQ-003 for reading it and REQ-004 for writing it.
- **The map below decides** where a requirement goes, by its main subject. For a subject not yet in it: if one spec uses it, that spec; if several do, the spec where it is maintained; otherwise REQ-001. Add the new entry to the map first.

| Spec | Main subjects |
| :- | :- |
| REQ-001 Core | Business terms and the model; exact values and their only exceptions; outside input in general, its size limit included; refusals and findings as concepts; what the model's terms say beyond themselves, such as a credit note's type codes and XRechnung's Skonto lines in BT-20; the model as data |
| REQ-002 Conformance | Official artefacts; official test files and differences found in them; profiles, versions and editions supported; choosing and running the rule set; findings, Haflinger's own included; the German VAT check |
| REQ-003 Incoming invoices | An invoice received: CII, UBL and PDF input, the choices made in reading, what is read, reported and refused, embedded files |
| REQ-004 Outgoing invoices | An invoice Haflinger produces: target profiles, the choices made in writing, the XML Schema check, ZUGFeRD PDFs, what is handed out and what is refused |

Validation splits along the map: choosing and running the rule set is REQ-002's; what a finding means for an incoming invoice is REQ-003's, for an outgoing one REQ-004's.

## IDs

Requirement, user story and persona IDs always carry the spec's ID: `REQ-003-PRS-F004`, `REQ-001-P1-2`, `REQ-001-P1`, never a bare `PRS-F004`, and each is cited by name, never as a range, so that a search finds every mention. This holds in the specs, the other docs, code comments, tests and commit messages. EN 16931 business terms keep their own IDs (`BT-1`, `BG-23`).

In a spec whose header has a `Next case key`, the cases of a Definition of Done have keys: `D001` in the spec itself, `REQ-003-D001` everywhere else in this repository, `HAFL-REQ-003-D001` outside it. A new case takes the `Next case key`, which then moves up one; a reworded case keeps its key, and a dropped case's key is never given again. The spec names no test: each test names the cases it proves, those for which it would fail if the case broke, in a comment above it (`# REQ-003-D001`), and a case no test can prove is marked "(inspection)" or "(benchmark)" at its end. A spec without a `Next case key` gets keys for all its cases in one change.

The project code is **HAFL**. Outside this repository, IDs carry it: `HAFL-REQ-003-PRS-F004`, or `HAFL-REQ-003` for a whole spec. The code never changes, since other repositories cite it.

## Changes

A **substantive change** adds, removes or rewords a requirement, or changes a term so that a requirement covers other cases; a typo, a link, formatting or clearer wording keeps the meaning and isn't one. A spec's `Date` is the date of its last change.

- **Draft:** edited in place.
- **Baselined, until Haflinger 1.0.0:** still edited in place; a substantive change raises the spec's `Version`. REQ-001 to REQ-004 were baselined on 2026-11-11.
- **From the merge of the 1.0.0 release pull request on** ([ADR-013](../arc42/adr/ADR-013-releases.md)): a substantive change is folded into the body, and a sibling `req-NNN-name.history.md` records the dated reason, most recent first; the `Version` goes up with each entry. A change that keeps the meaning is made in the body only.

From baseline on, requirement IDs are never renumbered or reused: a removed requirement's ID stays retired, as tests, code comments, commit messages and other repositories cite it.
