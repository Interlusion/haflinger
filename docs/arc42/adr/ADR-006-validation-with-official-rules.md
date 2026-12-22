# ADR-006: Validation with official rules

| Meta | Value |
| :- | :- |
| **Status** | Accepted |
| **Date** | 2026-12-22 |
| **Author** | loxy (drafted with Claude) |

## Context

The business rules of EN 16931 and of each CIUS and profile are published as Schematron, compiled to XSLT 2 and 3: CEN's EN 16931 rules for CII and UBL, KoSIT's XRechnung rules (which include Peppol rules), the Factur-X rules per profile, Peppol BIS. KoSIT's validator configuration bundles CEN's and KoSIT's, with a scenario file that picks the rules for an invoice and lowers some rule levels (for example `CII-SR-475` and `CII-SR-476`, whose context is wrong in CEN 1.3.16).

In Python, only Saxon runs XSLT 3: `saxonche`, the C build of Saxon's Home Edition. Its Home Edition can't check XML Schemas. What was measured on 2026-10-30:

- All 66 files of the KoSIT test suite pass the EN 16931 and XRechnung rules; a total changed by one cent fails `BR-CO-15` and `BR-CO-16`.
- CEN's per-rule unit tests: 1,131 of 1,131 met with the rules of their own release, both for 1.3.17 and for 1.3.16, the release KoSIT bundles; 1.3.17's tests against 1.3.16's rules met only 1,066, all 65 misses in rules that changed between the two.
- Compiling the stylesheets takes 0.5 s once per process; validating an invoice 7 ms; the 25.7 MB Peppol invoice 6.7 s.
- Passing Saxon a tree re-serialised by ElementTree made valid files fail `PEPPOL-EN16931-R008` (20 of the 86 in the KoSIT suite, re-measured on 2026-10-31): ElementTree writes its own namespace prefixes (`ns1:`), and the rule exempts the empty `ram:ApplicableHeaderTradeDelivery` by its prefixed name. Re-serialising also drops comments.
- Over the ZUGFeRD corpus, most failures of files filed as correct were the wrong rules for the file: XRechnung 1.2 and 2.1 checked with 3.0 rules, MINIMUM, BASIC WL and EXTENDED checked with EN 16931 rules, code-list values since removed.
- `saxonche` 13.1.1: wheels of about 38 MB (about 105 MB installed) for Linux with glibc ≥ 2.24 (x86_64, aarch64), macOS and Windows; none for musl (Alpine), no source distribution; the package metadata names no licence.

Written invoices also need their XML Schema checked; the rules assume a schema-valid document.

## Decision

Invoices are validated with the official Schematron rules, chosen per invoice and run unchanged with `saxonche`, after an XML Schema check with `lxml`.

