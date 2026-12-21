# REQ-002: Haflinger Conformance — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 0.29 |
| **Date** | 2026-12-21 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

Which official rules an invoice is checked against, and how Haflinger shows that it follows them. This spec holds validation (choosing and running the official rule set for an invoice, and the findings, Haflinger's own included), the profiles, versions and editions Haflinger supports, and how the official test files are used. It also holds the German VAT check: what §14(4) UStG asks of an invoice that German invoicing law governs, checked with KoSIT's German rules on any profile ([ADR-014](../arc42/adr/ADR-014-german-vat-checks.md)). Incoming invoices (REQ-003) and outgoing invoices (REQ-004) say what a finding means for them.

Out of scope: Peppol BIS rules beyond those XRechnung includes; PDF/A conformance of a PDF itself; the invoicing law of other member states, and deciding which state's law governs an invoice (the caller).

Read [REQ-001](req-001-core.md) first: it holds the personas, stories and terms, and the rules every spec follows.

Key constraints: the official rules run unchanged, with Saxon ([ADR-006](../arc42/adr/ADR-006-validation-with-official-rules.md)), in a worker process ([ADR-010](../arc42/adr/ADR-010-saxon-in-a-worker-process.md)); the German VAT check runs KoSIT's German rules on any invoice, with three rules of Haflinger's own ([ADR-014](../arc42/adr/ADR-014-german-vat-checks.md)); official artefacts and test files are vendored, pinned and unchanged ([ADR-008](../arc42/adr/ADR-008-vendoring-official-files.md)).

## User Stories

The personas are [REQ-001's](req-001-core.md#personas).

- REQ-002-P1-1. As the operator, I need an invoice judged with the official rules, as the official validators judge it, and told where Haflinger couldn't run a profile's own rules, so that what Haflinger accepts the authorities and my customers accept too.
- REQ-002-P1-2. As the operator, I need to know where an invoice that German invoicing law governs lacks what §14(4) UStG asks for, also when it isn't an XRechnung invoice, so that I neither send one nor deduct input VAT from one that the tax office wouldn't accept.
- REQ-002-P2-1. As the maintainer, I need to adopt a new release of the rules or test files in one step and see from the tests what changed.
- REQ-002-P3-1. As the integrator, I need each failed rule reported with its ID and text, so that I can show it to a person or act on it.
- REQ-002-P3-2. As the integrator, I need validation to end within a time I set and to leave my process alone, so that a hostile invoice can't hold or crash the host that validates it.
- REQ-002-P3-3. As the integrator, I need each finding to name the business terms it concerns, so that I can show it beside my own field for that term without knowing CII's and UBL's paths.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea

## URS — Functional

#### REQ-002-URS-F001: The official verdict

**Description**: Validation SHALL report the rules the official rule set finds failed for an invoice, at the levels the official configuration sets, and besides them only the Haflinger findings this spec defines.

**Related User Stories**: REQ-002-P1-1 | **Rationale**: [ADR-003](../arc42/adr/ADR-003-integrate-dont-implement.md). Haflinger's own findings say what the official rules can't: that a profile's rules weren't run, or that a value couldn't be read or written.

#### REQ-002-URS-F002: The rules the invoice claims

**Description**: Validation SHALL check each invoice against the rule set of its syntax and profile.

**Related User Stories**: REQ-002-P1-1 | **Rationale**: Checking a ZUGFeRD MINIMUM invoice with the EN 16931 rules, or an XRechnung 2.1 invoice with the 3.0 rules, reports failures that aren't there. The German VAT check (REQ-002-URS-F005) is apart from validation: it answers what German law asks, not what the profile does.

#### REQ-002-URS-F003: Findings that can be acted on

**Description**: Each failed rule SHALL be reported with its ID, its seriousness, where in the invoice it failed, and the rule's text.

**Related User Stories**: REQ-002-P3-1

#### REQ-002-URS-F004: One edition at a time

**Description**: An invoice SHALL be handled only under the EN 16931 edition it follows, never as another one.

**Related User Stories**: REQ-002-P1-1 | **Rationale**: Both editions are in use until March 2029 ([ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md)).

#### REQ-002-URS-F005: What German invoicing law asks

**Description**: On the caller's request, Haflinger SHALL check an invoice that German invoicing law governs for what §14(4) UStG asks of it beyond the rules of its profile, with the official rules that check it, and SHALL state what the check doesn't cover.

**Related User Stories**: REQ-002-P1-2 | **Rationale**: [ADR-014](../arc42/adr/ADR-014-german-vat-checks.md). KoSIT's German rules run in validation only where BT-24 names XRechnung, so an invoice between businesses gets none; input VAT is deductible only from an invoice that holds what §14 UStG asks (§15(1) no. 1 UStG). Which state's invoicing law governs an invoice follows the place of supply, which the invoice doesn't show; the caller knows.

#### REQ-002-URS-F006: Findings by term

**Description**: Each finding SHALL name the business terms it concerns, where Haflinger can tell them.

**Related User Stories**: REQ-002-P3-3 | **Rationale**: Which element of CII or UBL gives which term is format knowledge, which belongs in the library ([ADR-001](../arc42/adr/ADR-001-library-and-app.md)); a caller that shows findings beside its own fields would otherwise need both syntaxes' paths.

## URS — Non-Functional

#### REQ-002-URS-NF001: Checked against the official test files

**Description**: Haflinger's behaviour SHALL be tested against the official test files, unchanged. Test files published with a set of rules (KoSIT's test suite with KoSIT's configuration, CEN's unit tests with CEN's rules) SHALL come from the release of the rules in use.

**Related User Stories**: REQ-002-P2-1 | **Rationale**: Rules and tests from different releases look like defects ([ADR-008](../arc42/adr/ADR-008-vendoring-official-files.md)). The ZUGFeRD corpus belongs to no release of rules.

#### REQ-002-URS-NF002: Offline

**Description**: Validation and the German VAT check SHALL need no network access and SHALL fetch no artefact at install or run time.

**Related User Stories**: REQ-002-P1-1

#### REQ-002-URS-NF003: Fast enough for every invoice

**Description**: Validation and the German VAT check SHALL be fast enough that a caller can check every invoice it receives or sends: well under a second for a usual invoice, under a minute for one of tens of megabytes.

**Related User Stories**: REQ-002-P1-1 | **Rationale**: If validation were slow, callers would skip it, and an invoice nobody checked could reach the books or a customer. Whether a caller validates large invoices in a background job is its own choice.

#### REQ-002-URS-NF004: Bounded time

**Description**: Validation and the German VAT check SHALL end within a time limit the caller can set, on any input.

**Related User Stories**: REQ-002-P3-2 | **Rationale**: On hostile input the official rules take minutes, and no list of refusals can catch every such input (see the assumptions).

#### REQ-002-URS-NF005: The caller's process kept apart

**Description**: The engine that runs the official rules SHALL NOT run in the caller's process: a crash of it or a time limit passed SHALL NOT end or hold the caller's process.

**Related User Stories**: REQ-002-P3-2 | **Rationale**: Saxon is native code, and a crash in it ends the process it runs in, and Saxonica leaves open whether the GPL-3.0 ERPNext app may load it into its own process ([ADR-010](../arc42/adr/ADR-010-saxon-in-a-worker-process.md)).

## PRS — Functional

#### REQ-002-PRS-F001: One entry point

**Description**:

- **Validate**: `haflinger.validate(data: bytes, *, max_size: int = …, timeout: float = …) -> tuple[Finding, ...]` SHALL validate a CII or UBL invoice with the rule set of REQ-002-PRS-F003 and return its findings.
- **Refusals**: `haflinger.validate` SHALL raise `haflinger.InvoiceReadError`, and no other exception, with a reason that names the problem, when the input:
  - isn't `bytes` (the reason names its type);
  - is not well-formed XML, which includes a byte order mark that contradicts the encoding declaration and an encoding Python doesn't know ([REQ-003-PRS-F006](req-003-incoming-invoices.md#req-003-prs-f006-refusals)); for a PDF the reason says to extract its XML first (REQ-003-PRS-F007);
  - contains a document type or entity declaration (REQ-001-PRS-NF001);
  - has a root element that is neither a CII invoice nor a UBL invoice or credit note;
  - follows an edition other than 2017 (REQ-002-PRS-F009);
  - is larger than `max_size` (REQ-001-PRS-NF003);
  - holds more than 1,000 empty elements (no child element, no text but whitespace): every one fails `PEPPOL-EN16931-R008`, and the rules would take minutes over thousands of them (see the assumptions); real invoices hold none or a few;
  - holds empty elements whose locations (REQ-002-PRS-F002) total more than 10,000,000 characters: each step of a location names its element's namespace, so that a few hundred empty elements nested deep in a long namespace give findings that take gigabytes in the worker and the caller (229 million characters of locations, 1.7 GB in the worker, for an invoice of 35 kB, measured on 2026-11-17); the locations of a real invoice's empty elements total a few thousand characters at most;
  - holds a number of more than 1,000 digits, whose arithmetic in the rules grows with the square of its length (minutes for one of a megabyte); real amounts have fewer than 20;
  - holds a telephone number (`ram:CompleteNumber`, `cbc:Telephone`) of more than 100 characters: XRechnung's `BR-DE-27` checks it with a pattern whose time grows with the square of the length (36 s for 8,000 characters); real numbers have fewer than 40.
- **Findings**: A value the rules find wrong is a finding, not a refusal, and so is a failure of the rules themselves on an invoice that passed the XML Schema (`HAFL-RULES`, REQ-002-PRS-F010).
- **Time and worker**: Rules that don't end within `timeout` raise `InvoiceReadError`'s subclass `TimeLimitError`, and a worker that dies and a `timeout` that isn't valid raise `InvoiceReadError` too (REQ-002-PRS-NF004, REQ-002-PRS-NF005).

**Related URS**: REQ-002-URS-F001

**Definition of Done**:

- Validate: a test validates a CII file of the KoSIT suite
- Validate: a test validates a UBL file of the KoSIT suite
- Refusals: one test per refusal
- Refusals: a `str` for the type: refused
- Refusals: a `memoryview` for the type: refused
- Refusals: a UTF-8 byte order mark with `encoding="ISO-8859-1"`: refused
- Refusals: empty elements, the limit itself: validated
- Refusals: empty elements, far beyond the limit: refused within a second
- Refusals: the locations of empty elements, the limit itself: validated
- Refusals: the locations of empty elements, far beyond the limit: refused within a second
- Refusals: digits, the limit itself: validated
- Refusals: digits, far beyond the limit: refused within a second
- Refusals: telephone numbers, the limit itself: validated
- Refusals: telephone numbers, far beyond the limit: refused within a second
- The rest is covered by REQ-002-PRS-F006

#### REQ-002-PRS-F002: Findings

**Description**:

- **Fields**: A `Finding` SHALL carry:
  - `rule`: the rule's ID, e.g. `BR-CO-15`; empty where the rule set gives none, as FeRD's reports of elements a profile doesn't use;
  - `flag`: `fatal`, `error`, `warning` or `information`; `error` where the rule set gives none or another;
  - `location`: where in the invoice:
    - an XPath from the document's root that selects the element, each step written as XPath 3.0's `Q{namespace}name[position]`, as the official rules give it, so that it needs no prefixes declared;
    - `line n` where the XML Schema check names no element, or one Haflinger can't tell from its siblings;
  - `text`: the rule's text;
  - and `terms`: the business terms it concerns (REQ-002-PRS-F016).
- **Flag type**: `haflinger.Flag` SHALL be the type of `flag`.
- **Verdict**: An invoice SHALL count as valid when no finding has the flag `fatal` or `error`, and `haflinger.is_valid(findings: Iterable[Finding]) -> bool` SHALL apply this rule to the findings of `validate`. It judges the rules that ran: a `HAFL-PROFILE` warning (REQ-002-PRS-F004) says the profile's own rules didn't, and the invoice counts as valid against CEN's EN 16931 rules alone.
- **Reading and writing**: Reading's findings are no verdict (REQ-003-PRS-F008), and an `InvoiceWriteError` is a refusal whatever findings it holds (REQ-004-PRS-F001).

**Related URS**: REQ-002-URS-F003 | **Rationale**: Each caller would otherwise write the rule again ([ADR-012](../arc42/adr/ADR-012-public-api.md)).

**Definition of Done**:

- Fields; Verdict: a test changes BT-112 of KoSIT case 01.01a by one cent and gets findings `BR-CO-15` and `BR-CO-16` with flag `fatal`, a location and the rules' texts, which `is_valid` calls invalid
- Fields: in a CII invoice, the location of a rule's finding selects the element it names, and only that one
- Fields: in a CII invoice, the location of each of Haflinger's own findings (REQ-002-PRS-F010) selects the element it names, and only that one
- Fields: in a UBL invoice, the location of a rule's finding selects the element it names, and only that one
- Fields: in a UBL invoice, the location of each of Haflinger's own findings (REQ-002-PRS-F010) selects the element it names, and only that one
- Fields: the location of a finding on an element in no namespace selects that element, and only that one
- Verdict: `is_valid` calls findings valid that hold only warnings and information, given as a tuple, a list or a generator
- Verdict: `is_valid` calls findings valid that hold no finding, given as a tuple, a list or a generator
- Verdict: `is_valid` calls findings invalid that hold one `fatal`, given as a tuple, a list or a generator
- Verdict: `is_valid` calls findings invalid that hold one `error`, given as a tuple, a list or a generator

#### REQ-002-PRS-F003: Rule sets

**Description**:

- **Choice**: The rule set SHALL be chosen by the invoice's syntax and its specification identifier (BT-24) exactly as written, whitespace included, as KoSIT's scenarios match it, from this table.
- **Spellings**: The alternative spellings, used by ZUGFeRD 2.0 and by some producers, SHALL select the same rule set as the row's identifier; no other identifier SHALL.

| Profile | BT-24 | Alternative spellings | Syntax | Rule set |
| :- | :- | :- | :- | :- |
| EN 16931, also Factur-X / ZUGFeRD EN 16931 | `urn:cen.eu:en16931:2017` |  | CII, UBL | CEN's EN 16931 rules for the syntax |
| XRechnung 3.0 | `urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0` |  | CII, UBL | CEN's EN 16931 rules and KoSIT's XRechnung 3.0 rules for the syntax |
| XRechnung 3.0 extension | `urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0#conformant#urn:xeinkauf.de:kosit:extension:xrechnung_3.0` |  | CII, UBL invoice | The rules KoSIT's scenario for the extension names; KoSIT has none for a UBL credit note |
| XRechnung 3.0 CVD (Clean Vehicles Directive) | `urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0#compliant#urn:xeinkauf.de:kosit:xrechnung:cvd_0.9` |  | CII, UBL | The rules KoSIT's scenario for CVD names |
| Factur-X / ZUGFeRD MINIMUM | `urn:factur-x.eu:1p0:minimum` | `urn:zugferd.de:2p0:minimum` | CII | The Factur-X rules of the profile |
| Factur-X / ZUGFeRD BASIC WL | `urn:factur-x.eu:1p0:basicwl` | `urn:zugferd.de:2p0:basicwl` | CII | The Factur-X rules of the profile |
| Factur-X / ZUGFeRD BASIC | `urn:cen.eu:en16931:2017#compliant#urn:factur-x.eu:1p0:basic` | `urn:cen.eu:en16931:2017#compliant#urn:zugferd.de:2p0:basic`, `urn:cen.eu:en16931:2017:compliant:factur-x.eu:1p0:basic` | CII | The Factur-X rules of the profile |
| Factur-X / ZUGFeRD EXTENDED | `urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended` | `urn:cen.eu:en16931:2017#conformant#urn:zugferd.de:2p0:extended`, `urn:cen.eu:en16931:2017:compliant:factur-x.eu:1p0:extended` | CII | The Factur-X rules of the profile |

- **Comparison**: A comment or a processing instruction inside BT-24, or an element, splits its text into pieces, and KoSIT's scenarios compare it in one of two ways; the identifiers of each row SHALL be compared as its scenario compares them.
  - For XRechnung 3.0, its extension and CVD in a UBL invoice, the scenarios compare BT-24's whole text, comments and processing instructions left out (XPath's string value);
  - for every other row, the scenarios compare each piece on its own (each text node), so that `urn:cen.eu:en16931:2017<!-- a comment -->` in a CII invoice names EN 16931, and `urn:cen.eu:<!-- a comment -->en16931:2017` names no profile.
  - KoSIT's scenarios have no Factur-X rows: theirs are compared as KoSIT compares the other CII rows, and count only where no other row matches, so that a BT-24 naming XRechnung 3.0 and a Factur-X profile gets XRechnung's rules, as in KoSIT's validator.
- **Several elements**: Every BT-24 element of the invoice counts, a second one too.
- **No profile**: A BT-24 whose pieces or whole text match the identifiers of no row, or of more than one, names no profile (REQ-002-PRS-F004), as KoSIT's validator then chooses no scenario.

**Related URS**: REQ-002-URS-F002 | **Rationale**: ZUGFeRD 2.0's spellings get today's Factur-X rules, because Factur-X 1.0 continues the same profiles. The Factur-X rules are FeRD's, from its ZUGFeRD package, which is technically identical to FNFE-MPE's Factur-X package. A comment inside BT-24 is rare, but compared any other way, it can make Haflinger run another profile's rules than KoSIT's validator does, which can turn its verdict.

**Definition of Done**:

- Choice: a test per row checks that its rule set ran (by the rule IDs in its findings, or by a deliberately broken copy failing a rule of that set), with an official test file of that profile where one is vendored, otherwise with a copy of a KoSIT file with BT-24 changed
- Spellings: a test per alternative spelling, with a test file that uses it where the vendored files have one, otherwise with a copy of a KoSIT file with BT-24 changed
- Comparison: a test checks that each row other than Factur-X's is compared as its scenario's match expression compares it
- Comparison; No profile: copies of KoSIT case 01.01a in CII and UBL and of CEN's UBL credit note, with a comment at the start, in the middle or at the end of BT-24, get the rule set this rule names, or a `HAFL-PROFILE` finding, with the text of REQ-002-PRS-F010
- Comparison; No profile: copies of KoSIT case 01.01a in CII and UBL and of CEN's UBL credit note, with a processing instruction at the start, in the middle or at the end of BT-24, get the rule set this rule names, or a `HAFL-PROFILE` finding, with the text of REQ-002-PRS-F010
- Comparison; No profile: copies of KoSIT case 01.01a in CII and UBL and of CEN's UBL credit note, with an element inside BT-24, get the rule set this rule names, or a `HAFL-PROFILE` finding, with the text of REQ-002-PRS-F010
- Several elements; No profile: copies of KoSIT case 01.01a in CII and UBL and of CEN's UBL credit note, with two BT-24 elements, get the rule set this rule names, or a `HAFL-PROFILE` finding, with the text of REQ-002-PRS-F010
- Comparison: a copy of KoSIT case 01.01a in CII with the identifiers of XRechnung 3.0 and Factur-X MINIMUM gets the rule set this rule names
- No profile: for a BT-24 with all its text inside an element, the `HAFL-PROFILE` finding, with the text of REQ-002-PRS-F010, names that BT-24
- No profile: for a BT-24 of 1,000 pieces, the `HAFL-PROFILE` finding, with the text of REQ-002-PRS-F010, names it by its first five
- Comparison; Several elements; No profile: KoSIT's validator chooses the same scenario for each copy of KoSIT case 01.01a in CII and UBL and of CEN's UBL credit note with a comment or a processing instruction at the start, in the middle or at the end of BT-24, with an element inside BT-24, or with two BT-24 elements, and for the copy of KoSIT case 01.01a in CII with the identifiers of XRechnung 3.0 and Factur-X MINIMUM, and none where Haflinger gives `HAFL-PROFILE` (conformance test, where `HAFLINGER_KOSIT_VALIDATOR` names it)

#### REQ-002-PRS-F004: Profiles not supported

**Description**: An invoice whose BT-24 names no profile of REQ-002-PRS-F003 for its syntax, or more than one, or that has no BT-24, SHALL be validated with CEN's EN 16931 rules for its syntax, and SHALL get one `HAFL-PROFILE` finding (REQ-002-PRS-F010).

**Related URS**: REQ-002-URS-F002, REQ-002-URS-F003 | **Rationale**: Rule sets of outdated versions (XRechnung before 3.0) aren't kept: they would have to be vendored and tested next to the current ones for a shrinking number of invoices, and such an invoice is still read and validated. The same holds for code lists: a code that has since left its list shows as a finding, and the invoice date shows that it was valid then. Peppol BIS rules come with sending through Peppol; the sending access point checks them for incoming Peppol invoices.

**Definition of Done**:

- a test with a Peppol BIS invoice gets the EN 16931 findings and one `HAFL-PROFILE` finding
- a test with an XRechnung 2.1 invoice gets the EN 16931 findings and one `HAFL-PROFILE` finding
- a test with a UBL invoice that claims Factur-X BASIC gets the EN 16931 findings and one `HAFL-PROFILE` finding
- a test with a UBL invoice whose BT-24 a comment splits into the identifiers of EN 16931 and XRechnung 3.0 gets the EN 16931 findings and one `HAFL-PROFILE` finding
- a test with an invoice without BT-24 gets the EN 16931 findings and one `HAFL-PROFILE` finding

#### REQ-002-PRS-F005: KoSIT's rule levels

**Description**: For a rule set that KoSIT's validator configuration has a scenario for, where the configuration sets a rule's level differently from the stylesheet, the finding SHALL carry the configuration's level.

**Related URS**: REQ-002-URS-F001

**Definition of Done**:

- a test with an XRechnung file that fails `CII-SR-475` gets the finding with flag `information`, as KoSIT's configuration sets it

#### REQ-002-PRS-F006: The document as received

**Description**: The rules SHALL judge the invoice exactly as received, its namespace prefixes, comments and whitespace included, not a copy written out again.

**Related URS**: REQ-002-URS-F001 | **Rationale**: Some rules test an element's prefixed name: `PEPPOL-EN16931-R008`, "no empty elements", exempts the empty `ram:ApplicableHeaderTradeDelivery` by name, so a copy written out with other prefixes fails it.

**Definition of Done**:

- a test validates KoSIT case 01.01a in CII, whose `ram:ApplicableHeaderTradeDelivery` is empty, and gets no `PEPPOL-EN16931-R008` finding, while the same file written out again by ElementTree gets one

#### REQ-002-PRS-F007: Official verdicts reproduced

**Description**: Validation SHALL reproduce the official test files' verdicts.

**Related URS**: REQ-002-URS-F001, REQ-002-URS-NF001

**Definition of Done**:

- Every file of the KoSIT test suite is valid (no `fatal` or `error` finding).
- Every expectation of CEN's per-rule unit tests, from the release of the EN 16931 rules in use, is met: each listed rule fails where the test expects an error and doesn't where it expects success.
- Every sample of FeRD's ZUGFeRD package for the Factur-X profiles of REQ-002-PRS-F003 is valid.
  - The package's samples aren't vendored, as its rights of use don't name them ([ITEM-002](../backlog/item-002-official-test-material.md)): the test reads the maintainer's copy of the package and is skipped where it isn't present.
- KoSIT's validator, the official tool, run with the same release of KoSIT's configuration, gives the same verdict and the same findings for every file of the KoSIT test suite: each rule with its level after the configuration's levels (REQ-002-PRS-F005), `fatal` as `error`, which KoSIT's reports name it, and its location.
  - KoSIT's validator is Java, so it runs as an oracle in CI and where `HAFLINGER_KOSIT_VALIDATOR` names it, never at runtime; the test is skipped elsewhere.
- KoSIT's validator, the official tool, run with the same release of KoSIT's configuration, gives the same verdict and the same findings for every invoice written from the KoSIT test suite as each target profile (REQ-004-PRS-F006): each rule with its level after the configuration's levels (REQ-002-PRS-F005), `fatal` as `error`, which KoSIT's reports name it, and its location.
  - KoSIT's validator is Java, so it runs as an oracle in CI and where `HAFLINGER_KOSIT_VALIDATOR` names it, never at runtime; the test is skipped elsewhere.
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of the KoSIT test suite's files, made when the test runs, each with one error (an amount due that doesn't add up), every copy failing.
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of the KoSIT test suite's files, made when the test runs, each with one error (an unknown invoice type code), every copy failing.
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of the KoSIT test suite's files, made when the test runs, each with one error (an unknown VAT category), every copy failing.
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of the KoSIT test suite's files, made when the test runs, each with one error (the buyer reference left out), every copy failing.
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of the KoSIT test suite's files, made when the test runs, each with one error (an amount with three decimals), every copy failing.
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of the KoSIT test suite's files, made when the test runs, each with one error (an element the XML Schema doesn't know), every copy failing.
  - Where the XML Schema fails, both stop there, and their parsers word and count its errors differently: the verdicts are compared, and that both report XML Schema errors alone.
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of KoSIT's case 01.01a with a tax other than VAT (`GST`) in the VAT breakdown, alone, which CEN's rules reject (REQ-003-PRS-F002).
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of KoSIT's case 01.01a with a tax other than VAT (`GST`) in the VAT breakdown, beside VAT, which CEN's rules reject (REQ-003-PRS-F002).
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of KoSIT's case 01.01a with a tax other than VAT (`GST`) as a line's category, which CEN's rules reject (REQ-003-PRS-F002).
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: copies of KoSIT's case 01.01a with a tax other than VAT (`GST`) in a UBL `cac:TaxTotal` of its own, which CEN's rules reject (REQ-003-PRS-F002).
- KoSIT's validator gives the same verdict and the same findings for invoices that fail too: the broken invoices of the ZUGFeRD corpus selection kept with the tests whose profile KoSIT's configuration covers.
  - Where the XML Schema fails, both stop there, and their parsers word and count its errors differently: the verdicts are compared, and that both report XML Schema errors alone.

