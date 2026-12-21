# REQ-003: Haflinger Incoming Invoices — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 0.40 |
| **Date** | 2026-12-21 |
| **Next case key** | D227 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

Receiving an invoice: reading what a supplier sent, as CII, UBL or a ZUGFeRD PDF, into the model, so that a person can see it and it can be booked. Reading takes in everything an invoice holds of the model's terms, even when the invoice is incomplete, and reports what it couldn't take in; validation (REQ-002) then says what is wrong with the invoice. Reading refuses only what it can't read at all.

Out of scope: receiving by e-mail or Peppol (the caller, providers); rendering an invoice for people; archiving (the caller keeps the original bytes); checks of the PDF container itself ([ITEM-004](../backlog/item-004-pdf-checks.md)); the Purchase Invoice in ERPNext (the app).

Read [REQ-001](req-001-core.md) first: it holds the personas, stories and terms, and the rules every spec follows.

Key constraints: incoming invoices are outside input ([REQ-001-URS-NF003](req-001-core.md#req-001-urs-nf003-safe-with-outside-input)); Haflinger's own mapping reads, KoSIT's reading stylesheet checks it ([ADR-005](../arc42/adr/ADR-005-own-mapping-kosit-as-check.md)).

## User Stories

The personas are [REQ-001's](req-001-core.md#personas).

- REQ-003-P1-1. As the operator, I need invoices in CII, UBL and as ZUGFeRD PDFs read into the same form, so that the format a supplier chose makes no difference to me.
- REQ-003-P1-2. As the operator, I need an incomplete invoice still read, with what is wrong reported, so that I can see it and ask the supplier for a correct one.
- REQ-003-P1-3. As the operator, I need an input that isn't a readable invoice refused with a reason that says what it is, so that I know whether to ask for another file.
- REQ-003-P2-1. As the maintainer, I need the reading checked by an independent reader over the official files, so that a mistake can't hide in a round trip through Haflinger alone.
- REQ-003-P3-1. As the integrator, I need one call that takes the bytes received and returns the model with what reading noticed, so that I don't have to handle each format myself.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea

## URS — Functional

#### REQ-003-URS-F001: Read CII and UBL

**Description**: The library SHALL read an invoice or credit note in CII or UBL into the model.

**Related User Stories**: REQ-003-P1-1, REQ-003-P3-1

#### REQ-003-URS-F002: Read ZUGFeRD PDFs

**Description**: The library SHALL read the invoice embedded in a ZUGFeRD PDF, and give the embedded XML exactly as embedded.

**Related User Stories**: REQ-003-P1-1 | **Rationale**: Most German invoices between businesses arrive as ZUGFeRD PDFs; the embedded XML is the invoice to archive.

#### REQ-003-URS-F003: The same invoice in both syntaxes

**Description**: The same invoice in CII and in UBL SHALL give the same model.

**Related User Stories**: REQ-003-P1-1

#### REQ-003-URS-F004: Read what is there

**Description**: An invoice that lacks terms EN 16931 requires SHALL still be read, with what it holds.

**Related User Stories**: REQ-003-P1-2 | **Rationale**: ZUGFeRD MINIMUM and BASIC WL invoices hold no lines by design, yet they arrive and a person must see them. For an invoice whose profile requires the missing terms, the official rules report what is missing (REQ-002).

#### REQ-003-URS-F005: Refuse what can't be read

**Description**: An input that can't be read as an invoice SHALL be refused with a reason that says what was found.

**Related User Stories**: REQ-003-P1-3

#### REQ-003-URS-F006: Nothing lost without a word

**Description**: A value of a business term the model holds that reading can't take in SHALL be reported, naming its business term.

**Related User Stories**: REQ-003-P1-2 | **Rationale**: [REQ-001-URS-NF002](req-001-core.md#req-001-urs-nf002-refuse-or-report-never-guess); the operator's underlying fear. Terms the model doesn't hold yet aren't reported: naming them would need their binding, which is exactly what adding a term to the model brings. They stay in the original invoice, and showing the original is the caller's ([ITEM-005](../backlog/item-005-rendering.md)); which terms the model holds is fixed by [REQ-001-PRS-F001](req-001-core.md#req-001-prs-f001-business-terms).

## URS — Non-Functional

#### REQ-003-URS-NF001: Checked by an independent reader

**Description**: The reading SHALL be checked against an independent implementation over the official test files.

**Related User Stories**: REQ-003-P2-1 | **Rationale**: [ADR-005](../arc42/adr/ADR-005-own-mapping-kosit-as-check.md). The KoSIT test suite's CII and UBL files were made with one converter and aligned by hand, so their agreement alone proves little.

#### REQ-003-URS-NF002: Large invoices

**Description**: Invoices of tens of megabytes SHALL be read in seconds.

**Related User Stories**: REQ-003-P1-1 | **Rationale**: Utilities and telecoms send invoices with tens of thousands of lines. The limit beyond which input is refused is REQ-001's ([REQ-001-PRS-NF003](req-001-core.md#req-001-prs-nf003-size-limit)).

#### REQ-003-URS-NF003: Hostile PDFs

**Description**: A malformed or hostile PDF SHALL lead to a refusal, never to another failure.

**Related User Stories**: REQ-003-P1-3 | **Rationale**: [REQ-001-URS-NF003](req-001-core.md#req-001-urs-nf003-safe-with-outside-input).

## PRS — Functional

#### REQ-003-PRS-F001: One entry point

**Description**: `haflinger.read_invoice(data: bytes, *, max_size: int = …) -> ReadResult` SHALL detect the syntax from the root element's namespace and name (CII `CrossIndustryInvoice`, UBL `Invoice`, UBL `CreditNote`), read the invoice and record the syntax (REQ-001-PRS-F002). `ReadResult` SHALL carry `invoice`, the model, and `findings`, the findings reading reports (REQ-003-PRS-F002, REQ-003-PRS-F010, REQ-003-PRS-F011, REQ-003-PRS-F012, REQ-003-PRS-F013, REQ-003-PRS-F014 and REQ-003-PRS-F015), in document order.

**Related URS**: REQ-003-URS-F001, REQ-003-URS-F006

**Definition of Done**:

- D001 Every file of the KoSIT test suite is read, with the syntax its name says (`_uncefact` CII, `_ubl` UBL), and without findings.
- D002 A UBL file with a prefixed root (`ubl:Invoice`) and one with a default namespace (`Invoice`) are both read.
- D003 A UBL credit note from the official test files is read, with the type code it holds (BT-3).
- D004 KoSIT case 01.01a reads to one exact expected model in both syntaxes (REQ-001-PRS-F001).
- D005 an invoice with a malformed BT-2, BT-129 and BT-112: their findings in document order

#### REQ-003-PRS-F002: Reading choices

**Description**: Each business term SHALL be read from the element the EN 16931 syntax bindings assign to it (EN 16931-3-3 for CII, EN 16931-3-2 for UBL), with these choices where the bindings leave room:

- **Notes (BG-1)**: in UBL, a `cbc:Note` starting with `#XXX#` carries the subject code `XXX` (the convention of XRechnung and Peppol), the rest is the text.
- **Taxes other than VAT**:
  - In CII, only an `ram:ApplicableTradeTax` whose `ram:TypeCode` is `VAT`, or that has no type code, gives the VAT breakdown (BG-23) and a line's VAT information (BG-30), and only such a `ram:CategoryTradeTax` an allowance's or a charge's VAT category.
  - In UBL, only a `cac:TaxCategory` whose `cac:TaxScheme/cbc:ID` is `VAT`, or that has none, gives an allowance's or a charge's VAT category, and only such a `cac:ClassifiedTaxCategory` a line's VAT information (BG-30), and only a `cac:TaxSubtotal` whose `cac:TaxCategory` is such a one, the first holding a value, an entry of the VAT breakdown (BG-23).
  - Another tax, which Factur-X EXTENDED allows and a UBL invoice can name, is left out with a `HAFL-DROPPED` finding.
  - A UBL `cac:TaxTotal` whose subtotals holding a value are all of another tax gives neither a VAT total (BT-110, BT-111) nor the VAT breakdown: it is left out with one `HAFL-DROPPED` finding, and the VAT totals are chosen from the others.
  - One holding subtotals of VAT and of another tax gives its `cbc:TaxAmount` as it is, which CEN's `BR-CO-14` checks against the sum of all its subtotals; where it gives BT-110, the finding on a subtotal of another tax says that BT-110 may include it.
  - The type code and the tax scheme are read like a term, the first one holding a value, and count as `VAT` in any case (`vat`), as CEN's rules compare them;
    - any other, such as Peppol PINT's `GST`, is another tax, as for CEN's rules, which reject a UBL invoice with one in the VAT breakdown (`BR-47`) or as a line's category (`BR-CO-04`).
    - KoSIT's reading stylesheet reads such a subtotal or line category as VAT.
- **Repeated values**:
  - Where the invoice holds a term more often than the model does (two contacts of a party; two VAT totals in one currency), the first that holds a value is read and each further one that holds a value is left out with a `HAFL-DROPPED` finding.
  - The same holds for the groups the model holds once and for the elements within a party or a line that hold several of its terms (the postal address, the legal organisation or entity, the line's VAT information BG-30, its price BG-29, its item BG-31):
    - the first element that holds any value is read, all of its terms from it, and each further one holding a value is left out with a `HAFL-DROPPED` finding, so that no group mixes the terms of two.
  - The VAT totals (BT-110, BT-111) are read also where the document totals (BG-22) are missing, and the units of measure (BT-130, BT-150) also where their quantity element is empty.
- **Whitespace**:
  - XML whitespace (space, tab, carriage return, line feed) around a value is removed, and an element empty after that counts as missing (the exception of [REQ-001-URS-NF001](req-001-core.md#req-001-urs-nf001-values-exactly-as-they-are));
    - other whitespace, such as a no-break space, is kept.
  - An invoice line (BG-25) or a VAT breakdown (BG-23) whose element holds no value counts as missing too.
- **Malformed values**:
  - Each of these is read as missing, with a `HAFL-VALUE` finding:
    - a number not written as `xs:decimal` (REQ-001's term Value as written),
    - a CII date not written as `YYYYMMDD` with `format="102"`, or a UBL date not written as `YYYY-MM-DD`,
    - an attached document (BT-125) not written as Base64 as `xs:base64Binary` defines it, its last characters carrying no bits beyond its bytes (where libxml2, which checks the XML Schemas, lets through characters other than Base64's, [ITEM-006](../backlog/item-006-upstream-reports.md)),
    - and a value of any term whose element holds elements instead of only text.
  - A number keeps its value and decimal places, not its notation (the exception of [REQ-001-URS-NF001](req-001-core.md#req-001-urs-nf001-values-exactly-as-they-are)).

The findings are those of [REQ-002-PRS-F010](req-002-conformance.md#req-002-prs-f010-haflingers-own-findings).

**Related URS**: REQ-003-URS-F001, REQ-003-URS-F006

**Definition of Done**:

- D006 Notes: a UBL note with `#AAI#`
- D007 Whitespace: an element holding only whitespace, and a no-break space kept
- D008 Malformed values: `1E+2` as BT-112 and `2026-10-30` as a CII date (missing, one `HAFL-VALUE` each), a date's finding naming the form it isn't written in, and `+0336.90` as BT-112 (`336.90`)
- D009 Taxes other than VAT: a constructed line with another tax before its VAT
- D010 Taxes other than VAT: a CII type code and a UBL tax scheme `vat`, an allowance's and a VAT breakdown's, read as VAT, and a UBL seller's and buyer's party tax scheme `vat` read as BT-31 and BT-48
- D011 Taxes other than VAT: a UBL tax scheme of another tax after an empty one left out
- D012 Taxes other than VAT: a UBL VAT breakdown entry of another tax (`GST`) after one of VAT and before it, and a line's category of another tax alone and before its VAT one, each left out with a finding naming its tax scheme, the breakdown's total read as BT-110 as it is, its finding saying so
- D013 Taxes other than VAT: a UBL `cac:TaxTotal` of another tax before and after the one of VAT left out with one finding, the one of VAT giving BT-110 and the VAT breakdown, and one alone giving neither
- D014 Malformed values: BT-110, BT-31 and a UBL note whose element holds an element (missing, one `HAFL-VALUE` each)
- D015 Notes: a multi-line UBL note with `#ADU#`
- D016 Whitespace: an empty invoice line
- D017 KoSIT case 01.01a, in both syntaxes: the exact model, every term read from its element
- D018 Repeated values: each term and group of KoSIT's standard cases that the model holds once, followed by a further one: the further one left out with one `HAFL-DROPPED` naming its term
- D019 Repeated values: an invoiced quantity's element in both syntaxes, and a UBL base quantity's, holding only its unit: the unit read (BT-130, BT-150), the quantity missing
- D020 Repeated values: a UBL VAT breakdown entry's second `cac:TaxCategory`: the first one's terms read, the second left out with a `HAFL-DROPPED` finding naming BT-118 to BT-121
- D021 Whitespace: spaces, a tab and line breaks around an invoice number: removed
- D022 Whitespace: an empty CII VAT breakdown entry: not read, without a finding
- D023 Malformed values: a UBL date written `20160404`, `2016-04-04Z` or `2016-4-4`: missing, one `HAFL-VALUE`
- D024 Taxes other than VAT: a CII VAT breakdown entry of another tax before the one of VAT: left out with a `HAFL-DROPPED` finding
- D025 Taxes other than VAT: an allowance's VAT category of another tax before its VAT one, in both syntaxes: left out with a `HAFL-DROPPED` finding, the VAT one read
- D026 Taxes other than VAT: a CII tax without a type code and a UBL tax category without a tax scheme, in the VAT breakdown, on a line and in an allowance: read as VAT
- D027 Taxes other than VAT: a CII type code of another tax after an empty one: another tax, left out
- D028 Taxes other than VAT: a UBL subtotal whose first tax category holding a value is another tax's, with one of VAT after it: left out
- D029 Repeated values: a CII seller and a UBL buyer after an empty one: read, without a finding; a second one: left out with a `HAFL-DROPPED` finding
- D030 Whitespace: an empty UBL VAT breakdown entry: not read, without a finding
- D031 Notes: a UBL note without `#XXX#`: no subject code

#### REQ-003-PRS-F010: VAT totals, VAT point date, allowances and charges

**Description**: The VAT totals, the VAT point date and its code, and the invoice's allowances and charges SHALL be read as [REQ-003-PRS-F002](#req-003-prs-f002-reading-choices) says, with these choices where the bindings leave room:

- **VAT totals (BT-110, BT-111)**: chosen by currency.
  - In CII, the `TaxTotalAmount` in the invoice currency (BT-5) is BT-110 and the one in the VAT accounting currency (BT-6) is BT-111; one without `currencyID` is BT-110.
  - In UBL, the `cac:TaxTotal` whose `cbc:TaxAmount` is in the invoice currency gives BT-110 and the VAT breakdown, the one in the VAT accounting currency gives BT-111; when no `cac:TaxTotal` gives BT-110, the first one holding a `cac:TaxSubtotal` gives the VAT breakdown.
    - The subtotals of every `cac:TaxTotal` other than the one giving the VAT breakdown are left out with a `HAFL-DROPPED` finding.
  - Where BT-6 equals BT-5, the first total in that currency is BT-110 and the second BT-111.
  - Of the `cac:TaxTotal` elements in one currency, one holding a subtotal comes before one holding none, as the VAT breakdown is BT-110's and BT-111's total holds none (`PEPPOL-EN16931-R053`, `PEPPOL-EN16931-R054`).
  - A VAT total in another currency is left out with a `HAFL-DROPPED` finding.
- **VAT point date (BT-7, BT-8)**:
  - In CII, the VAT point date (BT-7) is the `ram:TaxPointDate/udt:DateString` with `format="102"` of the VAT breakdown's `ram:ApplicableTradeTax` (BG-23), which CEN's `CII-SR-461` allows in one of them; a further one is left out with a `HAFL-DROPPED` finding.
    - Its code (BT-8) is their `ram:DueDateTypeCode`, which `CII-SR-462` allows in each of them with the same value: a repeat of the first one's code is the same term, one with another code is left out with a `HAFL-DROPPED` finding; `5`, `29` and `72` read as EN 16931's `3`, `35` and `432`, and EN 16931's codes as they are ([REQ-001-URS-NF001](req-001-core.md#req-001-urs-nf001-values-exactly-as-they-are)).
  - In UBL, BT-7 is `cbc:TaxPointDate` and BT-8 is `cac:InvoicePeriod/cbc:DescriptionCode`, which doesn't make a `cac:InvoicePeriod` the invoicing period (BG-14) and which `UBL-SR-49` allows once: a further one is left out with a `HAFL-DROPPED` finding, whatever its code.
  - In both syntaxes, BT-7 and BT-8 are read beside each other; CEN's rules report an invoice with both (`BR-CO-03`).
- **Allowances and charges (BG-20, BG-21)**:
  - In CII each `ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge` holding a value, in UBL each `cac:AllowanceCharge` of the invoice itself, not of a line;
    - its charge indicator (`ram:ChargeIndicator/udt:Indicator`, `cbc:ChargeIndicator`) makes it a charge where it is `true` or `1`, an allowance where it is `false` or `0`, the values of `xs:boolean`; one without either is left out with a `HAFL-DROPPED` finding, since it is neither.
  - The charge indicator is read like a term: a further one is left out with a `HAFL-DROPPED` finding, and one holding elements with a `HAFL-VALUE` finding.
  - The VAT category code and rate (BT-95, BT-96, BT-102, BT-103) come from the first `ram:CategoryTradeTax` or `cac:TaxCategory` of VAT holding a value; a further one of VAT is left out with a `HAFL-DROPPED` finding.

**Related URS**: REQ-003-URS-F001, REQ-003-URS-F006

**Definition of Done**:

- D032 VAT totals: a KoSIT case with BT-6 for both VAT totals
- D033 VAT totals: a CII `TaxTotalAmount` without `currencyID`
- D034 VAT totals: a VAT total in a third currency, after the invoice currency's and before it, its finding naming the currencies
- D035 VAT totals: an empty CII `TaxTotalAmount` before one holding a value
- D036 VAT point date: a VAT point date (BT-7) in both syntaxes and in a UBL credit note, a CII one in the second VAT breakdown, a second one dropped, one not written as `YYYYMMDD` and one of another `format` than `102` (each missing, one `HAFL-VALUE`)
- D037 VAT point date: each CII VAT point date code read as EN 16931's, EN 16931's own in CII and another one read as they are, and KoSIT's technical case 01.02 to the same code in both syntaxes
- D038 VAT point date: a CII code repeated in a second VAT breakdown read without a finding, and a differing one dropped
- D039 VAT point date: a UBL `cac:InvoicePeriod` holding only BT-8 read as BT-8, not as the invoicing period, and a second BT-8 dropped
- D040 VAT totals: a UBL `cac:TaxTotal` without subtotals before the one of the VAT breakdown, which gives BT-110
- D041 VAT totals: BT-110 and BT-111 of a UBL invoice without document totals (BG-22), and its VAT breakdown where the VAT accounting currency's total comes first and the invoice currency's holds no value
- D042 Allowances and charges: allowances and charges in both syntaxes, with every term, and indicators `1`, `0` and one that is neither, `TRUE` included (left out, one `HAFL-DROPPED`) before them, and a UBL line's `cac:AllowanceCharge` not read as the invoice's
- D043 VAT totals: a UBL `cac:TaxTotal` in the VAT accounting currency before the one in the invoice currency
- D044 VAT totals: the subtotals of a UBL `cac:TaxTotal` other than the VAT breakdown's: left out with a `HAFL-DROPPED` finding
- D045 VAT totals: BT-6 equal to BT-5, in both syntaxes: the first total in that currency read as BT-110, the second as BT-111, without a finding
- D046 VAT point date: BT-7 and BT-8 beside each other in CII: both read, without a finding
- D047 Allowances and charges: a second charge indicator, in both syntaxes: the first read, the second left out with a `HAFL-DROPPED` finding, and one holding an element: one `HAFL-VALUE`, its allowance or charge left out
- D048 Allowances and charges: a charge's second VAT category of VAT, in both syntaxes: the first read, the second left out with a `HAFL-DROPPED` finding
- D049 VAT totals: a second VAT total in the invoice currency, in both syntaxes: left out with a `HAFL-DROPPED` finding
- D050 VAT totals: a UBL `cac:TaxTotal` whose amount is empty: the VAT breakdown read from it, BT-110 missing
- D051 VAT totals: of a UBL `cac:TaxTotal`'s amounts, the first holding a value gives BT-110, a further one is left out
- D052 VAT point date: BT-7 and BT-8 beside each other in UBL: both read, without a finding
- D053 Allowances and charges: an empty CII allowance or charge: none, without a finding
- D054 Allowances and charges: an allowance or charge without a charge indicator, in both syntaxes: left out with a `HAFL-DROPPED` finding
- D055 Allowances and charges: an allowance's VAT category after an empty one, in both syntaxes: read, without a finding

#### REQ-003-PRS-F011: Parties

**Description**: The seller, the buyer, the payee and the seller's tax representative SHALL be read as [REQ-003-PRS-F002](#req-003-prs-f002-reading-choices) says, with these choices where the bindings leave room:

- **Parties**:
  - The identifiers (BT-29, BT-46) are, in CII, every `ram:ID` and every `ram:GlobalID` with a `schemeID` of the party, in UBL every `cac:PartyIdentification/cbc:ID`, except the seller's with scheme `SEPA`, which is the bank assigned creditor identifier (BT-90);
    - a `ram:GlobalID` without `schemeID` identifies nothing (CEN's rules too take a `ram:GlobalID` with its scheme) and is left out with a `HAFL-DROPPED` finding.
  - Each identifier's, legal registration identifier's and electronic address's scheme (BT-29-1, BT-30-1, BT-34-1, BT-46-1, BT-47-1, BT-49-1, BT-60-1, BT-61-1) is its element's `schemeID`.
  - The seller's additional legal information (BT-33) is CII's `ram:Description` of the seller and UBL's `cac:PartyLegalEntity/cbc:CompanyLegalForm`, read from the legal entity the seller's name comes from.
  - The model holds identifiers in one order whatever the syntax, those without a scheme first, then those with one, each in document order, as CII's XML Schema orders `ram:ID` before `ram:GlobalID`, so that the CII and UBL forms of one invoice read to equal models.
  - The buyer has one identifier: the first with a scheme, or else the first without, is read, and each further one is left out with a `HAFL-DROPPED` finding (CEN's `CII-SR-450` warns where a CII buyer has both).
  - The contact (BG-6, BG-9) is the first contact element holding one of its terms;
    - an element holding only what the model doesn't hold, such as a CII contact's type code or a UBL contact's fax number, isn't the contact, and each further element holding one of its terms is left out with a `HAFL-DROPPED` finding.
  - The VAT identifier (BT-31, BT-48) is, in CII, the party's `ram:SpecifiedTaxRegistration/ram:ID` with `schemeID` `VA`, in UBL the `cbc:CompanyID` of a `cac:PartyTaxScheme` whose `cac:TaxScheme/cbc:ID` holds `VAT` in any case, as CEN's rules compare it.
  - The seller's tax registration identifier (BT-32) is, in CII, the `ram:SpecifiedTaxRegistration/ram:ID` with `schemeID` `FC`, in UBL the `cbc:CompanyID` of a `cac:PartyTaxScheme` whose `cac:TaxScheme/cbc:ID` holds another value than `VAT`.
  - A CII seller's or buyer's tax registration with another `schemeID`, or none, is left out with a `HAFL-DROPPED` finding naming the party's tax terms, its scheme and its value, the text of any element within it included:
    - EN 16931-3-3 takes these schemes from the reference qualifiers of UNTDID 1153, `VA` for a VAT registration number and `FC` for a fiscal number, and the official rules count no other, so they don't see a VAT identifier either. A scheme they don't count is `VAT`, which some producers write, taking it from the tax type codes of UNTDID 5153 that `ram:TypeCode` holds.
  - A UBL `cac:PartyTaxScheme` of the seller, the buyer or the tax representative whose `cac:TaxScheme` holds no `cbc:ID` is left out with a `HAFL-DROPPED` finding naming the party's tax terms and its value, as CEN's rules count it for neither the VAT identifier nor the tax registration identifier.
  - A CII buyer's registration with `FC`, and a UBL buyer's `cac:PartyTaxScheme` of another tax scheme, are left out without a finding: EN 16931 has no tax registration identifier for the buyer.
  - In CII, the contact point (BT-41, BT-56) is `ram:PersonName`, or `ram:DepartmentName` where the contact holds no person name (EN 16931-3-3 assigns either; CEN's rules warn where both are given, `CII-SR-465` and `CII-SR-466`); a department name beside a person name is left out with a `HAFL-DROPPED` finding.
  - In UBL, address line 3 (BT-162, BT-163) is the first `cac:AddressLine/cbc:Line`.
- **Payee and tax representative (BG-10, BG-11)**:
  - The payee (BG-10) is CII's `ram:ApplicableHeaderTradeSettlement/ram:PayeeTradeParty` and UBL's `cac:PayeeParty`:
    - its name (BT-59) is `ram:Name` and `cac:PartyName/cbc:Name`;
    - its identifier (BT-60) is chosen as the buyer's is, from CII's `ram:ID` and `ram:GlobalID` and from UBL's `cac:PartyIdentification/cbc:ID` other than the one with scheme `SEPA`, which is the bank assigned creditor identifier (BT-90);
    - its legal registration identifier (BT-61) is `ram:SpecifiedLegalOrganization/ram:ID` and `cac:PartyLegalEntity/cbc:CompanyID`.
  - The seller's tax representative (BG-11) is CII's `ram:ApplicableHeaderTradeAgreement/ram:SellerTaxRepresentativeTradeParty` and UBL's `cac:TaxRepresentativeParty`:
    - its name (BT-62) is `ram:Name` and `cac:PartyName/cbc:Name`,
    - its VAT identifier (BT-63) is, in CII, the `ram:SpecifiedTaxRegistration/ram:ID` with `schemeID` `VA`, as CEN's `BR-56` counts only that one (one with another scheme or none is left out with a `HAFL-DROPPED` finding, as a party's is), in UBL read as the seller's is, a `cac:PartyTaxScheme` of another tax scheme than VAT left out with a `HAFL-DROPPED` finding too, as EN 16931 has no tax registration identifier for the tax representative,
    - and its postal address (BG-12) as a party's is.
  - Each of the two, and the elements within it that hold several of its terms, is read from one element.

**Related URS**: REQ-003-URS-F001, REQ-003-URS-F006

**Definition of Done**:

- D056 Parties; Payee and tax representative: a payee and a tax representative with every term, and the seller's additional legal information and legal registration scheme, in both syntaxes, and a buyer's `ram:Description` and `cbc:CompanyLegalForm` not read
- D057 Payee and tax representative: a UBL payee's identifier with scheme `SEPA` read as BT-90 only, and a dropped second UBL payee's not read as BT-90
- D058 Payee and tax representative: a second payee and a second tax representative dropped, in both syntaxes
- D059 Parties; Payee and tax representative: a CII tax representative's VAT identifier without a scheme and one with another scheme dropped, and a UBL one's tax scheme `vat` read as BT-63
- D060 Parties: a CII seller's and buyer's tax registration with `schemeID` `VAT`, with another scheme and without one, each left out with a finding naming its value, alone and beside one with `VA`, one holding an element quoted with that element's text and without a `HAFL-VALUE` finding, a long one shortened, and a CII buyer's with `FC` left out without one
- D061 Parties: a UBL seller's, buyer's and tax representative's `cac:PartyTaxScheme` whose `cac:TaxScheme` has no `cbc:ID`, an empty one, or whose `cac:TaxScheme` is missing, each left out with a finding naming its value
- D062 Parties: for each group read from one element (postal address, contact, legal organisation or entity, BG-29, BG-30, BG-31) and for the VAT identifier, the tax registration identifier, the electronic address and the buyer identifier, in both syntaxes, a second one dropped with a finding naming its term
- D063 Parties: seller identifiers with and without scheme, in both syntaxes, and a UBL seller identifier with scheme `SEPA` left out
- D064 Parties: a CII contact with a department name alone, and with a department name beside a person name
- D065 Parties: the identifiers in the model's order from UBL and CII, a buyer's identifier with a scheme read before one without, and a CII `ram:GlobalID` without `schemeID` left out
- D066 Parties: a contact element holding only a type code (CII) or a fax number (UBL) before the contact
- D067 Parties: the seller's and the buyer's electronic address, in both syntaxes: read with its scheme (BT-34-1, BT-49-1)
- D068 Parties: KoSIT case 02.01a, in both syntaxes: the buyer's legal registration identifier read with its scheme (BT-47-1)
- D069 Parties: a party's tax registration left out: its finding names the party's tax terms and, in CII, the registration's scheme
- D070 Parties: a UBL buyer's `cac:PartyTaxScheme` of another tax scheme than VAT: left out without a finding
- D071 Parties: a UBL address's two `cac:AddressLine`: the first read as address line 3, the second left out with a `HAFL-DROPPED` finding
- D072 Payee and tax representative: a UBL tax representative's `cac:PartyTaxScheme` of another tax scheme than VAT: left out with a `HAFL-DROPPED` finding naming the scheme and the value
- D073 Payee and tax representative: a tax representative's second postal address and second VAT identifier, and a payee's second legal organisation or entity, in both syntaxes: left out with a `HAFL-DROPPED` finding
- D074 Parties: the seller's tax registration identifier (BT-32) beside its VAT identifier, in both syntaxes: both read, without a finding
- D075 Parties: a buyer's second identifier, neither with a scheme, in both syntaxes: the first read, the second left out with a `HAFL-DROPPED` finding
- D076 Parties: a UBL seller with a second legal entity: name, legal registration identifier and additional legal information (BT-33) from the first alone
- D077 Payee and tax representative: a payee's identifier with a scheme after one without, in both syntaxes: read, the other left out with a `HAFL-DROPPED` finding

#### REQ-003-PRS-F012: References, supporting documents, delivery and period

**Description**: The document references, the supporting documents, the preceding invoices, the delivery information and the invoicing period SHALL be read as [REQ-003-PRS-F002](#req-003-prs-f002-reading-choices) says, with these choices where the bindings leave room:

- **Document references (BT-11 to BT-19)**:
  - In CII:
    - the project reference (BT-11) is `ram:ApplicableHeaderTradeAgreement/ram:SpecifiedProcuringProject/ram:ID`;
    - the contract, purchase order and sales order references (BT-12, BT-13, BT-14) are the `ram:IssuerAssignedID` of the agreement's `ram:ContractReferencedDocument`, `ram:BuyerOrderReferencedDocument` and `ram:SellerOrderReferencedDocument`;
    - the receiving and despatch advice references (BT-15, BT-16) the `ram:IssuerAssignedID` of `ram:ApplicableHeaderTradeDelivery`'s `ram:ReceivingAdviceReferencedDocument` and `ram:DespatchAdviceReferencedDocument`;
    - the tender or lot reference (BT-17) and the invoiced object identifier (BT-18) the `ram:IssuerAssignedID` of the agreement's `ram:AdditionalReferencedDocument` with the type code `50` and `130`,
      - BT-18's scheme (BT-18-1) its `ram:ReferenceTypeCode` or else the `schemeID` of its `ram:IssuerAssignedID`; a differing `schemeID` beside a `ram:ReferenceTypeCode`, and a `ram:ReferenceTypeCode` in a document without an identifier, are left out with a `HAFL-DROPPED` finding;
    - and the buyer accounting reference (BT-19) `ram:ApplicableHeaderTradeSettlement/ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID`.
  - In UBL they are
    - `cac:ProjectReference/cbc:ID`, in a credit note, which has no project reference element, the `cbc:ID` of the `cac:AdditionalDocumentReference` with the document type code `50`;
    - `cac:ContractDocumentReference/cbc:ID`;
    - `cac:OrderReference/cbc:ID` and `cac:OrderReference/cbc:SalesOrderID`;
    - `cac:ReceiptDocumentReference/cbc:ID` and `cac:DespatchDocumentReference/cbc:ID`;
    - `cac:OriginatorDocumentReference/cbc:ID`;
    - the `cbc:ID` of the `cac:AdditionalDocumentReference` with the document type code `130`, its scheme the `schemeID`;
    - and `cbc:AccountingCost`.
  - These are the elements KoSIT's reading stylesheet reads them from; where Haflinger reads one differently, [ITEM-006](../backlog/item-006-upstream-reports.md) records it.
  - A type code counts with the whitespace around it removed; an additional document of another type code, or without one, is a supporting document (BG-24) or is left out as one, and a line's (BT-128) isn't the invoice's.
  - Each reference is a term the model holds once (REQ-003-PRS-F002, Repeated values); an order reference of `NA`, which Peppol writes where there is only a sales order reference, is read as written.
- **Supporting documents (BG-24)**: an additional document's type code decides what it is.
  - In CII:
    - a supporting document is each `ram:ApplicableHeaderTradeAgreement/ram:AdditionalReferencedDocument` with the type code `916`, to which EN 16931-3-3 binds the group, with
      - its reference (BT-122) `ram:IssuerAssignedID`,
      - its description (BT-123) `ram:Name`,
      - its external location (BT-124) `ram:URIID`
      - and its attached document (BT-125) `ram:AttachmentBinaryObject`;
    - one of another type code than `916`, `50` and `130`, or without one, that holds a reference, description, location or attached document is left out with a `HAFL-DROPPED` finding.
  - In UBL, it is each `cac:AdditionalDocumentReference` other than those of BT-18's type code `130` and, in a credit note, of BT-11's `50`, whatever its type code, with `cbc:ID`, `cbc:DocumentDescription`, `cac:Attachment/cac:ExternalReference/cbc:URI` and `cac:Attachment/cbc:EmbeddedDocumentBinaryObject`.
  - An additional document that by its type code is BT-11's (in a UBL credit note), BT-17's (in CII) or BT-18's holds only that reference's identifier: a description, location or attached document in it is left out with a `HAFL-DROPPED` finding, and it is no supporting document, even without an identifier.
  - Supporting documents are read in document order; one holding only an attached document is read, and CEN's rules report its missing reference (`BR-52`), or in UBL its XML Schema, which requires `cbc:ID`, and one holding none of the four terms is neither read nor reported.
  - The attached document is its element's text decoded as Base64, after removing the XML whitespace within it (the exception of [REQ-001-URS-NF001](req-001-core.md#req-001-urs-nf001-values-exactly-as-they-are)), with its media type (BT-125-1) and file name (BT-125-2) the element's `mimeCode` and `filename`.
    - Either may be missing, and the attached document is read without it: CEN's rules report it in UBL (`UBL-DT-06`, `UBL-DT-07`), and Factur-X's XML Schemas, which require both, in CII; CII D16B, and so XRechnung, allows it.
    - An element holding no text is no attached document, its attributes not read, as an element holding only a scheme isn't an identifier.
    - A further attached document in a CII supporting document, which CII D16B allows and EN 16931 doesn't, is left out with a `HAFL-DROPPED` finding.
  - Reading's findings name an attached document by its file name, shortened where it is long, and the length of its text, not by its content.
  - KoSIT's stylesheets also give BT-17's and BT-18's additional documents as supporting documents ([ITEM-006](../backlog/item-006-upstream-reports.md)).
- **Preceding invoices, delivery and invoicing period**:
  - Each preceding invoice reference (BG-3) is CII's `ram:ApplicableHeaderTradeSettlement/ram:InvoiceReferencedDocument`, which CII D16B allows once, with `ram:IssuerAssignedID` and the date `ram:FormattedIssueDateTime/qdt:DateTimeString`, or UBL's `cac:BillingReference/cac:InvoiceDocumentReference`, with `cbc:ID` and `cbc:IssueDate`; a reference holding neither is left out.
  - The delivery information (BG-13) comes
    - from CII's `ram:ApplicableHeaderTradeDelivery`: the deliver to party's name (BT-70), location identifier (BT-71) and address (BG-15) from `ram:ShipToTradeParty`, its identifier chosen as the buyer's is, and the delivery date (BT-72) from `ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime`;
    - in UBL from the first `cac:Delivery` holding one of its terms: `cac:DeliveryParty/cac:PartyName/cbc:Name`, `cac:DeliveryLocation/cbc:ID`, `cbc:ActualDeliveryDate` and `cac:DeliveryLocation/cac:Address`, read as a party's postal address is.
  - The invoicing period (BG-14) is CII's `ram:BillingSpecifiedPeriod` with `ram:StartDateTime` and `ram:EndDateTime`, UBL's first `cac:InvoicePeriod` holding `cbc:StartDate` or `cbc:EndDate`.

**Related URS**: REQ-003-URS-F001, REQ-003-URS-F006

**Definition of Done**:

- D078 Document references: every document reference (BT-11 to BT-19) in both syntaxes, and the project reference of a UBL credit note
- D079 Document references; Supporting documents: supporting documents with every term in both syntaxes, and in a UBL credit note beside its project reference
- D080 Supporting documents; Document references: a CII additional document with another type code and one without a type code dropped, also holding only its reference and after a supporting document, and a UBL one with another type code than `130` read as a supporting document
- D081 Supporting documents: an attached document with its media type and file name in both syntaxes and in a UBL credit note, its bytes those of the Base64 text, and one written with line breaks and spaces read to the same bytes
- D082 Supporting documents: a supporting document holding only an attached document read, in both syntaxes, and reported by `BR-52` or UBL's XML Schema
- D083 Supporting documents: an attached document without media type and without file name read without them, and one holding no text not read, in both syntaxes
- D084 Supporting documents: text that isn't Base64, holding a no-break space, without its padding, and with bits beyond its bytes (`QR==`), missing with one `HAFL-VALUE`, in both syntaxes, the last two also refused by the XML Schemas
- D085 Supporting documents: a large attachment's findings, from reading and from the XML Schema, under 1,000 characters, a long file name and the quoted Base64 shortened
- D086 Supporting documents: a second attached document in a CII supporting document dropped, its finding naming its file name and the length of its text, not its content
- D087 Supporting documents: an attached document in BT-17's and BT-18's additional documents dropped in CII, and in BT-18's in UBL
- D088 Supporting documents: a CII additional document of another type code holding only an attached document dropped
- D089 Supporting documents: a description or location in BT-17's and BT-18's additional documents dropped in CII, and in BT-18's in UBL, with and without an identifier
- D090 Document references: a second contract reference and a second invoiced object identifier dropped, each finding naming its value
- D091 Document references: a CII invoiced object identifier's scheme as `schemeID`, beside a differing `ram:ReferenceTypeCode`, and a `ram:ReferenceTypeCode` without an identifier
- D092 Document references: a tender or lot reference holding elements reported once
- D093 Supporting documents: a supporting document's repeated type code reported as BG-24's
- D094 Document references: a CII line's additional document with type code `130` read as the line's BT-128, not the invoice's BT-18, and an additional document of another type code read as neither BT-17 nor BT-18
- D095 Preceding invoices, delivery and invoicing period: two preceding invoices in UBL, with and without a date, and a reference holding neither term in both syntaxes
- D096 Preceding invoices, delivery and invoicing period: delivery information and invoicing period in both syntaxes, a deliver to location with and without scheme
- D097 Preceding invoices, delivery and invoicing period: a UBL `cac:Delivery` and `cac:InvoicePeriod` holding none of their group's terms before the ones that hold them
- D098 Preceding invoices, delivery and invoicing period: a second UBL `cac:Delivery` dropped
- D099 Document references: an additional document whose type code `130` has whitespace around it, in both syntaxes: read as the invoiced object identifier with its scheme (BT-18-1), in UBL the `schemeID`
- D100 Supporting documents: two supporting documents, in both syntaxes, the UBL ones without a type code: both read, in document order
- D101 Preceding invoices, delivery and invoicing period: a CII preceding invoice: read with its number and date
- D102 Document references: each document reference given twice, in both syntaxes: the first read, the second left out with a `HAFL-DROPPED` finding
- D103 Document references: a UBL order reference of `NA` beside a sales order reference: read as `NA`
- D104 Supporting documents: a CII additional document of another type code or without one, holding only a description, a location or an attached document: left out with a `HAFL-DROPPED` finding
- D105 Supporting documents: a description, a location or an attached document in the additional document of a UBL credit note's project reference: left out with a `HAFL-DROPPED` finding, the document no supporting document, also without an identifier
- D106 Supporting documents: a supporting document holding none of its terms, in both syntaxes: not read, without a finding
- D107 Preceding invoices, delivery and invoicing period: two CII deliver to location identifiers, the second with a scheme: that one read, the other left out with a `HAFL-DROPPED` finding

#### REQ-003-PRS-F013: Payment instructions

**Description**: The payment instructions and payment terms SHALL be read as [REQ-003-PRS-F002](#req-003-prs-f002-reading-choices) says, with these choices where the bindings leave room:

- **Payment instructions (BG-16)**:
  - EN 16931 gives an invoice one payment means, which the syntaxes repeat once for each account it is paid to.
  - In CII, each `ram:SpecifiedTradeSettlementPaymentMeans` holding a value is a payment means, in UBL each `cac:PaymentMeans`.
  - The means code (BT-81, `ram:TypeCode`, `cbc:PaymentMeansCode`) is the first one given; a payment means with another code is left out with the accounts, card and mandate it holds, with a `HAFL-DROPPED` finding, as KoSIT's stylesheet tells payment means apart by their code alone.
  - Of the payment means kept, the text (BT-82, `ram:Information`, the `name` of `cbc:PaymentMeansCode`) and, in UBL, the remittance information (BT-83, `cbc:PaymentID`) are the first given;
    - another value of either is left out with a `HAFL-DROPPED` finding, and the payment means holding it is kept with its accounts, as payment means are told apart by their code alone.
  - Each account of the payment means kept is a credit transfer (BG-17):
    - in CII `ram:PayeePartyCreditorFinancialAccount`, with
      - the account (BT-84) its `ram:IBANID` or else its `ram:ProprietaryID` (a `ram:ProprietaryID` beside a `ram:IBANID` is left out with a `HAFL-DROPPED` finding),
      - the name (BT-85) its `ram:AccountName`
      - and the provider (BT-86) the payment means' `ram:PayeeSpecifiedCreditorFinancialInstitution/ram:BICID`, which, in a payment means without an account, is left out with a `HAFL-DROPPED` finding;
    - in UBL `cac:PayeeFinancialAccount`, with `cbc:ID`, `cbc:Name` and `cac:FinancialInstitutionBranch/cbc:ID`.
  - The card (BG-18: CII `ram:ApplicableTradeSettlementFinancialCard` with `ram:ID` and `ram:CardholderName`, UBL `cac:CardAccount` with `cbc:PrimaryAccountNumberID` and `cbc:HolderName`) comes from the first payment means holding one, and so do, for the direct debit (BG-19), the UBL `cac:PaymentMandate` (BT-89 `cbc:ID`, BT-91 `cac:PayerFinancialAccount/cbc:ID`) and the CII debited account (BT-91, `ram:PayerPartyDebtorFinancialAccount/ram:IBANID`).
  - Outside the payment means:
    - in CII the remittance information (BT-83) is `ram:PaymentReference`, the mandate reference (BT-89) `ram:SpecifiedTradePaymentTerms/ram:DirectDebitMandateID` and the creditor identifier (BT-90) `ram:CreditorReferenceID`;
    - in UBL the creditor identifier is the `cac:PartyIdentification/cbc:ID` with scheme `SEPA` of the payee read, or else of the seller (a further `cac:PayeeParty`, left out, gives none), and only beside a `cac:PaymentMandate`: without one there is no direct debit, and such an identifier is left out with a `HAFL-DROPPED` finding, as is the seller's beside the payee's.
  - A scheme counts with the whitespace around it removed, like any value.
  - The payment terms (BT-20) are CII's `ram:SpecifiedTradePaymentTerms/ram:Description` and UBL's `cac:PaymentTerms/cbc:Note`.

**Related URS**: REQ-003-URS-F001, REQ-003-URS-F006

**Definition of Done**:

- D108 a payment means repeated for a second account, with its text repeated, read as one with two credit transfers, and one with another means code dropped with what it holds, also before a further one with the first code, in both syntaxes
- D109 a CII account as `ram:ProprietaryID`, and as `ram:IBANID` beside a `ram:ProprietaryID`
- D110 a card, a direct debit and the creditor identifier in both syntaxes, the UBL payee's before the seller's, which is dropped, and a UBL creditor identifier without a mandate dropped
- D111 an invoice without payment means
- D112 a repeated payment means with another text or remittance information keeping its account
- D113 a CII BIC without an account dropped
- D114 an account's name and provider (BT-85, BT-86) and the remittance information (BT-83), in both syntaxes: read
- D115 a UBL seller identifier whose scheme `SEPA` has whitespace around it: BT-90's, not a seller identifier
- D116 the payment terms (BT-20), in both syntaxes: read, also without payment means
- D117 an empty CII payment means: none, without a finding
- D118 a second card, a second UBL mandate and a second CII debited account in a further payment means: the first read, the second left out with a `HAFL-DROPPED` finding

#### REQ-003-PRS-F014: Invoice lines

**Description**: The invoice lines SHALL be read as [REQ-003-PRS-F002](#req-003-prs-f002-reading-choices) says, with these choices where the bindings leave room:

- **Line details (BG-25, BG-26, BG-29, BG-31, BG-32)**:
  - The line note (BT-127) is CII's `ram:AssociatedDocumentLineDocument/ram:IncludedNote/ram:Content` and UBL's `cbc:Note`.
  - The line period (BG-26) is read as the invoicing period is: CII's `ram:SpecifiedLineTradeSettlement/ram:BillingSpecifiedPeriod` with its start (BT-134) `ram:StartDateTime` and its end (BT-135) `ram:EndDateTime`, UBL's first `cac:InvoicePeriod` of the line holding `cbc:StartDate` or `cbc:EndDate`;
    - a further one holding either is left out with a `HAFL-DROPPED` finding.
  - The price details (BG-29) come from CII's `ram:SpecifiedLineTradeAgreement` and UBL's `cac:Price`.
    - In CII the gross price (BT-148) is `ram:GrossPriceProductTradePrice/ram:ChargeAmount` and the price discount (BT-147) its `ram:AppliedTradeAllowanceCharge/ram:ActualAmount`; in UBL both come from the price's `cac:AllowanceCharge`, the discount its `cbc:Amount` and the gross price its `cbc:BaseAmount`.
    - Only an allowance holding one of these amounts gives them: one whose charge indicator is `false` or `0`, or that has no charge indicator, since EN 16931 has no charge on a price (CEN's `CII-SR-119` warns of a CII one without its indicator).
    - A charge on the price, which Factur-X EXTENDED allows, one whose indicator is neither, an empty one included, and a further allowance are left out with a `HAFL-DROPPED` finding.
    - The base quantity (BT-149) is UBL's `cbc:BaseQuantity` and, in CII, the `ram:BasisQuantity` of the net price, to which the net price (BT-146) applies, or else of the gross price; its unit (BT-150) is the `unitCode` of the same element, or of the other where only that one gives a unit.
    - A gross price's base quantity or unit that differs from the net price's is left out with a `HAFL-DROPPED` finding.
  - The item (BG-31) is CII's `ram:SpecifiedTradeProduct` and UBL's `cac:Item`:
    - the description (BT-154) `ram:Description` and `cbc:Description`,
    - the seller's and the buyer's identifiers (BT-155, BT-156) `ram:SellerAssignedID` and `ram:BuyerAssignedID`, `cac:SellersItemIdentification/cbc:ID` and `cac:BuyersItemIdentification/cbc:ID`,
    - and the standard identifier (BT-157) `ram:GlobalID` and `cac:StandardItemIdentification/cbc:ID`, with its scheme (BT-157-1) the element's `schemeID`; one without a scheme is read without one, which CEN's rules report (`BR-64`).
    - Each classification identifier (BT-158) is a `ram:DesignatedProductClassification/ram:ClassCode` and a `cac:CommodityClassification/cbc:ItemClassificationCode` holding a value, in document order, with its scheme (BT-158-1) the element's `listID` and the scheme's version (BT-158-2) its `listVersionID`, which KoSIT's reading stylesheet reads too;
      - one without a scheme is read without one, which CEN's rules report (`BR-65`), and an element holding only these attributes is not read, as a standard identifier (BT-157) holding only its `schemeID` isn't.
    - The country of origin (BT-159) is `ram:OriginTradeCountry/ram:ID` and `cac:OriginCountry/cbc:IdentificationCode`.
    - Each item attribute (BG-32) is a `ram:ApplicableProductCharacteristic` or `cac:AdditionalItemProperty` holding its name (BT-160), `ram:Description` or `cbc:Name`, or its value (BT-161), `ram:Value` or `cbc:Value`, in document order;
      - one holding only one of them is read with it, which CEN's rules report (`BR-54`), or, for a UBL one without its name, UBL's XML Schema, and one holding neither is not read.
      - An attribute holds its name and its value once: a further one is left out with a `HAFL-DROPPED` finding.
      - A CII attribute's `ram:TypeCode` or `ram:ValueMeasure`, the forms of a name and a value that only Factur-X EXTENDED allows, is left out with a `HAFL-DROPPED` finding.
- **Line allowances and charges (BG-27, BG-28)**:
  - Read as the document's are (BG-20, BG-21), in document order, told apart by the charge indicator, from each CII `ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeAllowanceCharge` and each UBL `cac:AllowanceCharge` of the line itself, not of its price, which gives the price discount (BT-147):
    - the amount (BT-136, BT-141) `ram:ActualAmount` and `cbc:Amount`,
    - the base amount (BT-137, BT-142) `ram:BasisAmount` and `cbc:BaseAmount`,
    - the percentage (BT-138, BT-143) `ram:CalculationPercent` and `cbc:MultiplierFactorNumeric`,
    - the reason (BT-139, BT-144) `ram:Reason` and `cbc:AllowanceChargeReason`,
    - and its code (BT-140, BT-145) `ram:ReasonCode` and `cbc:AllowanceChargeReasonCode`.
  - EN 16931 gives a line's allowance or charge no VAT category, which is the line's (BG-30): a `ram:CategoryTradeTax` or `cac:TaxCategory` in one is not read, as an element outside EN 16931 isn't.
- **Line references (BT-128, BT-132, BT-133)**:
  - The invoice line object identifier (BT-128) and its scheme are read as the invoice's BT-18 and BT-18-1 are, from the line's additional document of the type code `130`:
    - in CII the `ram:IssuerAssignedID` of `ram:SpecifiedLineTradeSettlement/ram:AdditionalReferencedDocument`, its scheme (BT-128-1) the `ram:ReferenceTypeCode` or else the `schemeID` of its `ram:IssuerAssignedID`,
      - a differing `schemeID` beside a `ram:ReferenceTypeCode`, and a `ram:ReferenceTypeCode` in a document without an identifier, left out with a `HAFL-DROPPED` finding;
    - in UBL the `cbc:ID` of the line's `cac:DocumentReference`, its scheme the `schemeID`.
  - A line's additional document of another type code, or without one, that holds an identifier is left out with a `HAFL-DROPPED` finding, as EN 16931 binds a line's additional document to BT-128 alone;
    - a description or location in it, or in BT-128's (`ram:Name`, `ram:URIID`, `ram:AttachmentBinaryObject`; `cbc:DocumentDescription`, `cac:Attachment`), is no term of the model, and no supporting document (BG-24), which EN 16931 has only for the invoice: it is ignored without a finding, as an element outside EN 16931 is.
  - The referenced purchase order line reference (BT-132) is CII's `ram:SpecifiedLineTradeAgreement/ram:BuyerOrderReferencedDocument/ram:LineID` and UBL's `cac:OrderLineReference/cbc:LineID`.
  - The line's buyer accounting reference (BT-133) is CII's `ram:SpecifiedLineTradeSettlement/ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID` and UBL's `cbc:AccountingCost`.
  - Each is a term the model holds once (REQ-003-PRS-F002, Repeated values).

**Related URS**: REQ-003-URS-F001, REQ-003-URS-F006

**Definition of Done**:

- D119 Line references: the line references (BT-128, BT-132, BT-133) in both syntaxes, and in a UBL credit note
- D120 Line references: a CII line object identifier's scheme as `schemeID`, beside a differing `ram:ReferenceTypeCode`, and a `ram:ReferenceTypeCode` without an identifier
- D121 Line references: a line's additional document of another type code and one without a type code dropped, in both syntaxes, each finding naming BT-128, not an element, and a second one of the type code `130` dropped
- D122 Line references: a description and location in BT-128's document ignored without a finding, in both syntaxes
- D123 Line allowances and charges; Line details: a line with every term of BT-127 and BG-26 to BG-31 the model holds in both syntaxes, and a UBL credit note's item, price and line period
- D124 Line allowances and charges; Line details: a line's allowances and charges with every term in both syntaxes, and a UBL credit note's line allowance and charge, in document order, with indicators `1`, `0` and one that is neither (left out, one `HAFL-DROPPED`), a VAT category in one not read, and the allowance of a UBL line's price read as the price discount, not as a line allowance
- D125 Line details: KoSIT case 01.01a's item classification in both syntaxes
- D126 Line details: two item classifications, one with a scheme version and one without, and a country of origin, in both syntaxes
- D127 Line details: a classification without a scheme read without one, and one holding only its scheme not read, in both syntaxes
- D128 Line details: a second country of origin dropped, and a classification and a country of origin holding an element (missing, one `HAFL-VALUE` each), in both syntaxes
- D129 Line details: a UBL credit note's classification and country of origin
- D130 Line details: two item attributes in both syntaxes, in document order, and a UBL credit note's
- D131 Line details: an attribute with only a name, one with only a value, and one holding neither, in both syntaxes, the official rules or UBL's XML Schema reporting the first two
- D132 Line details: a CII attribute's `ram:TypeCode` and `ram:ValueMeasure` dropped
- D133 Line details: an attribute's second name and its second value dropped, in both syntaxes
- D134 Line details: a line period with only a start and with only an end, in both syntaxes
- D135 Line details: a UBL line's `cac:InvoicePeriod` holding only a term the model doesn't read before the one holding its terms, and a second one holding a start dropped
- D136 Line details: a CII base quantity in the gross price alone, in the net price alone, and in both, the same, differing in value or in unit (the gross price's dropped), with a unit on one of them only, a CII net price's holding only its unit, and the gross price's not an `xs:decimal`
- D137 Line details: a charge on the price, a price allowance whose indicator is neither, and a second price allowance, dropped in both syntaxes, and in both a price allowance without an indicator read, and one with an empty indicator dropped
- D138 Line details: a price allowance without an amount before one with an amount, in both syntaxes
- D139 Line details: a CII gross price without a discount
- D140 Line details: a UBL price discount without a gross price
- D141 Line details: a standard identifier without a scheme
- D142 Line references: an attached document in BT-128's document, in both syntaxes: ignored without a finding
- D143 Line references: a second BT-132 and a second BT-133, in both syntaxes: the first read, the second left out with a `HAFL-DROPPED` finding
- D144 Line references: a line's additional document of another type code holding only a description, a location or an attached document, in both syntaxes: ignored without a finding
- D145 Line details: a second CII line period: left out with a `HAFL-DROPPED` finding
- D146 Line details: a standard identifier holding only its scheme, in both syntaxes: not read, without a finding

#### REQ-003-PRS-F015: Factur-X EXTENDED terms

**Description**: Factur-X EXTENDED's sub-lines, logistics service charges and other terms SHALL be read as [REQ-003-PRS-F002](#req-003-prs-f002-reading-choices) says, with these choices where the bindings leave room:

- **Sub-lines and logistics service charges of Factur-X EXTENDED**:
  - In a CII invoice whose BT-24 names Factur-X EXTENDED ([REQ-002-PRS-F003](req-002-conformance.md#req-002-prs-f003-rule-sets)), an invoice line that has a subtype (`ram:AssociatedDocumentLineDocument/ram:LineStatusReasonCode`, Factur-X's `BT-X-8`) whose text isn't exactly `DETAIL`, such as `GROUP` or `INFORMATION`, or an empty one, is left out with a `HAFL-DROPPED` finding naming BG-25, its subtype and its identifier (BT-126):
    - FeRD's EXTENDED rules count only lines without a subtype or of the subtype `DETAIL`, compared as written, in the totals (`BR-FXEXT-CO-13`), so that the model's lines sum to BT-106 as the invoice's do.
  - A line without a subtype, and one of the subtype `DETAIL`, is read, within a group (`ram:ParentLineID`) too.
  - Each logistics service charge (`ram:ApplicableHeaderTradeSettlement/ram:SpecifiedLogisticsServiceCharge`, BG-X-42) holding a value is a logistics charge of the model, which EXTENDED counts in the totals and the VAT breakdown beside the document's charges:
    - its description (`ram:Description`, BT-X-271),
    - amount (`ram:AppliedAmount`, BT-X-272),
    - and VAT category code (BT-X-273) and rate (BT-X-274) from its `ram:AppliedTradeTax`, chosen as a line's VAT information (BG-30) is, another tax left out with a `HAFL-DROPPED` finding.
  - In an invoice of another profile, whose rules count every line and no logistics service charge, the line is read as an invoice line and the charge not at all; their rules report either element.
  - The profile is the one the BT-24 read names; where validation chooses another, for a BT-24 with whitespace around it or a second BT-24, it reports that with `HAFL-PROFILE` or reading with `HAFL-DROPPED`.
- **Other Factur-X EXTENDED terms** (REQ-001-PRS-F001), read in CII wherever an invoice holds them, whatever its profile, as ALYF's European e-Invoice app for ERPNext writes them in any:
  - The payment schedule is each `ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradePaymentTerms` holding a value of the payment schedule (its description, due date, partial amount or discount terms; one holding only a direct debit mandate, BT-89, is none), in order, where the invoice holds more than one or one holds a partial amount (`ram:PartialPaymentAmount`, BT-X-275) or discount terms (`ram:ApplicableTradePaymentDiscountTerms`, BG-X-44), each with
    - its description (BT-20, `ram:Description`),
    - due date (BT-9, `ram:DueDateDateTime/udt:DateTimeString`),
    - partial amount
    - and discount terms:
      - `ram:BasisDateTime/udt:DateTimeString` (BT-X-282),
      - `ram:BasisPeriodMeasure` (BT-X-283) with its `unitCode` (BT-X-284),
      - `ram:BasisAmount` (BT-X-285),
      - `ram:CalculationPercent` (BT-X-286)
      - and `ram:ActualDiscountAmount` (BT-X-287).
  - A term's further partial amount is left out with a `HAFL-DROPPED` finding, and penalty terms aren't read.
  - BT-9 and BT-20 stay the first that holds a value, as without a schedule, a malformed one too, and the further ones, which the schedule holds, are left out without a finding.
  - A single term without partial amount or discount terms gives no schedule: BT-9 and BT-20 hold it.
  - The purchase and sales order dates (BT-X-147, BT-X-146) are the `ram:FormattedIssueDateTime/qdt:DateTimeString` of the `ram:BuyerOrderReferencedDocument` and `ram:SellerOrderReferencedDocument` BT-13 and BT-14 are read from, or, where none of them holds a reference, of the first holding a date; the date of any other of these documents is left out with a `HAFL-DROPPED` finding.
  - A contact's fax number (BT-X-107, BT-X-115) is its `ram:FaxUniversalCommunication/ram:CompleteNumber`, which makes a `ram:DefinedTradeContact` the contact as its other terms do.
  - A line's delivery note (BG-X-83) is its `ram:SpecifiedLineTradeDelivery/ram:DeliveryNoteReferencedDocument`, with `ram:IssuerAssignedID` (BT-X-92), `ram:LineID` (BT-X-93) and `ram:FormattedIssueDateTime/qdt:DateTimeString` (BT-X-94).
  - Dates are read as CII's other dates are.
  - A UBL invoice gives none of them.

**Related URS**: REQ-003-URS-F001, REQ-003-URS-F006

**Definition of Done**:

- D147 Other Factur-X EXTENDED terms: an invoice with two payment terms (BT-9 and BT-20 the first's, a payment schedule of both, no finding; constructed, and FeRD's EXTENDED sample X07 where the maintainer's copy of the package is present)
- D148 Other Factur-X EXTENDED terms: a payment term with a partial amount and discount terms, alone and with a second partial amount (`HAFL-DROPPED`)
- D149 Other Factur-X EXTENDED terms: the order dates, a contact with a fax number alone, and a line's delivery note, in an EXTENDED and in an XRechnung invoice
- D222 Other Factur-X EXTENDED terms: an order document holding only a date before or after the one that gives BT-13 or BT-14, which holds none: no order date, one `HAFL-DROPPED` naming BT-X-147 or BT-X-146; alone: its date, without a finding; two holding only a date: the first's, the second's left out with this finding
- D150 Other Factur-X EXTENDED terms: a second term holding only a direct debit mandate (no schedule) and a first term's malformed due date (BT-9 missing, not the second's)
- D151 Sub-lines and logistics service charges of Factur-X EXTENDED: copies of KoSIT case 01.01a with BT-24 of Factur-X EXTENDED:
  - one whose first line becomes a `DETAIL` line of a `GROUP` line before it, with a line of the subtype `INFORMATION`, an empty one and `DETAIL` with whitespace around it after it (the model's lines those of the case, a `HAFL-DROPPED` naming BG-25 for each line but the `DETAIL` one),
  - one with a logistics service charge, read with its description, amount, VAT category and rate,
  - and one whose charge's tax is another than VAT (`HAFL-DROPPED`)
- D152 Sub-lines and logistics service charges of Factur-X EXTENDED: the same copies with the case's own BT-24, which read every line and give no finding
- D153 Sub-lines and logistics service charges of Factur-X EXTENDED: a line left out for its subtype, also one of `DETAIL` with whitespace around it: its finding names the subtype as written and BT-126
- D154 Sub-lines and logistics service charges of Factur-X EXTENDED: a logistics service charge with another tax before its VAT one: the VAT one read, the other left out with a `HAFL-DROPPED` finding
- D155 Sub-lines and logistics service charges of Factur-X EXTENDED: a CII BT-24 of EXTENDED with whitespace around it: read as EXTENDED, its sub-lines left out and its logistics service charge read, while validation reports `HAFL-PROFILE`
- D156 Other Factur-X EXTENDED terms: several payment terms, and one with a partial amount and discount terms, in an XRechnung invoice: read as a payment schedule
- D157 Sub-lines and logistics service charges of Factur-X EXTENDED: a logistics service charge's second tax of VAT: left out with a `HAFL-DROPPED` finding
- D158 Other Factur-X EXTENDED terms: a single payment term without partial amount and discount terms: no payment schedule
- D159 Other Factur-X EXTENDED terms: a single payment term with a partial amount alone, and one with discount terms alone: a payment schedule of one
- D160 Other Factur-X EXTENDED terms: penalty terms in a payment term: ignored without a finding
- D161 Other Factur-X EXTENDED terms: a UBL invoice with an order date and with two payment terms: no order date and no payment schedule
- D162 Other Factur-X EXTENDED terms: an order date, a delivery note's date and a discount's date not written as `YYYYMMDD`: missing, one `HAFL-VALUE` each

#### REQ-003-PRS-F003: Missing terms

**Description**: A term or group that EN 16931 requires but the invoice lacks SHALL be missing in the model, as REQ-001-PRS-F001 says, without a refusal or a finding from reading.

**Related URS**: REQ-003-URS-F004

**Definition of Done**:

- D163 FeRD's MINIMUM and BASIC WL samples read with no lines and without a finding, and their validation with the rules of their profile gives no `fatal` or `error` finding (from the maintainer's copy of FeRD's package, skipped where it isn't present, [ITEM-002](../backlog/item-002-official-test-material.md))
- D226 a constructed MINIMUM and a constructed BASIC WL invoice, valid with the rules of their profile: read with every term they hold and no lines, without a finding
- D164 a constructed EN 16931 invoice without lines reads, and its validation reports `BR-16`
- D165 an invoice without its seller, buyer and document totals: each missing, no finding

#### REQ-003-PRS-F004: CII and UBL agree

**Description**: For every business case of the KoSIT test suite in both syntaxes, the CII file and the UBL file SHALL read to equal models, except that an optional sum (BT-107, BT-108, BT-113, BT-114) one file gives as zero and the other leaves out counts as agreeing. The model keeps what each file says.

**Related URS**: REQ-003-URS-F003

**Definition of Done**:

- D166 for each business case, the models of its two files are compared, and are equal but for the optional sums and the recorded differences
- D167 differences in the official files themselves are recorded as [REQ-002-PRS-F008](req-002-conformance.md#req-002-prs-f008-differences-in-the-official-files) says
- D168 an optional sum a file gives as zero: read as zero, not as missing

#### REQ-003-PRS-F005: Two readers agree

**Description**: For every file of the KoSIT test suite, every file of the ZUGFeRD corpus selection kept with the tests, and the UBL credit note, KoSIT's reading stylesheet SHALL give the same model as Haflinger's reading, for every term both cover. Files that `read_invoice` refuses, and CEN's unit-test fragments, are not part of this.

**Related URS**: REQ-003-URS-NF001

**Definition of Done**:

- D169 for each file, KoSIT's reading stylesheet gives the same model, for every term both cover
- D170 a difference that is a limit of KoSIT's stylesheet (for example repeated EXTENDED values joined into one) is recorded with its reason
- D171 a scheme or payment instructions that KoSIT's stylesheet gives: still compared, only what it loses evened out

#### REQ-003-PRS-F006: Refusals

**Description**: `read_invoice` SHALL raise `haflinger.InvoiceReadError`, and no other exception, with a reason that names the problem, when the input:

- isn't `bytes` (the reason names its type);
- is not well-formed XML, which includes a byte order mark that contradicts the encoding declaration, or has the PDF header `%PDF-` within its first 1,024 bytes, before any `<`, but isn't a readable PDF;
- contains a document type or entity declaration (REQ-001-PRS-NF001);
- has a root element that is neither a CII invoice nor a UBL invoice or credit note; for a ZUGFeRD 1.0 invoice (`CrossIndustryDocument`) and an Italian FatturaPA invoice the reason names the format, also when it is embedded in a PDF;
- follows an edition other than 2017 ([REQ-002-PRS-F009](req-002-conformance.md#req-002-prs-f009-editions-supported));
- is a PDF that `haflinger.pdf.extract_xml` refuses (REQ-003-PRS-F007), with the exception `extract_xml` raises, or a PDF while the `pdf` extra isn't installed (the reason says so);
- is larger than `max_size`, with `InputTooLargeError` (REQ-001-PRS-NF003).

The encoding an XML declaration names SHALL be read as Python's codecs read the name, as validation reads it ([REQ-002-PRS-F011](req-002-conformance.md#req-002-prs-f011-xml-schema-first)), so that `encoding="UTF8"` is UTF-8, as for KoSIT's validator; an invoice declaring a name Python doesn't know is not well-formed XML. The XML parser, expat, knows UTF-8, UTF-16, ISO-8859-1 and US-ASCII by their own names and reads any other through Python's codecs one byte a character, which misreads UTF-8 under another name: Haflinger reads such an invoice from its decoded text. An invoice in UTF-16 is read by its byte order mark or first bytes; one that names its encoding otherwise than expat does, and an invoice in UTF-32, which expat doesn't read, are refused, a limit, as none has been seen.

**Related URS**: REQ-003-URS-F005

**Definition of Done**:

- D172 an input that isn't `bytes` is refused, the reason naming its type
- D173 XML that is not well-formed, one with a byte order mark that contradicts the encoding declaration, and an input with the PDF header within its first 1,024 bytes that isn't a readable PDF are refused
- D174 a document type or entity declaration is refused
- D175 a root element that is neither a CII invoice nor a UBL invoice or credit note is refused; for a ZUGFeRD 1.0 and a FatturaPA invoice the reason names the format, also when it is embedded in a PDF
- D176 an edition other than 2017 is refused
- D177 a PDF that `extract_xml` refuses is refused with its exception, and a PDF without the `pdf` extra with a reason that says so
- D178 an input larger than `max_size` is refused with `InputTooLargeError`
- D179 a CII invoice with a non-ASCII character declaring `UTF8` or `utf_8`, with and without a UTF-8 byte order mark, reads to the model of the same invoice declaring `UTF-8`, and validates alike
- D180 an XML invoice with `%PDF-` in a comment within its first 1,024 bytes: read as XML
- D181 an empty input, arbitrary bytes and text not in its encoding: `InvoiceReadError`, no other exception
- D182 an invoice in windows-1252 that declares it: its non-ASCII characters read
- D183 an invoice declaring an encoding Python doesn't know: refused, the reason naming it
- D184 an invoice in UTF-16, with and without a byte order mark: read; one in UTF-16 under another name and one in UTF-32: refused

#### REQ-003-PRS-F007: ZUGFeRD PDFs

**Description**: With the extra `pdf` installed, `read_invoice` SHALL read a PDF through its embedded invoice, and `haflinger.pdf.extract_xml(data: bytes, *, max_size: int = …) -> bytes` SHALL return the embedded invoice byte for byte, without parsing it. The embedded invoice is the embedded file whose file specification names it (`/UF`, else `/F`; else the key of the tree of embedded files) `factur-x.xml`, `zugferd-invoice.xml`, `xrechnung.xml` or, for ZUGFeRD 1.0, `ZUGFeRD-invoice.xml`; it is read whatever its syntax. A value on the way to it, in the tree of embedded files, the file specification or the stream, SHALL be read whether it is given directly or as a reference to an object, as the PDF format allows. `extract_xml` SHALL raise `haflinger.NoInvoiceError`, a subclass of `InvoiceReadError`, when the input is a readable PDF that holds none of these files (the reason names the embedded files it holds, or none), whatever else it holds, an XML under another name included, and for no other refusal; a PDF in which none is found and whose catalogue or tree of embedded files is broken, a value of it not of the type the PDF format gives it or a name without its file specification, isn't readable. A value `null`, or a reference to an object that isn't there, counts as if it weren't given, as the PDF format has it (ISO 32000-1, 7.3.9 and 7.3.10); so does a file name or an embedded file of another type in a file specification. An invoice that only the catalogue's `/AF` or an annotation names, outside the tree of embedded files where ZUGFeRD and Factur-X put it, isn't looked for: such a PDF gets `NoInvoiceError`, a limit, as none has been seen. It SHALL raise `InvoiceReadError` when the input isn't a readable PDF or holds more than one of these files (two files of the same name included), and `InputTooLargeError` when the PDF or the file exceeds `max_size` (REQ-001-PRS-NF003). It SHALL also raise `InvoiceReadError` when looking for the invoice would take more than these limits allow, which no ZUGFeRD PDF seen comes near: a tree of embedded files of more than 100 entries, its nodes and files; a stream on the way to the invoice (an object or cross-reference stream) that decodes to more than 2 MB; more than 3 s spent looking for the invoice, except while the calling thread has a profiler set (`sys.setprofile`, or a C profiler such as pyinstrument's), which `extract_xml` leaves as it is, with no time limit then. For the 3 s it SHALL raise `haflinger.TimeLimitError`, a subclass of `InvoiceReadError`, as for every time limit passed (REQ-002-PRS-NF004), and for no other refusal. A ZUGFeRD PDF takes milliseconds; no limit on sizes or counts bounds the time every malformed PDF keeps the parser busy. `extract_xml` SHALL also raise it for an embedded invoice stored with another filter than FlateDecode, or with decode parameters other than none or a `/Predictor` of 1, which changes nothing, as Haflinger inflates the invoice itself so that inflating stops at `max_size`, and for a tree of embedded files nested deeper than 32 levels. Importing `haflinger.pdf` without the extra SHALL raise `ImportError` naming the extra.

**Related URS**: REQ-003-URS-F002 | **Rationale**: A PDF that holds no invoice, such as a scanned paper invoice, is no e-invoice, and a person handles it as paper; one that holds an invoice Haflinger doesn't take out is an e-invoice that failed, and the person needs the reason. A caller tells the two apart by the class, never by the reason's text, which is worded for people. A broken PDF isn't `NoInvoiceError`, as it may have held an invoice.

**Definition of Done**:

- D185 for the vendored ZUGFeRD PDFs (EN 16931, EXTENDED), the model equals that of the embedded XML read on its own, and the extracted bytes equal the embedded file
- D186 for the PDFs of every profile in FeRD's package that embed the XML beside them, the model equals that of the XML, where the maintainer's copy of it is present
- D187 a PDF with UBL embedded as `xrechnung.xml` reads
- D188 a PDF giving each value on the way to the invoice as a reference reads
- D189 a PDF whose invoice is among other embedded files, and one whose file specification names it by `/F` under another key, read
- D190 trees of exactly 100 entries, the last read a node or the invoice, read, and a tree of 101 entries is refused
- D191 a PDF without embedded files, one with a name tree but no embedded files and one with other embedded files are refused with `NoInvoiceError`, from `extract_xml` and from `read_invoice`, each reason naming the files
- D192 input that isn't bytes, an unreadable PDF, one with two invoices, one whose invoice is stored with another filter and one whose invoice is cut off are refused with their reason, with neither `NoInvoiceError` nor `TimeLimitError`
- D193 PDFs whose catalogue, tree of embedded files, a node of it, its `/Kids` or `/Names`, or a file specification in it is of another type, and one whose `/Names` holds a name without a file specification, are refused, not with `NoInvoiceError`
- D194 PDFs giving these values as `null` or as references to missing objects get `NoInvoiceError`
- D195 a PDF reads while a C profiler is set, which stays set
- D196 a PDF whose search passes the time limit gets a `TimeLimitError` from `extract_xml` and from `read_invoice`
- D197 an XML embedded under another name, such as `invoice.xml`: `NoInvoiceError`, naming it
- D198 `NoInvoiceError` and `InputTooLargeError`: each an `InvoiceReadError`, neither the other
- D199 a file specification without an embedded stream, `factur-x.xml` by its `/UF`, a path outside the PDF by its `/F`: refused, that file not read
- D200 a tree of embedded files 32 levels deep: read; one of 33: refused
- D201 an invoice stored with FlateDecode and decode parameters that are `null`, empty or a `/Predictor` of 1: read
- D202 a PDF read while a Python profile function is set: read, the function still set and called meanwhile
- D203 importing `haflinger.pdf` without the extra: `ImportError` naming it
- D204 a file specification without a name: the tree's key names the file
- D205 an invoice only the catalogue's `/AF` names: `NoInvoiceError`
- D206 an object stream just under 2 MB: read; one over it: refused, not with `NoInvoiceError`
- D207 an embedded file that isn't XML: returned by `extract_xml` as it is
- D221 a file name, an embedded file, a filter or a predictor given as `null`, as a reference to a missing object, or, for the first two, as a value of another type: the next value that names it counts, for a file specification without a name the tree's key
- D223 every refusal of `extract_xml` other than those of D191, D194, D197, D205 and D221: not a `NoInvoiceError`; every one other than that of D196: not a `TimeLimitError`
- D224 an invoice stored with FlateDecode and other decode parameters than D201's: refused, naming them
- D225 a PDF larger than `max_size`: `InputTooLargeError` from `extract_xml` and from `read_invoice`

#### REQ-003-PRS-F008: Findings on incoming invoices

**Description**: `read_invoice` SHALL NOT validate: its findings are only those of REQ-003-PRS-F002, REQ-003-PRS-F010, REQ-003-PRS-F011, REQ-003-PRS-F012, REQ-003-PRS-F013, REQ-003-PRS-F014 and REQ-003-PRS-F015, and validation is a separate call (`validate`, REQ-002) on the same bytes. No finding, from reading or validation, SHALL stop an invoice from being read.

**Related URS**: REQ-003-URS-F004, REQ-003-URS-F006

**Definition of Done**:

- D208 a KoSIT file with BT-112 changed by one cent reads with that value and no findings, and `validate` reports `BR-CO-15` for it

#### REQ-003-PRS-F009: A converted copy reads the same

**Description**: For every invoice the round trip writes from the KoSIT suite ([REQ-004-PRS-F006](req-004-outgoing-invoices.md#req-004-prs-f006-round-trip-over-the-kosit-suite)), and the CII invoice of every PDF of the ZUGFeRD corpus selection that `read_invoice` reads and that passes the CII D16B XML Schema, the UBL copy that phax's converter `en16931-cii2ubl` makes SHALL read to the same model as the CII invoice, except for the syntax, an optional sum one gives as zero and the other leaves out (as in REQ-003-PRS-F004), the converter's limits, and where Haflinger reads differently by a choice of REQ-003-PRS-F002, REQ-003-PRS-F010, REQ-003-PRS-F011, REQ-003-PRS-F012, REQ-003-PRS-F013, REQ-003-PRS-F014 or REQ-003-PRS-F015, or by a limit the backlog holds. Amounts are compared by value, as the converter writes them without trailing zeros (`1500.00` as `1500`); their digits as written are REQ-001-PRS-F004's, which Haflinger's own tests check. The converter maps CII to UBL by a mapping of its own, so this checks Haflinger's UBL reading against its CII reading on invoices the suite doesn't hold; it checks the parsing of a value only where the converter writes it anew, such as a CII date `20180413` as `2018-04-13`. The suite's own CII files aren't part of this: KoSIT made their UBL counterparts with the same converter, so REQ-003-PRS-F004 already compares them. The converter refuses CII that fails the XML Schema, and it is Java: it runs in CI, never at runtime ([ADR-005](../arc42/adr/ADR-005-own-mapping-kosit-as-check.md)).

**Related URS**: REQ-003-URS-F003, REQ-003-URS-NF001

**Definition of Done**:

- D209 for each invoice, the converted copy reads to the same model, skipped where the converter isn't named
- D210 each limit of the converter (for example, a price discount of zero it writes where CII gives none, and amounts without trailing zeros) is recorded with its reason, and each of Haflinger's differences with its requirement or backlog item
- D211 a test fails once the converter or Haflinger stops showing a recorded difference
- D212 the corpus invoices left out: exactly those that fail the CII D16B XML Schema
- D213 the copy of case 01.01a: BT-2 written anew, `20160404` as `2016-04-04`

## PRS — Non-Functional

#### REQ-003-PRS-NF001: Embedded files within the limit

**Description**: The XML embedded in a PDF SHALL count against `max_size` (REQ-001-PRS-NF003) as it is decompressed, so that a small PDF can't unpack into an oversized file.

**Related URS**: REQ-003-URS-NF003

**Definition of Done**:

- D214 a PDF of under 1 MB whose embedded file inflates to more than `max_size` is refused without being inflated completely

#### REQ-003-PRS-NF002: Speed

**Description**: Reading the 61.1 MB Peppol invoice of the ZUGFeRD corpus (`PEPPOL/Valid/Qvalia/Large_Invoice_sample2.xml`, at corpus commit `82e886f`) SHALL take at most 10 s, and a file of the KoSIT test suite at most 20 ms, on the reference machine.

**Related URS**: REQ-003-URS-NF002

**Definition of Done**:

- D215 a run against the KoSIT suite and the ZUGFeRD corpus meets the two limits, its figures and the peak memory of reading the 61.1 MB invoice recorded with the release, together with the machine they ran on (processor, Python version) (benchmark)

#### REQ-003-PRS-NF003: Malformed PDFs

**Description**: Every malformed PDF SHALL lead to `InvoiceReadError`, from `read_invoice` and from `extract_xml`, never to another exception.

**Related URS**: REQ-003-URS-NF003

**Definition of Done**:

- D216 the ZUGFeRD corpus's broken PDFs kept with the tests, a truncated PDF and a PDF whose embedded file is not XML get `InvoiceReadError` or a result
- D217 a PDF with deeply nested objects, one whose tree of embedded files has thousands of entries, and one whose tree leads through object streams each just under the limits of REQ-003-PRS-F007 get `InvoiceReadError` within 5 s and 200 MB
- D218 mutated copies of the test PDFs get only `InvoiceReadError` or a result, each within 5 s
- D219 a loop or crash found in a dependency is recorded in the test and reported upstream (inspection)
- D220 a PDF of a few kB with ten object streams of 20 MB each: `InvoiceReadError` within 5 s and 100 MB

## Acceptance Criteria

- Every KoSIT business case in both syntaxes reads to equal models, and KoSIT's stylesheet agrees for every term both cover; the UBL copy phax's converter makes of a written or a corpus invoice reads as the CII invoice.
- ZUGFeRD PDFs read through their embedded XML, which is handed out byte for byte.
- Incomplete invoices read with what they hold; the rules report the rest.
- Every value of a term the model holds that reading leaves out or can't read is reported with a `HAFL-DROPPED` or `HAFL-VALUE` finding.
- Unreadable input is refused with `InvoiceReadError` naming the problem, never another exception.
- Large invoices read within the limits; a PDF can't unpack beyond the size limit.

## Assumptions

- A selection of the ZUGFeRD corpus (Apache-2.0) is vendored with the tests ([ADR-008](../arc42/adr/ADR-008-vendoring-official-files.md)): the Mustang project's PDFs, valid and broken, and broken invoices of other producers, FeRD's and FNFE-MPE's among them, which the corpus passes on under its licence; the samples of FeRD's own package aren't, as its rights of use don't name them ([ITEM-002](../backlog/item-002-official-test-material.md)).
- The official test files include a UBL credit note (Peppol BIS or CEN examples).
- The library bounds the time of looking for the invoice in a PDF, not the time of reading the XML, which grows with its size (REQ-003-PRS-NF002). The bound on PDFs works within the thread: pypdf is pure Python, and a profile function that Python calls on every function call raises once the time is up. Python has one profile function a thread, which a profiler holds; a profiler runs where performance is measured, not where outside input arrives. A caller that reads outside input still runs it where a time limit applies, such as a background job with a timeout; validation has its own time limit ([REQ-002-PRS-NF004](req-002-conformance.md#req-002-prs-nf004-time-limit)).

## Open Questions

None at present.