- **The official Schematron stylesheets run unchanged with `saxonche`**, at runtime, for incoming and outgoing invoices, in a worker process ([ADR-010](ADR-010-saxon-in-a-worker-process.md)). Haflinger reimplements no rule ([ADR-003](ADR-003-integrate-dont-implement.md)).
- **The rule set is chosen per invoice**, like the scenarios of KoSIT's validator: by syntax from the root element, then by profile and version from BT-24; for ZUGFeRD MINIMUM, BASIC WL, BASIC and EXTENDED the Factur-X rules of the profile, while ZUGFeRD EN 16931, whose BT-24 is EN 16931's own, gets CEN's rules, as in KoSIT's scenarios; FeRD's rules of EN 16931 run on invoices Haflinger writes (below). The table of supported profiles and versions belongs to REQ-002. An invoice whose profile has no rule set of its own is checked with CEN's EN 16931 rules for its syntax and gets a Haflinger warning that says so (REQ-002); it is never silently checked with rules it doesn't claim. The German VAT check that [ADR-014](ADR-014-german-vat-checks.md) decides is apart from validation: the caller asks it what §14 UStG requires, and it runs some of KoSIT's German rules on any invoice.
- **Haflinger compiles FeRD's Schematron itself**, with SchXslt 1.10.1, the compiler KoSIT uses for CEN's rules, on first use in a process: FeRD's rights of use cover its Schematron but not the XSLT compiled from it. Measured on 2026-11-01: from 0.09 s for MINIMUM to 1.05 s for EXTENDED, where KoSIT's precompiled scenarios take 0.17–0.29 s, and the same findings as FeRD's XSLT on FeRD's samples and on some 700 edited copies of them.
- **An invoice Haflinger writes for the profile EN 16931 gets FeRD's Factur-X EN 16931 rules as well as CEN's**: the PDF `embed` writes declares that Factur-X profile, and FeRD's rules check more than CEN's, such as BT-24 exactly as written.
- **KoSIT's rule levels apply**: the levels its scenario file sets override the stylesheets' own.
- **Saxon gets the document as received**, after `defusedxml` has rejected DTDs and entities in it: the original bytes decoded in Python by the encoding `defusedxml` accepted, as text, never a re-serialised tree and never a file. Decoded in Python, the document reaches Saxon with exactly the characters the reader sees; a file would put outside input on disk, which REQ-001-PRS-NF001 forbids, and a killed worker would leave it behind. A byte order mark that contradicts the encoding declaration is refused, as XML 1.0 requires, so that no two parsers can decode the document differently.
- **Saxon opens only local files** (its `allowedProtocols` set to `file`): the stylesheets read their code lists and texts from the vendored files, and nothing else; a second barrier behind `defusedxml`, as Saxonica recommends for SaxonC.
- **Saxon parses within the XML Schema check's limits, as KoSIT's validator does**: SaxonC parses with the JDK's strict limits, 100 levels and 200 attributes an element, which Haflinger sets through Saxon's parser properties to 2,048 levels, where libxml2 and so the XML Schema check stop, and to 10,000 attributes, Java's default, which KoSIT's validator has; so a schema-valid UBL invoice with a deep or wide extension gets the rules, not `HAFL-RULES`. Saxon keeps a depth limit, as without one it builds a wrong tree beyond 32,767 levels, and the rules also run without the XML Schema check, on CEN's unit tests, which are fragments rather than whole invoices (REQ-002-PRS-F011); an invoice to validate or a written one passes libxml2's check, and its 2,048 levels, first.
- **Findings** carry rule ID, flag, location and text; `fatal` and `error` make an invoice invalid. When the official rules themselves fail inside Saxon on a schema-valid invoice (a value a stylesheet expects once occurs twice), that is a `HAFL-RULES` finding with flag `fatal`, not a refusal, as KoSIT's validator records a processing error and rejects the invoice.
- **Each stylesheet is compiled once per process** and reused.
- **The XML Schema check runs with `lxml`**: on an incoming invoice first, as KoSIT's scenarios do (CII against CII D16B, UBL against UBL 2.1, Factur-X MINIMUM, BASIC WL, BASIC and EXTENDED against FeRD's schema of the profile), each violation a `HAFL-XSD` finding and the rules run only on a schema-valid invoice; on an invoice Haflinger writes too, before the rules, which run only when it passes. Checking the 25.7 MB Peppol invoice written as CII took 0.13 s with `lxml` 6.1.3 and 10 s with `xmlschema` (pure Python); `lxml` is BSD-3-Clause, has wheels for every platform `saxonche` has and for musl, and comes with the `pdf` extra anyway. lxml thereby parses outside input, always after `defusedxml`'s check and with entities, DTDs and the network off ([ADR-002](ADR-002-toolchain.md)). An incoming invoice is checked as the text decoded for Saxon, not the raw bytes: libxml2 knows other encodings than Python (it refuses `cp437`, which Python accepts), and the schema, the rules and the reader then see the same characters. A written invoice is checked as bytes, as a recipient's parser reads it, so that Haflinger hands out no document a recipient can't parse.
- **On hostile input the official rules take minutes.** Some grow with the square of what they count: they compute each finding's location with `xsl:number`, which counts the sibling elements before it, and CEN's `UBL-SR-44` compares every `cbc:PaymentID` with every one before it. `validate` refuses the cheapest shapes before the rules run (REQ-002-PRS-F001); no list of refusals can be complete, so no further ones are added, and [ADR-010](ADR-010-saxon-in-a-worker-process.md) bounds the time instead, killing the worker when a call's time limit passes (REQ-002-PRS-NF004). The measurements are in REQ-002's assumptions.