#### REQ-002-PRS-F008: Differences in the official files

**Description**:

- **Record**: Where official test files disagree with each other (the CII and UBL files of one KoSIT business case giving different values), the test SHALL record the case, the business term and the reason, and leave out only that term.
- **Upstream**: Each record SHALL link the upstream issue that reports the difference, say why there is none (for example, a difference the standard allows), or, until the report is filed, name the backlog item that tracks it.
- **Removed difference**: A further test SHALL fail once a new release of the files removes a recorded difference.

**Related URS**: REQ-002-URS-NF001 | **Rationale**: Haflinger never fixes an official file, so a fix can only come from upstream; the failing test then shows when it has arrived.

**Definition of Done**:

- Record; Removed difference: the recorded differences are tested both ways (test)
- Record; Upstream: inspection of each recorded reason and upstream link

#### REQ-002-PRS-F009: Editions supported

**Description**:

- **Refusal**: Haflinger SHALL support EN 16931-1:2017 only. An invoice that follows another edition (REQ-001-PRS-F003) SHALL be refused by validation (REQ-002-PRS-F001), reading (REQ-003-PRS-F006) and writing (REQ-004-PRS-F002), with a reason naming the edition.
- **Another edition**: An invoice read from XML SHALL count as following another edition where the whole text of any of its BT-24 elements, the text of elements within it included, holds another edition's identifier (`urn:cen.eu:en16931:` and a year other than 2017) anywhere:
  - at its start, as the term Edition reads it;
  - and also after another identifier, which a comment, a processing instruction or an element may split off;
  - also in a BT-24 that reading leaves out, a second one (`HAFL-DROPPED`) or one that holds an element (`HAFL-VALUE`, REQ-003-PRS-F002).
  - The reason SHALL quote that text shortened, as findings quote values.