## Alternatives Considered

### Alternative 1: KoSIT's validator (Java) at runtime

**Rejected because**: a JVM next to the host application. It runs as an oracle in CI instead: with the same release of KoSIT's configuration, it gives the same findings as Haflinger over KoSIT's test suite and the invoices written from it (REQ-002).

### Alternative 2: The rules reimplemented in Python

**Rejected because**: hundreds of rules, changed several times a year by their owners; every divergence would be a defect found late ([ADR-003](ADR-003-integrate-dont-implement.md)).

### Alternative 3: lxml's ISO Schematron

**Rejected because**: XSLT 1 only; the official rules need XSLT 2 or 3.

### Alternative 4: Validation in CI only

**Rejected because**: incoming invoices are validated when they arrive, not when Haflinger is built.

### Alternative 5: Xee (Rust, MIT) instead of Saxon

Small, MIT-licensed and buildable for every platform, musl included: it would remove Saxon's size, licence question and missing wheels.

**Rejected for now because** (as of 2026-10-31, commit `200b1e3`): its XSLT 3.0 is incomplete by its own account ("XSLT support is decidedly partial now"), it has no public XSLT API even in Rust, no Python binding, and its XSLT conformance tests don't run yet; its XPath 3.1 is nearly complete, but the official rules are XSLT. It replaces Saxon once a maintained Python binding runs the official stylesheets with the same findings on the official test files (trigger 2).

## Consequences

### Positive

- Validation is the official rules' verdict, by construction; adopting a release is a version bump and a test run.
- Fast enough for every real invoice, large ones included.

### Negative

- About 105 MB of native code in the host's environment, and no wheels for musl-based images.
- No time bound on hostile input within Saxon: a crafted invoice of a few MB runs the rules for minutes, which only a worker process that can be killed bounds ([ADR-010](ADR-010-saxon-in-a-worker-process.md)).
- The licence of `saxonche` doesn't block Haflinger's releases, which ship none of its files ([ADR-009](ADR-009-licences-and-name.md)); beside the GPL-3.0 app, Saxonica neither allows nor forbids it in the app's process, which [ADR-010](ADR-010-saxon-in-a-worker-process.md) answers with a worker process.
- Haflinger has to maintain the choice of rule set and KoSIT's rule levels as glue.

## Reconsideration Triggers

1. Saxon's licence or packaging changes, or a platform Haflinger must support has no wheel.
2. A Python engine runs the official stylesheets without Saxon.
3. KoSIT's or FeRD's validator becomes available without a JVM.

## Compliance

- The official stylesheets SHALL run unchanged; a change SHALL come from a new upstream release ([ADR-008](ADR-008-vendoring-official-files.md)).
- Saxon SHALL receive the document as received, decoded in memory, after the `defusedxml` check.
- An invoice SHALL be validated with the rule set its syntax, profile and version call for; only an invoice whose profile has none gets CEN's EN 16931 rules, with the warning that says so.

## References

- Affects: arc42 [§4](../README.md#4-solution-strategy), [§5](../README.md#5-building-block-view), [§6](../README.md#6-runtime-view), [§7](../README.md#7-deployment-view), [§8](../README.md#8-cross-cutting-concepts), [§10](../README.md#10-quality-requirements), [§11](../README.md#11-risks-and-technical-debt)
- [ADR-003](ADR-003-integrate-dont-implement.md), [ADR-008](ADR-008-vendoring-official-files.md), [ADR-009](ADR-009-licences-and-name.md), [ADR-010](ADR-010-saxon-in-a-worker-process.md)
- [Xee](https://github.com/Paligo/xee), an XPath and XSLT engine in Rust
- [itplr-kosit/validator-configuration-xrechnung](https://github.com/itplr-kosit/validator-configuration-xrechnung), [ConnectingEurope/eInvoicing-EN16931](https://github.com/ConnectingEurope/eInvoicing-EN16931)