- **No edition**: An invoice that names no edition SHALL be handled as 2017.

**Related URS**: REQ-002-URS-F004 | **Rationale**: Reading takes the first BT-24 that holds a value, and the choice of the rule set counts every BT-24 (REQ-002-PRS-F003); checked on the first alone, a CII invoice whose second BT-24 names 2026 was read as 2017, with a `HAFL-DROPPED` warning. Haflinger can't check an invoice of another edition, so a BT-24 that names one anywhere is refused, not read as 2017. KoSIT's validator, which has no edition check, accepts one of these invoices: a CII BT-24 whose XRechnung identifier a comment splits from `urn:cen.eu:en16931:2026`, as XRechnung, the scenario its first piece matches; there Haflinger is stricter. It accepts none of the others: a second BT-24 makes CEN's CII rules fail, and a second one in UBL, an element within BT-24, or in UBL the same comment fails the XML Schema or matches no scenario (measured on 2026-11-17).

**Definition of Done**:

- Refusal; Another edition: a CII file with BT-24 `urn:cen.eu:en16931:2026` is refused by `validate`, naming 2026
- Refusal; Another edition: a UBL file with BT-24 `urn:cen.eu:en16931:2026` is refused by `validate`, naming 2026
- Refusal; Another edition: a CII file with a second BT-24 `urn:cen.eu:en16931:2026` after its own is refused by `validate` and `read_invoice`, naming 2026
- Refusal; Another edition: a UBL file with a second BT-24 `urn:cen.eu:en16931:2026` after its own is refused by `validate` and `read_invoice`, naming 2026
- Refusal; Another edition: a CII file with a BT-24 that holds `urn:cen.eu:en16931:2026` and an element is refused by `validate` and `read_invoice`, naming 2026
- Refusal; Another edition: a UBL file with a BT-24 that holds `urn:cen.eu:en16931:2026` and an element is refused by `validate` and `read_invoice`, naming 2026
- Refusal; Another edition: a CII file with a BT-24 `urn:cen.eu:en16931:` whose year `2026` lies within an element is refused by `validate` and `read_invoice`, naming 2026
- Refusal; Another edition: a UBL file with a BT-24 `urn:cen.eu:en16931:` whose year `2026` lies within an element is refused by `validate` and `read_invoice`, naming 2026
- Refusal; Another edition: a CII file with a BT-24 that names XRechnung 3.0, a comment, and `urn:cen.eu:en16931:2026` is refused by `validate` and `read_invoice`, naming 2026
- Refusal; Another edition: a UBL file with a BT-24 that names XRechnung 3.0, a comment, and `urn:cen.eu:en16931:2026` is refused by `validate` and `read_invoice`, naming 2026
- Another edition: the reason for a BT-24 of 2 MB is under 1,000 characters
- Refusal: the refusals of reading and writing are tested in REQ-003 and REQ-004

#### REQ-002-PRS-F010: Haflinger's own findings

**Description**: Besides the findings of the official rules, Haflinger SHALL report only these findings of its own, each a `Finding` (REQ-002-PRS-F002) whose rule ID starts with `HAFL-`:

| Rule | Flag | Reported by | When | Location and text |
| :- | :- | :- | :- | :- |
| `HAFL-PROFILE` | `warning` | `validate` | BT-24 names no profile for the invoice's syntax, or more than one, or is missing (REQ-002-PRS-F004) | BT-24's element, or the root; the text names BT-24's text, of each BT-24 element, and its pieces where a comment, a processing instruction or an element splits it (REQ-002-PRS-F003), each shortened to its start and its end and at most five, with how many more, and the rule sets it names where it names more than one, and says that the profile's own rules weren't run |
| `HAFL-XSD` | `fatal` | `validate`, `check_german_vat`, `write_cii`, `haflinger.pdf.embed` | the document violates an XML Schema it must pass, or can't be parsed for the check (REQ-002-PRS-F011, REQ-004-PRS-F004) | the element the schema check names, or the line where it names none or one Haflinger can't tell from its siblings; a text of more than 500 characters shortened to its start and its end; the text names the schema |
| `HAFL-RULES` | `fatal` | `validate`, `check_german_vat`, `write_cii`, `haflinger.pdf.embed` | a stylesheet of the official rules fails on an invoice that passed the XML Schema, as when a value it expects once occurs twice: one finding for each stylesheet that fails, the findings of the rule set's other stylesheets kept; KoSIT's validator reports this as a processing error, runs the other stylesheets and rejects the invoice (REQ-002-PRS-F001, REQ-002-PRS-F013) | the root element; the text names the rule set, for `check_german_vat` the German VAT check's rules, and the processor's message |
| `HAFL-DE-PROFILE` | `error` | `check_german_vat` | REQ-002-PRS-F003 chooses the rules of Factur-X MINIMUM or BASIC WL (REQ-002-PRS-F012) | the BT-24 element that names the profile; the text names the profile and says that it is no e-invoice under §14(1) UStG, that its XML lacks what §14(4) UStG asks for, such as the invoice lines, and that the check's rules weren't run |
| `HAFL-VALUE` | `error` | `read_invoice` | a value isn't written as its business term requires, and is read as missing (REQ-003-PRS-F002) | the element; the text names the business term and the value |
| `HAFL-DROPPED` | `warning` | `read_invoice` | a value the model has no place for: a repeat of a term the model holds once, a VAT total in a third currency, a Factur-X EXTENDED line that isn't `DETAIL` (REQ-003-PRS-F002, REQ-003-PRS-F010, REQ-003-PRS-F015) | the element left out; the text names the business term |

**Related URS**: REQ-002-URS-F001, REQ-002-URS-F003

**Definition of Done**:

- each finding is tested in the requirement the table names
- copies of KoSIT case 01.01a in CII and UBL that CEN's stylesheet fails on get `HAFL-RULES` and the findings of XRechnung's stylesheet, as KoSIT's validator gives
- no other `HAFL-` rule exists (inspection)

#### REQ-002-PRS-F011: XML Schema first

**Description**:

- **Schema**: `validate` SHALL check the invoice against the XML Schema of its rule set before the rules, as KoSIT's validator does:
  - for KoSIT's scenarios the schema the scenario names (CII D16B, UBL 2.1 Invoice or CreditNote);
  - for a Factur-X profile FeRD's XML Schema of the profile.
- **Text**: The check SHALL read the text Saxon gets, decoded once by the byte order mark or the declared encoding, so that the schema, the rules and the reader see the same characters.
- **Findings**: Each violation SHALL be a `HAFL-XSD` finding (REQ-002-PRS-F010), its text shortened where the schema check quotes a long value, such as an attached document's Base64.
- **Rules**: For these calls, the rules SHALL run only on an invoice that passes the schema.
- **Limits**: Saxon SHALL parse such an invoice, an invoice that passes the schema, as KoSIT's validator does, within the limits of the check. SaxonC parses with the JDK's strict limits, 100 levels (`jdk.xml.maxElementDepth`) and 200 attributes an element, namespace declarations counted (`jdk.xml.elementAttributeLimit`), which a UBL invoice can pass the schema beyond, since UBL's extensions (`ext:ExtensionContent`) take any foreign elements; KoSIT's validator has Java's defaults, no depth limit and 10,000 attributes. Haflinger's limits:
  - Haflinger SHALL set 2,048 levels, where the check itself stops: it runs with libxml2, which parses no deeper, so that a deeper invoice is a `HAFL-XSD` finding, where KoSIT's validator checks it.
  - It SHALL set 10,000 attributes, beyond which both reject the invoice, Haflinger with `HAFL-RULES`, KoSIT's validator with a processing error.

**Related URS**: REQ-002-URS-F001 | **Rationale**: The rules assume a schema-valid document: on one that isn't, a stylesheet can fail (an amount written `1,00`) or miss what the schema would report (an unknown element, a date that doesn't exist). SaxonC's limits made a schema-valid invoice with an extension 97 levels deep, or with an element of 201 attributes, a `HAFL-RULES` finding, rejected where KoSIT's validator accepts it. Saxon keeps a depth limit, as the rules also run without the check, on CEN's unit tests, which are fragments rather than whole invoices; an invoice Haflinger writes passes the check first. Beyond 32,767 levels Saxon builds a wrong tree without an error, and a copy of 01.01a 50,000 levels deep failed CEN's `BR-CO-10`, in KoSIT's validator too (measured on 2026-11-17). libxml2's limit, which lxml can't raise, leaves the same difference beyond 2,048 levels, far beyond real content: a XAdES signature in an extension, as UBL's schemas define it, reaches 15.

**Definition of Done**:

- Schema; Findings; Rules: a CII and a UBL file of the KoSIT suite with an unknown element each get `HAFL-XSD` findings and no finding of a rule
- Schema; Findings; Rules: a file of the KoSIT suite with an amount written `1,00` gets `HAFL-XSD` findings and no finding of a rule
- Schema; Findings: a Factur-X copy that violates its profile's schema gets `HAFL-XSD`
- Text: a copy of a KoSIT file declaring an encoding that Python knows and libxml2 doesn't (`mac-roman`) gets no `HAFL-XSD`
- Limits: a copy nested 50,000 elements deep gets `HAFL-XSD`, not a crash
- Limits: a copy of KoSIT's 01.01a UBL file with an extension whose deepest element lies at level 2,048 gets the rules' findings and no `HAFL-` finding
- Limits: a copy of KoSIT's 01.01a UBL file with an extension whose deepest element lies at level 2,049 gets `HAFL-XSD`, and `HAFL-RULES` from the rules without the check
- Limits: a copy of KoSIT's 01.01a UBL file with an element of 10,000 attributes in its extension gets the rules' findings and no `HAFL-` finding
- Limits: a copy of KoSIT's 01.01a UBL file with an element of 10,001 attributes in its extension gets `HAFL-RULES`
- Limits: KoSIT's validator gives the same findings as `validate` for the copy at level 2,048 (conformance test, where `HAFLINGER_KOSIT_VALIDATOR` names it)
- Limits: KoSIT's validator gives the same findings as `validate` for the copy of 10,000 attributes (conformance test, where `HAFLINGER_KOSIT_VALIDATOR` names it)
- Limits: KoSIT's validator accepts the copy at level 2,049 (conformance test, where `HAFLINGER_KOSIT_VALIDATOR` names it)
- Limits: KoSIT's validator rejects the copy of 10,001 attributes with a processing error (conformance test, where `HAFLINGER_KOSIT_VALIDATOR` names it)
- Findings: a copy with an unknown element whose prefixed name is longer than the 98 bytes libxml2's paths keep gets a `HAFL-XSD` finding located at it, or at its line where the cut splits a character, not a crash
- Findings: a finding located at a line names the input's line, also where the XML declaration spans lines
- Findings: a copy with an attached document of 400,000 characters the schema refuses gets a `HAFL-XSD` finding under 1,000 characters

#### REQ-002-PRS-F012: The German VAT check

**Description**:

- **Check**: `haflinger.check_german_vat(data: bytes, *, max_size: int = …, timeout: float = …) -> tuple[Finding, ...]` SHALL check a CII invoice or a UBL invoice or credit note for what §14(4) UStG asks of it beyond the rules of its profile, and return its findings.
- **Refusals**: `check_german_vat` SHALL refuse what `validate` refuses (REQ-002-PRS-F001), with `InvoiceReadError` and the same reasons, a PDF's saying to check the XML that `haflinger.pdf.extract_xml` gives.
- **Schema**: `check_german_vat` SHALL then check the invoice against the XML Schema `validate` checks it against (REQ-002-PRS-F011), and where the schema fails, return its `HAFL-XSD` findings and nothing else.
- **Rules**: Where REQ-002-PRS-F003 chooses the rules of Factur-X MINIMUM or BASIC WL for the invoice, `check_german_vat` SHALL return one `HAFL-DE-PROFILE` finding (REQ-002-PRS-F010) and run no rules; otherwise it SHALL run the rules of REQ-002-PRS-F013, with the exceptions of REQ-002-PRS-F014.
- **Limits**: `check_german_vat`'s time limit and worker SHALL be `validate`'s (REQ-002-PRS-NF004, REQ-002-PRS-NF005).
- **Scope**: `check_german_vat` SHALL check any invoice it is given: whether German invoicing law governs the invoice is the caller's to decide.

**Related URS**: REQ-002-URS-F005 | **Rationale**: [ADR-014](../arc42/adr/ADR-014-german-vat-checks.md). The check runs the same stylesheets on the same outside input as `validate`, so it needs the same limits; the rules assume a schema-valid document. MINIMUM and BASIC WL have no invoice lines and are no e-invoices under §14(1) UStG, by the BMF; on them, `BR-DE-TMP-32`'s condition on the lines holds when there are none, so that the rules would miss the time of supply and report the addresses alone. Which state's invoicing law governs an invoice follows the place of supply, and on reverse charge the state where the supplier is established (Article 219a of the EU VAT Directive); the seller's country, a VAT identifier or the rate don't tell it.

**Definition of Done**:

- Check: a CII and a UBL file of the KoSIT suite are checked
- Refusals: each refusal of REQ-002-PRS-F001 tested against the check as against `validate`
- Schema: a copy with an unknown element gets `HAFL-XSD` findings and nothing else
- Rules: invoices of Factur-X MINIMUM and BASIC WL that pass their XML Schema, under each spelling of REQ-002-PRS-F003, get one `HAFL-DE-PROFILE` finding each, located at BT-24, and nothing else
- Schema: an invoice of Factur-X MINIMUM or BASIC WL that fails its profile's XML Schema gets `HAFL-XSD` and no `HAFL-DE-PROFILE`
- Rules: a copy of KoSIT case 01.01a in CII whose BT-24 names XRechnung 3.0 and Factur-X MINIMUM gets the check's rules, as REQ-002-PRS-F003 chooses XRechnung's
- Rules: a copy of KoSIT case 01.01a in CII whose BT-24 names no profile is checked like one that names EN 16931

#### REQ-002-PRS-F013: The check's rules

**Description**:

- **Stylesheet**: The check SHALL run KoSIT's XRechnung 3.0 stylesheet for the invoice's syntax, as vendored (`XRechnung-CII-validation.xsl`, `XRechnung-UBL-validation.xsl` for invoices and credit notes), unchanged, whatever BT-24 names, but for Factur-X MINIMUM and BASIC WL (REQ-002-PRS-F012).
- **Findings**: The check SHALL return of the stylesheet's findings only those of these rules, with their IDs, flags, locations and texts as REQ-002-PRS-F002 gives them; KoSIT's scenario sets no level for them (REQ-002-PRS-F005):

| Rule | Flag | What it asks for | §14(4) UStG |
| :- | :- | :- | :- |
| `BR-DE-TMP-32` | `information` | the actual delivery date (BT-72), an invoicing period (BG-14) or a period on every line (BG-26) | no. 6, the time of supply |
| `BR-DE-3` | `fatal` | the seller's city (BT-37) | no. 1, the seller's full address |
| `BR-DE-4` | `fatal` | the seller's post code (BT-38) | no. 1 |
| `BR-DE-8` | `fatal` | the buyer's city (BT-52) | no. 1, the buyer's full address |
| `BR-DE-9` | `fatal` | the buyer's post code (BT-53) | no. 1 |

- **Failure**: Where the stylesheet fails on the invoice, the check SHALL return the `HAFL-RULES` finding (REQ-002-PRS-F010), naming the German VAT check's rules.

**Related URS**: REQ-002-URS-F005 | **Rationale**: [ADR-014](../arc42/adr/ADR-014-german-vat-checks.md). Of KoSIT's German rules, these ask for what §14(4) UStG asks; the others are XRechnung's own (the payment instructions `BR-DE-1`, the seller's contact `BR-DE-2`, the buyer reference `BR-DE-15`, BT-24 naming XRechnung `BR-DE-21`), and `BR-DE-16`, the seller's VAT identifier or tax number, asks for what CEN's `BR-S-02` and its siblings already require, which `validate` runs. CEN's rules aren't run again: they are `validate`'s. The four address rules check an address the invoice gives; that it gives one, which EN 16931 requires of seller and buyer, CEN's `BR-08` and `BR-10` check in `validate`.

**Definition of Done**:

- Stylesheet; Findings: copies of KoSIT case 01.01a in CII and UBL, BT-24 set to `urn:cen.eu:en16931:2017` without BT-72, BG-14 and BG-26 get `BR-DE-TMP-32` with flag `information`, located as the rule locates it
- Stylesheet; Findings: copies of KoSIT case 01.01a in CII and UBL, BT-24 set to `urn:cen.eu:en16931:2017` without the seller's city and post code get `BR-DE-3` and `BR-DE-4`, each located as the rule locates it
- Stylesheet; Findings: copies of KoSIT case 01.01a in CII and UBL, BT-24 set to `urn:cen.eu:en16931:2017` without the buyer's city and post code get `BR-DE-8` and `BR-DE-9`, each located as the rule locates it
- Stylesheet; Findings: a copy of CEN's UBL credit note with BT-112 above 250, without the seller's and the buyer's city and post code, gets the four address findings
- Findings: the XML of the three files under `ZUGFeRDv2/correct/Mustangproject/` of the ZUGFeRD corpus, of the EN 16931 profile, gets no finding, though the stylesheet finds `BR-DE-21`, `BR-DE-2` and Peppol's rules among them
- Failure: KoSIT's 01.01a UBL file with an element of 10,001 attributes in its extension (REQ-002-PRS-F011), on which the stylesheet fails, gets `HAFL-RULES` naming the check's rules
- Stylesheet; Findings: a test fails when one of the five IDs no longer occurs in the vendored stylesheets

#### REQ-002-PRS-F014: Exceptions under German law

**Description**:

- **Exceptions**: The check SHALL drop findings of REQ-002-PRS-F013 that the law doesn't support, judged by the values `read_invoice` reads from the invoice (REQ-003-PRS-F001):
  - a small invoice, whose invoice total with VAT (BT-112) is at most 250 in absolute value, in the currency (BT-5) `EUR`, with a VAT breakdown (BG-23), and with no VAT category of the breakdown (BT-118) or of a line (BT-151) that is `K` or `AE`: the findings of `BR-DE-TMP-32`, `BR-DE-8` and `BR-DE-9`;
  - a credit note or an invoice for an advance payment, whose type (BT-3) is `381` or `386`: the finding of `BR-DE-TMP-32`.
- **Not read**: Where a value an exception judges by isn't read (BT-3; for small invoices BT-112, BT-5, the VAT breakdown, or the category of any VAT breakdown or line), that exception SHALL NOT apply.

**Related URS**: REQ-002-URS-F005 | **Rationale**: [ADR-014](../arc42/adr/ADR-014-german-vat-checks.md). An invoice of at most €250 including VAT needs neither the time of supply nor the buyer (§33 UStDV), except for distance sales (§3c UStG), which the invoice doesn't show, intra-Community supplies (§6a, category `K`) and reverse charge (§13b, `AE`), on any line; a corrective invoice (`384`) may be negative. A credit note corrects an invoice it refers to; an invoice for an advance payment states the date of the payment, where known, not the time of supply (§14(4) no. 6). A value that isn't read can't show that an exception holds.

**Definition of Done**:

- Exceptions: copies of KoSIT case 01.01a in CII and UBL without the time of supply and the buyer's city and post code with BT-112 at 250.00 and at -250.00 `EUR` get none of the three findings
- Exceptions: copies of KoSIT case 01.01a in CII and UBL without the time of supply and the buyer's city and post code with BT-112 at 250.01 and at -250.01 `EUR` get all three findings
- Exceptions: copies of KoSIT case 01.01a in CII and UBL without the time of supply and the buyer's city and post code with BT-112 at 100.00 `USD` get all three findings
- Exceptions: copies of KoSIT case 01.01a in CII and UBL without the time of supply and the buyer's city and post code with BT-112 at 100.00 `EUR` with a breakdown of category `K`, and one of `AE`, get all three findings
- Exceptions: copies of KoSIT case 01.01a in CII and UBL without the time of supply and the buyer's city and post code with BT-112 at 100.00 `EUR` with a line of category `K`, and one of `AE`, get all three findings
- Not read: copies of KoSIT case 01.01a in CII and UBL without the time of supply and the buyer's city and post code with BT-112 at 100.00 `EUR` with a line whose category isn't read get all three findings
- Exceptions; Not read: a UBL copy of KoSIT case 01.01a without the time of supply and the buyer's city and post code, without a VAT breakdown, which UBL's XML Schema allows, gets all three findings
- Exceptions: copies of KoSIT case 01.01a in CII and UBL without the time of supply and the buyer's city and post code with BT-3 `381` or `386` and BT-112 above 250 get `BR-DE-8` and `BR-DE-9` and no `BR-DE-TMP-32`
- Not read: copies of KoSIT case 01.01a in CII and UBL without the time of supply and the buyer's city and post code, and without BT-112, which the XML Schema allows, get all three findings
- Exceptions: a copy of CEN's UBL credit note (BT-3 `381` in `cbc:CreditNoteTypeCode`) with BT-112 above 250, without BG-14 and the buyer's city and post code, gets `BR-DE-8` and `BR-DE-9` and no `BR-DE-TMP-32`

#### REQ-002-PRS-F015: What the check states

**Description**: The docstring of `check_german_vat` SHALL state:

- that the caller calls it where German invoicing law (§14 UStG) governs the invoice, which Haflinger doesn't decide;
- that every finding is meant to be shown, whatever its flag, and that `is_valid` is for `validate`'s findings, not the check's;
- that the time of supply is missing on many proper invoices, as the invoice date may give it (UStAE 15.2a (1a));
- what it doesn't check:
  - the street or post office box (BT-35, BT-50);
  - price reductions agreed in advance, such as a cash discount (§14(4) UStG, no. 7);
  - the date of an advance payment (no. 6);
  - the notes of nos. 9 and 10;
  - the buyer's VAT identifier on a reverse charge for a service in another member state (§14a(1) UStG);
  - the line delivery dates of Factur-X EXTENDED, which `BR-DE-TMP-32` doesn't see;
  - distance sales among small invoices (§3c UStG);
  - whether a credit note of another type than `381` needs a time of supply: it keeps `BR-DE-TMP-32`;
- that a buyer in a country without post codes gets `BR-DE-9`;
- that it states what it checks, not that an invoice meets the law.

**Related URS**: REQ-002-URS-F005 | **Rationale**: [ADR-014](../arc42/adr/ADR-014-german-vat-checks.md). `BR-DE-TMP-32` fails on 36 of the 86 accepted files of KoSIT's test suite; a caller that holds an invoice back on any finding, or on none that `is_valid` counts, would hold back proper invoices or miss the time of supply.

**Definition of Done**:

- the docstring against the list of the Description (inspection)

#### REQ-002-PRS-F016: The terms of a finding

**Description**:

- **Terms**: A `Finding` SHALL carry `terms`, the IDs of the business terms it concerns (`BT-…`, `BG-…`, also a scheme's, as `BT-29-1`, and Factur-X EXTENDED's, as `BT-X-275`), in order and each once; empty where none is known, and for a `Finding` made without them.
- **Sources**: The terms SHALL be:
  - for a finding of Haflinger's own (REQ-002-PRS-F010), the terms it is made for: BT-24 for `HAFL-PROFILE` and `HAFL-DE-PROFILE`, the term `HAFL-VALUE` and `HAFL-DROPPED` name, the group's where a whole group is left out; never those of a value its text quotes;
  - for a rule's finding, the terms its text names, where it names any;
  - for a rule's finding whose text names none, the terms of a rule that checks a term is there and is located at an element reading takes no field from: BT-49 for `PEPPOL-EN16931-R010` (the buyer's electronic address), BT-34 for `PEPPOL-EN16931-R020` (the seller's), BT-89 for `PEPPOL-EN16931-R061` (a direct debit's mandate reference);
  - otherwise the fields (`BT-…`) reading takes from the element its location selects, from its attributes too, such as a quantity's unit code (BT-130); none where the location selects no element, as `line n`, or one reading takes no field from, as the root.
- **Findings**: The findings of `validate`, `check_german_vat` and `read_invoice`, and those of an `InvoiceWriteError` from `write_cii` and `haflinger.pdf.embed`, SHALL carry the terms; a written invoice too large to read again keeps its XML Schema findings without them.
- **Time**: Validation SHALL read the model for the terms only where there are findings, after the rules and outside their time limit (REQ-002-PRS-NF004), in time that grows with the invoice and its findings as reading's does.

**Related URS**: REQ-002-URS-F006 | **Rationale**: The official rules locate a finding at the element a rule's context selects, often a group's or the root, and the texts of most business rules name their terms; each of Haflinger's own findings names its term (REQ-001-PRS-F005). Of the 806 rules of CEN's CII stylesheet as bundled, 211 name a term in their text; most of the others check elements outside EN 16931 (`CII-SR-…`, 471), which no term names, and the rules of code lists and data types (`BR-CL-…`, `CII-DT-…`, `UBL-DT-…`) point at the element they check. A table per rule would have several hundred entries to keep for each release of the rules; reading notes which element gives which term as it reads, so the terms follow the readers. The location gives fields only: in UBL, several groups have no element of their own, and KoSIT's reading stylesheet locates BG-1, BG-2 and BG-16 at the root; a group comes from a text that names it. Peppol's rules, which XRechnung 3.0 includes, name no term in their text, and a rule that a term is there is located where the term is missing, at its party's or payment means' element, which gives no field; three rows name the terms of the ones a missing address or mandate reference fails, values a user enters. Peppol's other rules whose findings name no term mostly check values a caller computes, such as an allowance's amount from its base and percentage, whose terms depend on where they fire; further rows come as callers meet them. At an attribute's element, the official rules locate a rule on the attribute.

**Definition of Done**:

- Sources: copies of KoSIT case 01.01a give `BR-CO-16` naming BT-115, BT-112, BT-113 and BT-114, from its text
- Sources: copies of KoSIT case 01.01a give `BR-CL-01` for a type code of `999` naming BT-3, in CII and UBL
- Sources: copies of KoSIT case 01.01a give `BR-CL-23` for a unit code of `QQQ` naming BT-129 and BT-130
- Sources: copies of KoSIT case 01.01a give `HAFL-XSD` for an issue date of `x` naming BT-2
- Terms; Sources: copies of KoSIT case 01.01a give `HAFL-XSD` for an element outside EN 16931 naming none
- Sources; Findings: copies of KoSIT case 01.01a give `read_invoice`'s `HAFL-VALUE` for an amount of `x` naming BT-109
- Sources; Findings: copies of KoSIT case 01.01a give `check_german_vat`'s `BR-DE-TMP-32` naming BT-72, BG-14 and BG-26
- Sources: copies of KoSIT case 01.01a: a buyer without an electronic address giving `PEPPOL-EN16931-R010` naming BT-49, in CII and UBL
- Sources: copies of KoSIT case 01.01a: a seller without an electronic address giving `PEPPOL-EN16931-R020` naming BT-34, in CII and UBL
- Sources: copies of KoSIT case 01.01a: a direct debit (payment means code 59) without a mandate reference giving `PEPPOL-EN16931-R061` naming BT-89, in CII and UBL
- Sources; Findings: copies of KoSIT case 01.01a give `write_cii`'s refusal for a currency code of `QQQ` holding `BR-CL-04` naming BT-5
- Sources: an issue date of `BT-5` gives `HAFL-XSD` naming BT-2
- Sources: an amount of `BT-8 x` gives `HAFL-VALUE` naming BT-109 alone
- Sources: a second delivery gives `HAFL-DROPPED` naming BG-13
- Sources: a UBL VAT entry's second `cac:TaxCategory` gives `HAFL-DROPPED` naming BT-118, BT-119, BT-120 and BT-121
- Terms; Sources: a finding at a supporting document's type code, which only selects the document, names none
- Time: 20,000 lines with a finding each get their terms in under 6 s, where a walk from the root over every sibling took 14 s
- Terms: a `Finding` made without `terms` has none
- Sources: over the KoSIT suite, CEN's UBL credit note and the ZUGFeRD corpus's PDFs that read, a finding at each element KoSIT's reading stylesheet records as the source of a field, or at an attribute's element, names that field (test). The test records its exceptions with their reasons:
  - where KoSIT names another element than reading takes the field from (BT-23 and BT-24 in UBL, at the root; BT-9 in CII, at `ram:DueDateDateTime` instead of its `udt:DateTimeString`);
  - where KoSIT reads more than reading does (BT-122 in UBL, for BT-18's document, which it reads as a supporting document too, REQ-003-PRS-F005);
  - and the extension's sub-lines, which the model doesn't hold.

## PRS — Non-Functional

#### REQ-002-PRS-NF001: No network

**Description**: Validation and the German VAT check SHALL work without network access, and installing Haflinger SHALL download nothing beyond its packages.

**Related URS**: REQ-002-URS-NF002

**Definition of Done**:

- no artefact or setting makes Saxon or lxml fetch anything beyond the vendored files (inspection: a test that blocks the network can't reach Saxon, which runs native code)
- the package contains every artefact it uses (inspection)
- the tests run without network access
- the corpus report runs without network access

#### REQ-002-PRS-NF002: Speed

**Description**:

- **Machine**: The limits hold on the reference machine, the one the figures are recorded with.
- **Validation**: The first validation of a KoSIT test file with a rule set in a process, compiling that rule set included, SHALL take at most 2 s. After that, validating a file of the KoSIT test suite SHALL take at most 50 ms, and the 25.7 MB Peppol invoice of the ZUGFeRD corpus (`PEPPOL/Valid/Qvalia/Large_Invoice_sample1.xml`, 26,813 lines, at corpus commit `82e886f`) at most 30 s.
- **61.1 MB invoice**: Validating the 61.1 MB Peppol invoice (`PEPPOL/Valid/Qvalia/Large_Invoice_sample2.xml`) SHALL take at most 60 s, and its peak memory SHALL be measured.
- **German VAT check**: The German VAT check of a file of the KoSIT test suite SHALL take at most 50 ms after its first call in a process.

**Related URS**: REQ-002-URS-NF003

**Definition of Done**:

- Validation; 61.1 MB invoice; German VAT check: a benchmark run against the KoSIT suite and the ZUGFeRD corpus, the first validation measured in a fresh process per rule set, its figures and the 61.1 MB invoice's time and peak memory recorded with the release, together with the machine they ran on (processor, Python version)

#### REQ-002-PRS-NF003: Traceable to a release

**Description**: Every official artefact and set of official test files Haflinger ships or tests with SHALL carry the provenance [ADR-008](../arc42/adr/ADR-008-vendoring-official-files.md) requires.

**Related URS**: REQ-002-URS-NF001

**Definition of Done**:

- inspection of the provenance of each source

#### REQ-002-PRS-NF004: Time limit

**Description**:

- **Argument**: `validate`, `check_german_vat`, `write_cii` and `haflinger.pdf.embed` SHALL take a keyword argument `timeout`, in seconds, an `int` or `float` greater than 0 and at most a year (31,536,000 s).
- **Default**: The default of `timeout` SHALL be the environment variable `HAFLINGER_RULES_TIMEOUT`, read on each call, or 60 s where it isn't set.
- **Limit**: The official rules of one call, waiting for another thread's call, starting the worker and compiling the rule set included, SHALL end within `timeout`.
  - When `timeout` passes while the call's own rules run, the worker SHALL be killed.
  - When `timeout` passes while the call still waits for its turn, the worker SHALL be left to the other call.
- **Refusal**:
  - Either way (**Limit**), `validate` and `check_german_vat` SHALL raise `haflinger.TimeLimitError`, a subclass of `InvoiceReadError`, and `write_cii` and `embed` `InvoiceWriteError` (REQ-004-PRS-F001, REQ-004-PRS-F007), with a reason that says the rules took longer than the limit and names it.
  - No other refusal SHALL be a `TimeLimitError`: a worker that dies, can't be started or doesn't stop raises `InvoiceReadError`, from `write_cii` and `embed` `InvoiceWriteError` (REQ-002-PRS-NF005).
- **Invalid**: A `timeout` (a `bool` included) that isn't such a number of seconds, or, where no `timeout` is given, a `HAFLINGER_RULES_TIMEOUT` that isn't one, SHALL be refused with `InvoiceReadError`, from `write_cii` and `embed` `InvoiceWriteError`, with a reason that names it, before the rules run.

**Related URS**: REQ-002-URS-NF004 | **Rationale**: The default lies well above the largest real invoice's time (the 61.1 MB invoice of REQ-002-PRS-NF002 validated in 18.5 s on the development machine; a usual invoice takes milliseconds) and below what hostile input takes. A caller that validates invoices of tens of megabytes on a slower machine passes a higher one. A limit must leave room for starting the worker and compiling a rule set, up to about 1 s, which it includes; a year is longer than any validation, and the platform's own limits on waiting lie beyond it. The variable lets a host set the limit without code. A time limit passed is no verdict on the invoice, which may validate on a later try or with a higher limit: a class of its own lets a caller retry it or say so, without matching the reason's text; for writing, no caller has asked for one.

**Definition of Done**:

- Limit; Refusal: a crafted UBL invoice of 16,000 distinct `cbc:PaymentID` (about 5 s) with `timeout=0.5` is refused within 1.5 s, naming the limit, and the next call validates a KoSIT file
- Limit; Refusal: the same holds for `write_cii` with a `timeout` too short for its rules: it is refused within 1.5 s, naming the limit, and the next call validates a KoSIT file
- Limit; Refusal: the same holds for `embed` with a `timeout` too short for its rules: it is refused within 1.5 s, naming the limit, and the next call validates a KoSIT file
- Limit; Refusal: the same holds for `check_german_vat` with a `timeout` too short for its stylesheet's first compile in a fresh worker: it is refused within 1.5 s, naming the limit, and the next call validates a KoSIT file
- Default: `HAFLINGER_RULES_TIMEOUT` sets the default
- Default; Invalid: an explicit `timeout` overrides `HAFLINGER_RULES_TIMEOUT`, an invalid variable included
- Limit; Refusal: a call that waits behind another thread's slow call past its own `timeout` is refused while the other call goes on
- Refusal: each refusal of `validate` and `check_german_vat` for the time limit, waiting included, is a `TimeLimitError`
- Refusal: a refusal of `validate` and `check_german_vat` for a worker that dies isn't a `TimeLimitError`
- Refusal: a refusal of `validate` and `check_german_vat` for an invalid `timeout` isn't a `TimeLimitError`
- Invalid: `0`, `-1`, `nan`, `inf`, `1e10`, `10**400`, `True` and `"60"` as `timeout` are refused
- Invalid: `abc`, `0` and `1e10` as the variable `HAFLINGER_RULES_TIMEOUT` are refused
- Argument; Invalid: a year (31,536,000 s) is accepted

#### REQ-002-PRS-NF005: Rules in a worker process

**Description**:

- **Worker process**: The official rules SHALL run in a worker process that Haflinger starts as a new Python interpreter, which imports nothing of the caller's; the calling process SHALL NOT import `saxonche`.
- **Exchange**: Between the worker process and the calling process SHALL pass only text, the invoice and the names of vendored stylesheets one way and their output or an error message the other, never pickled objects.
- **Lifetime**: Each calling process SHALL have one worker, started on its first validation and kept with its compiled rule sets while it has calls: a worker that has had no request for `HAFLINGER_WORKER_IDLE` seconds since its last reply SHALL end, within a second more, and the next call SHALL start a new one; 0 keeps it (**Idle time**).
- **Idle time**: The variable `HAFLINGER_WORKER_IDLE` SHALL be read on each call, the last call's value counting, and SHALL be a number of seconds from 0 to a year (31,536,000 s), 0 keeping the worker as long as the calling process lives; where it isn't set, 300 s. One that isn't such a number SHALL be refused as REQ-002-PRS-NF004 refuses an invalid `HAFLINGER_RULES_TIMEOUT`, naming it, before the rules run.
- **Helper threads**: A helper thread talks to the worker. Threads that call at the same moment, on a first call or after the helper thread ended, may each start a helper thread with a worker of its own, and each helper thread not kept SHALL end, with its worker, once it has had no request for a second.
- **Turns**: Calls on one worker SHALL take turns, and calls from several threads SHALL each get the findings of its own invoice.
- **Early end**: A call that ends early, by any exception, a signal handler's included, SHALL reach the caller as it is and leave the worker in step and no lock held; where its rules run, the worker SHALL be killed within a second: no later call SHALL take its reply for its own, wait for it, or fail because of it.
- **Import path**: The worker SHALL import the same Haflinger and `saxonche` as the caller, found on the caller's import path.
- **Bytecode cache**: The worker SHALL write Python's bytecode cache as the caller does: none where the caller writes none, and below the caller's cache prefix where it has one.
- **Failure**: A worker that dies during a call SHALL be a refusal, `InvoiceReadError` from `validate` and `check_german_vat` and `InvoiceWriteError` from `write_cii` and `embed`, never a `TimeLimitError` (REQ-002-PRS-NF004), with a reason that says that the worker died and holds what it wrote to stderr during that call, and the worker SHALL be replaced on the next call. A worker that can't be started, and a vendored stylesheet that can't be compiled, SHALL be refused the same way, saying so; neither is a finding about the invoice.
- **Open files**: Calls SHALL work however many files the caller has open.
- **Logging**: What the worker writes to stderr, except during a call it dies in, SHALL go to Python's logging, logger `haflinger`.
- **Fork**: A process forked from the caller after its worker started SHALL start a worker of its own, also when another thread of the caller was in a call at the fork, and SHALL hold no pipe of the caller's workers, also of one being started at the fork.

**Related URS**: REQ-002-URS-NF005 | **Rationale**: [ADR-010](../arc42/adr/ADR-010-saxon-in-a-worker-process.md). Background jobs end with a signal handler's exception (RQ's job timeout), which Python raises between any two steps of the calling thread. Rules left running for a call that ended early would hold up the next job for up to its time limit; killing the worker costs that job a compile instead, about 1 s at most. A worker shared across a fork would get the requests of two processes on one pipe, and a child forked during another thread's call inherits a lock that no thread of its own will release; a child that holds a worker's stdin keeps it from ending with the caller. A broken installation reported as `HAFL-RULES` would make every invoice look invalid. A lock that let only one thread start the worker could be left held, by a signal handler's exception between taking and releasing it or in a child forked while another thread holds it; a second worker for a moment costs its memory and a compile instead. A long-lived host, such as each gunicorn worker of a Frappe bench, would otherwise hold a worker of about 215 MB for good once it validated, though invoices are written rarely; after an idle time, the next call pays a start and a compile instead, 0.3 to 1.1 s.

**Definition of Done**:

- Worker process: in a fresh interpreter, `saxonche` isn't in `sys.modules` after `validate`, `check_german_vat`, `write_cii` and `embed`
- Lifetime: a worker killed between calls is replaced, and the next call validates
- Failure: a worker killed during a call gives the refusal saying that it died
- Fork: a child forked after a validation validates with the same findings and with a worker of its own
- Fork: a child forked while another thread waits on the worker validates with the same findings and with a worker of its own
- Fork: a child forked while the worker starts holds none of its pipes
- Turns: 8 threads validating different KoSIT files at once each get their own file's findings
- Logging: an invoice that makes Saxon print to stderr leaves the text in the `haflinger` log
- Early end: a call interrupted by a signal handler's exception, at any moment of hundreds tried, in the XML Schema check (REQ-002-PRS-F011) too, leaves the next call its own findings within its time limit
- Early end: an exception at any step of a process's first call, threading's own code included, reaches the caller as it is and leaves the next call its own findings within its time limit
- Early end: a slow call interrupted after 1 s leaves the next call its findings within 2 s
- Lifetime: with `HAFLINGER_WORKER_IDLE` at 1, the worker has ended 3 s after its last reply and the next call validates with a new one
- Lifetime: with `HAFLINGER_WORKER_IDLE` at 3, a call of several seconds keeps its worker, the idle time counting from its reply
- Idle time: with `HAFLINGER_WORKER_IDLE` at 0, the worker still runs 3 s after its last reply
- Idle time: an invalid `HAFLINGER_WORKER_IDLE` is refused, naming it
- Helper threads: a call whose helper thread ended before taking its request gets its findings
- Helper threads: a helper started beside the one kept ends with its worker within two seconds of its last request
- Failure: a worker killed while it takes a request is reported as having died
- Failure: a helper thread that can't be started is refused
- Failure: a stylesheet that doesn't compile is refused, not a finding
- Failure: a worker that can't be started is refused, not a finding
- Early end: a call whose deadline has passed before it sends anything leaves the worker running
- Open files: validation works with more than 1,024 files open
- Import path: a caller that finds Haflinger on an import path of its own has a worker that uses the same
- Bytecode cache: the worker of a caller that writes no bytecode writes none
- Bytecode cache: the worker of a caller with a cache prefix writes its bytecode below it
- Exchange: inspection that no `pickle` crosses the boundary

## Acceptance Criteria

- Every KoSIT test file is valid; a one-cent error fails `BR-CO-15` and `BR-CO-16`.
- Every expectation of CEN's unit tests from the rules' release is met.
- Each profile of the rule-set table runs its own rules, under each of its spellings; other profiles get the EN 16931 rules and a `HAFL-PROFILE` warning. BT-24 is compared as KoSIT's scenarios compare it, a comment inside it too.
- KoSIT's rule levels apply; the rules judge the document as received.
- Only EN 16931-1:2017 is handled; other editions are refused.
- Haflinger's own findings are the six of REQ-002-PRS-F010.
- Each finding names the business terms it concerns, from its text or else from the fields of the element at its location.
- The German VAT check returns only the findings of its five rules and Haflinger's, with the exceptions of German law, on any profile but Factur-X MINIMUM and BASIC WL, which get `HAFL-DE-PROFILE`.
- Validation works offline and within the speed limits.
- Validation ends within its time limit, and the rules run in a worker process, never in the caller's.
- Every artefact and test file set carries its provenance.

## Assumptions

- KoSIT's XRechnung stylesheets check any CII or UBL invoice in their syntax, and BT-24 only chooses KoSIT's scenario: over the 86 files of KoSIT's test suite, they gave the same findings with BT-24 set to `urn:cen.eu:en16931:2017`, but for `BR-DE-21` (measured on 2026-11-21). `BR-DE-TMP-32` fails on 36 of those accepted files.
- XRechnung 3.0 is the only XRechnung version the authorities accept today; earlier versions need no rules of their own.
- The Factur-X rules and XML Schemas for MINIMUM, BASIC WL, BASIC, EN 16931 and EXTENDED come from FeRD's ZUGFeRD package, whose rights of use put the schemas and Schematron under Apache-2.0, so that Haflinger can vendor them under [ADR-008](../arc42/adr/ADR-008-vendoring-official-files.md) ([ITEM-002](../backlog/item-002-official-test-material.md)). The rights of use don't name the XSLT the package also holds; Haflinger compiles the Schematron itself ([ADR-006](../arc42/adr/ADR-006-validation-with-official-rules.md)).
- KoSIT's scenario file, which sets the rule levels of REQ-002-PRS-F005, is vendored with KoSIT's stylesheets.
- On hostile input the official rules take minutes. Some of them grow with the square of what they count: the location of each finding is computed by counting its preceding siblings, and CEN's `UBL-SR-44` compares every `cbc:PaymentID` with every one before it. Such invoices needn't look like real ones. Measured on 2026-11-01: 16,000, 32,000 and 64,000 distinct `cbc:PaymentID` (0.5, 1 and 2 MB) take 5.1, 20.4 and 87.0 s; 32,000 notes that each fail `BR-CL-08` in 2 MB take 22.5 s; 10,000 invoice lines that each fail a rule in 3.2 MB take 15 s. No list of refusals can be complete, so the time limit (REQ-002-PRS-NF004) bounds every case; `validate` still refuses the cheapest shapes before the rules (REQ-002-PRS-F001), within milliseconds instead of after the limit.
- The worker costs a process per calling process: 0.07 s to start, 0.25 s (CII) to 1.05 s (Factur-X EXTENDED) to compile a rule set the first time, 160 to 190 MB with a rule set compiled (measured on 2026-11-02); about 215 MB (Pss) after `write_cii` and `check_german_vat`, and a cold `validate` of KoSIT's 01.01a 0.27 s, a cold `write_cii` 0.40 s, a warm one 0.01 s (measured on 2026-12-08).
- Haflinger's hosts run Python as a program (gunicorn and RQ workers in a Frappe bench, a script), so `sys.executable` starts an interpreter of the caller's environment. Where Python is embedded in another program (uWSGI, mod_wsgi), `sys.executable` may name that program; such hosts would need a setting for the interpreter, which Haflinger doesn't have yet. The worker's pipes need a POSIX system (Linux, macOS); elsewhere Haflinger imports and reads invoices, and validation is refused.

## Open Questions

None at present.
