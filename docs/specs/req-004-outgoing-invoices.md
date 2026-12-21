# REQ-004: Haflinger Outgoing Invoices — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 0.41 |
| **Date** | 2026-12-21 |
| **Next case key** | D152 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

Sending an invoice: turning the model into the XML and PDF that leave the company. Outgoing invoices are CII only, in three profiles ([ADR-003](../arc42/adr/ADR-003-integrate-dont-implement.md)): XRechnung for public authorities, ZUGFeRD EN 16931 for businesses, and ZUGFeRD EXTENDED for businesses whose invoices carry the Factur-X EXTENDED terms the model holds. Haflinger hands out an invoice only when it passes the XML Schema and the official rules of its profile.

Writing is checked with what the read side has: Haflinger's reader, KoSIT's reading stylesheet, the XML Schema of CII and the official rules; no hand-written expected XML.

Out of scope: writing UBL; sending by e-mail, portal or Peppol (the caller, providers); rendering the readable PDF, and making it PDF/A (the caller); checking what German VAT law asks beyond the official rules of the target profile, such as the time of supply of §14(4) UStG, when writing: the caller checks the written CII with `check_german_vat` (REQ-002-PRS-F012); the Sales Invoice in ERPNext (the app).

Read [REQ-001](req-001-core.md) first: it holds the personas, stories and terms, and the rules every spec follows.

Key constraints: an invoice is handed out only when it passes the rules of its profile, which refuse it, naming what is missing, while the model lacks terms the profile requires ([ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md)); ZUGFeRD PDF handling is in the library, in the optional extra `pdf` ([ADR-001](../arc42/adr/ADR-001-library-and-app.md)).

## User Stories

The personas are [REQ-001's](req-001-core.md#personas).

- REQ-004-P1-1. As the operator, I need the invoice I send to be read by the recipient exactly as it stands in my books.
- REQ-004-P1-2. As the operator, I need Haflinger to stop an invoice the recipient's system would reject, and tell me why, before it leaves.
- REQ-004-P2-1. As the maintainer, I need the writer checked by the official reading and rules, so that I don't have to keep expected XML up to date by hand.
- REQ-004-P3-1. As the integrator, I need one call that turns the model into CII, and one that turns CII and a rendered PDF into a ZUGFeRD PDF.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea

## Terms

- **Round trip**: read a file, write its model as CII, read the result again.
- **Target profile**: the profile named in the model's BT-24, which decides the rules an outgoing invoice must pass.

## URS — Functional

#### REQ-004-URS-F001: Write CII

**Description**: The library SHALL write an invoice model as CII XML.

**Related User Stories**: REQ-004-P3-1

#### REQ-004-URS-F002: Only valid invoices leave

**Description**: The library SHALL hand out a written invoice, as XML or embedded in a PDF, only when it passes the XML Schema and the official rules of its target profile, and SHALL otherwise refuse it with the reasons.

**Related User Stories**: REQ-004-P1-2 | **Rationale**: [ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md); a rejected invoice is a late payment.

#### REQ-004-URS-F003: Read back unchanged

**Description**: A written invoice SHALL read back to the model it was written from, with Haflinger's reader and with KoSIT's.

**Related User Stories**: REQ-004-P1-1, REQ-004-P2-1

#### REQ-004-URS-F004: ZUGFeRD PDFs

**Description**: The library SHALL embed a written invoice into a PDF/A file so that the result is a ZUGFeRD PDF of the invoice's profile.

**Related User Stories**: REQ-004-P3-1

## URS — Non-Functional

#### REQ-004-URS-NF001: Checked by the read side

**Description**: The writer SHALL be tested through the read side and the official rules over the official test files, not against expected XML.

**Related User Stories**: REQ-004-P2-1

#### REQ-004-URS-NF002: Writing adds little to validation

**Description**: Writing SHALL add little to the time validation takes, large invoices included.

**Related User Stories**: REQ-004-P1-2

## PRS — Functional

#### REQ-004-PRS-F001: One entry point

**Description**: `haflinger.write_cii(invoice: Invoice, *, timeout: float = …) -> bytes` SHALL return a CII D16B document, UTF-8 with an XML declaration, when it passes REQ-004-PRS-F004 and REQ-004-PRS-F005.

Otherwise it SHALL raise `haflinger.InvoiceWriteError`, and no other exception, with a reason that names the business term where there is one ([REQ-001-PRS-F005](req-001-core.md#req-001-prs-f005-refusals-and-findings-name-their-subject)) and quotes a value of more than about 200 characters by its start and its end, so that a reason never holds a file a model holds in the wrong place.

`InvoiceWriteError` SHALL carry `findings` and `document`:

- **Before writing**, with no findings and no document, when:
  - the argument isn't an `Invoice`;
  - the `timeout` isn't valid ([REQ-002-PRS-NF004](req-002-conformance.md#req-002-prs-nf004-time-limit));
  - the model's BT-24 is no supported target profile (REQ-004-PRS-F002);
  - a value has the wrong type:
    - an amount, quantity, price or rate that isn't a finite `Decimal`,
    - a date that isn't a `date`, a `datetime` included,
    - a text that isn't a `str`,
    - an attached document (BT-125) that isn't `bytes`,
    - a group that isn't of its class or a tuple of it;
  - a number has more than 1,000 digits in plain notation;
  - a text is empty, has surrounding whitespace, or holds a character XML 1.0 doesn't allow;
  - an attachment holds no content (BT-125), empty bytes included;
  - a note (BG-1) holds neither subject code nor text;
  - a contact (BG-6, BG-9) holds no term;
  - an identifier (BT-18, BT-29, BT-30, BT-34, BT-46, BT-47, BT-49, BT-60, BT-61, BT-71, BT-128, BT-157) or an item classification identifier (BT-158) holds no value;
  - an electronic address (BT-34, BT-49) holds no scheme;
  - a card (BG-18) holds no account number (BT-87);
  - a credit transfer (BG-17) holds a provider (BT-86) but no account (BT-84, BT-85), which CEN's `BR-50` checks only under the means codes `30` and `58`;
  - an attachment holds no media type (BT-125-1) or holds no file name (BT-125-2); EN 16931 requires both, and no official rule checks them in CII D16B, which XRechnung is checked against;
  - payment instructions (BG-16), a credit transfer (BG-17), a direct debit (BG-19), a preceding invoice (BG-3), the delivery information (BG-13), the invoicing period (BG-14), a line period (BG-26), an allowance (BG-20, BG-27), a charge (BG-21, BG-28), a payee (BG-10), a tax representative (BG-11), a supporting document (BG-24), an item attribute (BG-32), a logistics service charge (BG-X-42) or a line's delivery note (BG-X-83) holds no term;
  - the model holds more preceding invoices than CII D16B can, which is one;
  - the buyer holds a tax registration identifier or additional legal information, which only the seller has (BT-32, BT-33), or more than one identifier (BT-46);
  - a line's allowance or charge (BG-27, BG-28) holds a VAT category code or rate, which EN 16931 doesn't give it;
  - the model holds a term without one it needs to be written (BT-111 without BT-6, BT-130 without BT-129, BT-147 without BT-148, BT-150 without BT-149, BT-7 or BT-8 without a VAT breakdown, BG-23);
  - BT-8 holds CII's `5`, `29` or `72` instead of EN 16931's code;
  - or the model holds a Factur-X EXTENDED term and its target profile isn't EXTENDED, or a payment schedule that can't be written ([REQ-004-PRS-F013](#req-004-prs-f013-factur-x-extended-terms)).
- **After writing**, with the written document, when it fails REQ-004-PRS-F004 or REQ-004-PRS-F005, with the findings, or can't be checked by them, with none (for example, larger than the size limit validation accepts, or when the rules don't end within `timeout` or their worker dies, [REQ-002-PRS-NF004](req-002-conformance.md#req-002-prs-nf004-time-limit), [REQ-002-PRS-NF007](req-002-conformance.md#req-002-prs-nf007-calls-that-end-early-and-workers-that-fail)).

**Related URS**: REQ-004-URS-F001, REQ-004-URS-F002

**Definition of Done**:

- D001 a valid invoice: UTF-8 bytes with an XML declaration
- D002 After writing: BT-112 off by one cent: refused with `BR-CO-15` among the findings and with the document, which reads back to the model
- D003 After writing: payment instructions without their means code: refused with `BR-49` for XRechnung and `HAFL-XSD` for EN 16931, with the document
- D004 After writing: a credit transfer without its account: refused with `BR-50`, with the document
- D005 After writing: a preceding invoice without its number: refused with `BR-55`, with the document
- D006 After writing: a line period that ends before it starts: refused with `BR-30`, with the document
- D007 After writing: a supporting document without its reference: refused with `BR-52`, with the document
- D008 After writing: an allowance without its VAT category code: refused with `BR-32` for EN 16931 and XRechnung, with the document
- D009 After writing: a charge without its VAT category code: refused with `BR-37` for EN 16931, with the document
- D010 After writing: an allowance with a VAT rate alone: refused with `BR-32` for XRechnung and `HAFL-XSD` for EN 16931, with the document
- D011 After writing: a deliver to address without its country code: refused with `BR-57` for XRechnung and `HAFL-XSD` for EN 16931, with the document
- D012 After writing: a document validation refuses, as one above its size limit or one whose rules' worker dies: refused with the document and no findings
- D013 After writing: rules that don't end within `timeout`, and a rules' worker that can't be started: refused, naming the reason, with the document
- D014 Before writing: a refusal: no findings and no document
- D015 Before writing: an argument that isn't an `Invoice`, as a `str`: refused
- D016 Before writing: a `timeout` of zero, below it, above a year, not finite, a `bool` or a `str`: refused
- D017 Before writing: each field of a KoSIT invoice's model, and each entry of a tuple, given a value of no type the model takes: refused, naming its term
- D018 Before writing: a float in BT-112 and a `NaN` in BT-115: refused, naming the term
- D019 Before writing: a string in BT-2 and a `datetime` in BT-2: refused, naming the term
- D020 Before writing: a number in place of a text in BT-1, BT-8 and BT-122, and as a classification's scheme (BT-158-1): refused, naming the term
- D021 Before writing: a `str` in place of an attached document (BT-125) or of its bytes: refused
- D022 Before writing: a `str` in place of a group or an identifier (BG-4, BG-6, BG-10, BG-16, BT-30, BT-157): refused, naming the group or term
- D023 Before writing: a list in place of a tuple, as for item attributes (BG-32) and item classifications (BT-158), and a tuple holding something of another class: refused, naming the group or term
- D024 a number of exactly 1,000 digits, also below 1: written
- D025 Before writing: a number of more than 1,000 digits in plain notation: 1,001 digits, `1E+999999999`, and one below 1 with 1,000 digits after the point, its leading `0` making 1,001: refused
- D026 Before writing: an empty text, in BT-27 and BT-77: refused
- D027 Before writing: a text with whitespace around it, `" Example GmbH"` in BT-27, a classification's scheme version (BT-158-2) and a file name (BT-125-2): refused
- D028 a text with a no-break space around it: written, and reads back
- D029 Before writing: a control character in BT-153: refused
- D030 Before writing: an attachment without content, with empty bytes, without media type or without file name: refused, naming the term
- D031 Before writing: a note with neither subject code nor text: refused
- D032 Before writing: a contact without any term, the seller's (BG-6) and the buyer's (BG-9): refused, naming the group
- D033 Before writing: an identifier without value (BT-18, BT-29, BT-30, BT-34, BT-46, BT-47, BT-49, BT-60, BT-61, BT-71, BT-128, BT-157) and an item classification without one (BT-158): refused, naming the term
- D034 Before writing: an electronic address without scheme (BT-34, BT-49): refused, naming it
- D035 Before writing: a group without any term: payment instructions, a credit transfer, a direct debit, a preceding invoice, delivery information, an invoicing period, a line period, an allowance and a charge, of the document and of a line, a payee, a tax representative, a supporting document, an item attribute, a logistics service charge and a line's delivery note: each refused, naming the group
- D036 Before writing: a card without its account number: refused
- D037 Before writing: a credit transfer with a provider alone under the means code `42`: refused
- D038 Before writing: two preceding invoices: refused
- D039 Before writing: a buyer with BT-32, with BT-33 or with two identifiers (BT-46): refused, naming the term
- D040 Before writing: a line's allowance with a VAT category code or a VAT rate, and a line's charge with either: refused
- D041 Before writing: BT-111 without BT-6, BT-130 without BT-129, BT-147 without BT-148 and BT-150 without BT-149: refused, naming both terms
- D042 Before writing: BT-7 and BT-8 without a VAT breakdown: refused, naming BG-23; a BT-7 that isn't a date without one: refused as no date
- D043 Before writing: CII's codes `5`, `29` and `72` in BT-8: refused, naming EN 16931's `3`, `35` and `432`
- D044 Before writing: a refusal within a line: its reason names the line by its position and its BT-126, and says where it has none
- D045 supporting documents given as a list, one holding a file's bytes in place of an `Attachment`, a 100,000-character number with whitespace around it, and a long `str` given as the invoice: each refused with a reason under 1,000 characters
- D046 a text of more than 1,000 characters with whitespace around it: refused, the reason quoting its start and its end

#### REQ-004-PRS-F002: Supported target profiles

**Description**: `write_cii` SHALL write only these target profiles, by their BT-24 exactly as given, and SHALL refuse every other BT-24, the alternative spellings of [REQ-002-PRS-F003](req-002-conformance.md#req-002-prs-f003-rule-sets) and the other editions of [REQ-002-PRS-F009](req-002-conformance.md#req-002-prs-f009-editions-supported) included:

| Target profile | BT-24 |
| :- | :- |
| ZUGFeRD / Factur-X EN 16931, also plain EN 16931 | `urn:cen.eu:en16931:2017` |
| XRechnung 3.0 | `urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0` |
| ZUGFeRD / Factur-X EXTENDED | `urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended` |

`haflinger.TARGET_PROFILES` SHALL hold these BT-24 values, as a tuple in this order, so that a caller chooses BT-24 from it.

**Related URS**: REQ-004-URS-F002

**Definition of Done**:

- D047 `TARGET_PROFILES`: a tuple of exactly the three values, in the table's order
- D048 a model with each of the three target profiles: written, and reads back
- D049 BT-24 of another profile, Peppol BIS or Factur-X MINIMUM: refused, naming BT-24
- D050 BT-24 in an alternative spelling, `urn:cen.eu:en16931:2017:compliant:factur-x.eu:1p0:basic` and `urn:cen.eu:en16931:2017:compliant:factur-x.eu:1p0:extended`: refused, naming BT-24
- D051 BT-24 of another edition, `urn:cen.eu:en16931:2026`: refused, naming BT-24
- D052 a model without BT-24: refused, naming it

#### REQ-004-PRS-F003: Writing choices

**Description**: Each business term SHALL be written to the element the EN 16931 syntax binding for CII (EN 16931-3-3) assigns to it, in the order the CII D16B XML Schema requires, with these choices where the binding leaves room:

- **Missing terms** (`None`, empty tuple) are left out, with any element that would hold nothing but them.
- **Numbers** in plain notation with the digits the model holds: `Decimal("10.50")` stays `10.50`; `Decimal("1E+2")` is written `100` (the exception of [REQ-001-URS-NF001](req-001-core.md#req-001-urs-nf001-values-exactly-as-they-are)).
- **Required elements**: the elements the XML Schema requires and that need no content (`ram:ApplicableHeaderTradeAgreement`, `ram:ApplicableHeaderTradeDelivery` and `ram:ApplicableHeaderTradeSettlement`; in a line, `ram:AssociatedDocumentLineDocument` and `ram:SpecifiedLineTradeSettlement`) are written even when empty.

The terms no choice names, here and in the requirements by subject, are covered by REQ-004-PRS-F004, REQ-004-PRS-F005 and REQ-004-PRS-F006.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D053 Missing terms: a model without optional terms: none of their elements in the document, which reads back
- D054 Numbers: numbers with trailing zeros: written and read back with the same digits
- D055 Numbers: `Decimal("1E+2")` written as `100`, `Decimal("0E+2000")` as `0` and `Decimal("0E-5")` as `0.00000`
- D056 Required elements: an invoice of its BT-24 and one line without terms: each of the five elements written, empty

#### REQ-004-PRS-F008: VAT totals, VAT point date, allowances and charges

**Description**: The VAT totals, the VAT point date and its code, and the invoice's allowances and charges SHALL be written as [REQ-004-PRS-F003](#req-004-prs-f003-writing-choices) says, with these choices where the binding leaves room:

- **VAT totals**: BT-110 as `ram:TaxTotalAmount` with `currencyID` BT-5; BT-111 as a second `ram:TaxTotalAmount` with `currencyID` BT-6.
- **VAT point date (BT-7, BT-8)**:
  - in the first VAT breakdown's `ram:ApplicableTradeTax`, after the exemption reason code:
    - BT-7 as `ram:TaxPointDate/udt:DateString` with `format="102"`,
    - BT-8 as `ram:DueDateTypeCode`, EN 16931's `3`, `35` and `432` as CII's `5`, `29` and `72` and any other code but these CII codes as it is; a model holding one of them is refused before writing, naming EN 16931's ([REQ-001-URS-NF001](req-001-core.md#req-001-urs-nf001-values-exactly-as-they-are)).
  - An invoice with both BT-7 and BT-8 is written, and CEN's rules report it (`BR-CO-03`).
  - Without a VAT breakdown (BG-23), which EN 16931 requires, neither can be written.
- **Allowances and charges (BG-20, BG-21)**:
  - each as a `ram:SpecifiedTradeAllowanceCharge` after the invoicing period, the allowances first, with the charge indicator `false` or `true` as `udt:Indicator`, and, where it holds either, its VAT category code and rate in `ram:CategoryTradeTax` with the type code `VAT`, so that one without either reaches the official rules (`BR-32`, `BR-37`) rather than failing Factur-X's XML Schema.
  - One with a rate but no VAT category code is written without the code, and CEN's rules report it; for EN 16931, Factur-X's XML Schema, which requires the code in `ram:CategoryTradeTax`, refuses it before the rules run.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D057 VAT totals: a VAT total in the accounting currency (BT-111), in a currency of its own and in the invoice's: written as two `ram:TaxTotalAmount`, each with its `currencyID`, and both read back
- D058 VAT point date: a VAT point date (BT-7), for EN 16931 and XRechnung: written as `ram:TaxPointDate` in the VAT breakdown, after its category code, and reads back
- D059 VAT point date: a VAT point date (BT-7) and a VAT point date code (BT-8), each with two VAT breakdowns: written in the first alone
- D060 VAT point date: each VAT point date code of EN 16931, `3`, `35` and `432`: written as CII's `5`, `29` and `72` in the VAT breakdown, and reads back
- D061 VAT point date: another code, `ZZ`: written as it is, refused after writing with `BR-CL-06`, and the document reads back
- D062 VAT point date: the model of a CII file with EN 16931's code `35`: written with CII's `29`, and reads back
- D063 VAT point date: both a VAT point date (BT-7) and its code (BT-8): refused after writing with `BR-CO-03`, and the document reads back
- D064 Allowances and charges: two allowances and a charge, with every term, for EN 16931 and XRechnung: written where this requirement puts them, the allowances first, and read back

#### REQ-004-PRS-F009: Parties

**Description**: The seller, the buyer, the payee and the seller's tax representative SHALL be written as [REQ-004-PRS-F003](#req-004-prs-f003-writing-choices) says, with these choices where the binding leaves room:

- **Parties**:
  - an identifier (BT-29, BT-46) with a scheme as `ram:GlobalID` with that `schemeID`, one without as `ram:ID`; those without come first, as the XML Schema orders the two elements and as reading orders the model (REQ-003-PRS-F011); a model in another order reads back in that one.
  - The seller's tax registration identifier (BT-32) as `ram:SpecifiedTaxRegistration/ram:ID` with `schemeID` `FC`, after the VAT identifier's;
  - the contact point (BT-41, BT-56) as `ram:PersonName`.
  - The legal registration identifier (BT-30, BT-47) with its scheme as `schemeID`;
  - the seller's additional legal information (BT-33) as `ram:Description` after its name.
- **Payee and tax representative (BG-10, BG-11)**:
  - the seller's tax representative as `ram:SellerTaxRepresentativeTradeParty` after the buyer, with its name, its postal address, written as a party's is, and its VAT identifier as `ram:SpecifiedTaxRegistration/ram:ID` with `schemeID` `VA`;
  - the payee as `ram:PayeeTradeParty` in `ram:ApplicableHeaderTradeSettlement` after the invoice currency code, with its identifier, written as a party's is, its name and its legal registration identifier as `ram:SpecifiedLegalOrganization/ram:ID`, with their schemes as `schemeID`.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D065 Parties: identifiers with and without scheme, BT-32, address lines 2 and 3, the subdivision and a contact point: written where this requirement puts them, and read back
- D066 Parties: a seller's identifier with a scheme before one without: read back with the one without first
- D067 Parties; Payee and tax representative: a payee and a tax representative, with every term, and the seller's additional legal information and legal registration scheme, for EN 16931 and XRechnung: written where this requirement puts them, and read back

#### REQ-004-PRS-F010: References, supporting documents, delivery and period

**Description**: The document references, the supporting documents, the preceding invoice, the delivery information and the invoicing period SHALL be written as [REQ-004-PRS-F003](#req-004-prs-f003-writing-choices) says, with these choices where the binding leaves room:

- **Document references (BT-11 to BT-19)**:
  - in `ram:ApplicableHeaderTradeAgreement` after the buyer, in the XML Schema's order:
    - the sales order, purchase order and contract references (BT-14, BT-13, BT-12) as the `ram:IssuerAssignedID` of `ram:SellerOrderReferencedDocument`, `ram:BuyerOrderReferencedDocument` and `ram:ContractReferencedDocument`;
    - the tender or lot reference (BT-17) and the invoiced object identifier (BT-18) each as a `ram:AdditionalReferencedDocument` with `ram:IssuerAssignedID` and the `ram:TypeCode` `50` or `130`, BT-18's scheme as `ram:ReferenceTypeCode`;
    - then each supporting document (BG-24) as a `ram:AdditionalReferencedDocument` with:
      - its reference (BT-122) as `ram:IssuerAssignedID`,
      - its external location (BT-124) as `ram:URIID`,
      - the `ram:TypeCode` `916`,
      - its description (BT-123) as `ram:Name`
      - and its attached document (BT-125) as `ram:AttachmentBinaryObject`, the bytes as Base64 without line breaks ([REQ-001-URS-NF001](req-001-core.md#req-001-urs-nf001-values-exactly-as-they-are)), with its media type (BT-125-1) as `mimeCode` and its file name (BT-125-2) as `filename`;
        - attachments in more than one supporting document are written, and CEN's `CII-SR-476` warns of them;
    - the project reference (BT-11) as `ram:SpecifiedProcuringProject/ram:ID`, with the `ram:Name` the XML Schema requires as `Project reference`, as KoSIT's test files write it.
  - The despatch and receiving advice references (BT-16, BT-15) as the `ram:IssuerAssignedID` of `ram:DespatchAdviceReferencedDocument` and `ram:ReceivingAdviceReferencedDocument` in `ram:ApplicableHeaderTradeDelivery`, after the delivery information;
  - the buyer accounting reference (BT-19) as `ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID`, last in `ram:ApplicableHeaderTradeSettlement`.
- **Preceding invoice, delivery and invoicing period**:
  - the preceding invoice (BG-3) as `ram:InvoiceReferencedDocument` after the document totals, its date (BT-26) as `ram:FormattedIssueDateTime/qdt:DateTimeString` with `format="102"`;
  - the delivery information (BG-13) in `ram:ApplicableHeaderTradeDelivery`, the deliver to party's name, location and address in `ram:ShipToTradeParty`, its location as a party's identifier is written, and the date (BT-72) in `ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime`;
  - the invoicing period (BG-14) as `ram:BillingSpecifiedPeriod`.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D068 Document references: every document reference (BT-11 to BT-19), alone and with two supporting documents beside them, for EN 16931 and XRechnung: written where this requirement puts them, and read back
- D069 Document references: the despatch and receiving advice references beside delivery information: written after it, and read back
- D070 Document references: an attached document, its bytes not ASCII: written as Base64 without line breaks, with its media type and file name, after the description, and reads back
- D071 Document references: a supporting document with an attached document alone: refused after writing with `BR-52`, and the document reads back
- D072 Document references: attachments in two supporting documents: handed out, with `CII-SR-476` as a warning for EN 16931
- D073 Preceding invoice, delivery and invoicing period: a preceding invoice, delivery information, its location with a scheme, and an invoicing period: written where this requirement puts them, and read back

#### REQ-004-PRS-F011: Payment instructions

**Description**: The payment instructions and payment terms SHALL be written as [REQ-004-PRS-F003](#req-004-prs-f003-writing-choices) says, with these choices where the binding leaves room:

- **Payment instructions (BG-16)**:
  - one `ram:SpecifiedTradeSettlementPaymentMeans` for each credit transfer (BG-17), or one where there is none, each with the means code (BT-81) and text (BT-82); the card (BG-18) and the debited account (BT-91, as `ram:PayerPartyDebtorFinancialAccount/ram:IBANID`) in the first.
  - A credit transfer's account (BT-84) as `ram:IBANID` where it has an IBAN's form (two capital letters, two digits, then up to 30 letters and digits), else as `ram:ProprietaryID`; its provider (BT-86) as its payment means' `ram:PayeeSpecifiedCreditorFinancialInstitution/ram:BICID`.
  - The remittance information (BT-83) as `ram:PaymentReference`,
  - the creditor identifier (BT-90) as `ram:CreditorReferenceID`.
  - The payment terms (BT-20), the due date (BT-9) and the mandate reference (BT-89) in one `ram:SpecifiedTradePaymentTerms`.
  - Payment terms that hold a line starting with `#`, as XRechnung's discount terms do, and end with a `#…#` run end with a line feed after it, which XRechnung's `BR-DE-18` requires and reading removes again as whitespace around the value.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D074 payment terms and instructions holding two credit transfers, one IBAN and one other account, a provider (BT-86), remittance information (BT-83), a card and a direct debit: written where this requirement puts them, and read back
- D075 payment instructions without a credit transfer, a means text alone and a direct debit: written, and read back
- D076 XRechnung's discount terms, last and before a closing note that ends with a `#…#` run, after a line of text and indented: written with a line feed after them, handed out for XRechnung, and read back
- D077 a text whose only `#…#` run doesn't start a line, and discount terms before a line without one: written without a line feed, and read back

#### REQ-004-PRS-F012: Invoice lines

**Description**: The invoice lines SHALL be written as [REQ-004-PRS-F003](#req-004-prs-f003-writing-choices) says, with these choices where the binding leaves room:

- **Line details (BG-25, BG-26, BG-29, BG-31, BG-32)**:
  - the line note (BT-127) as `ram:IncludedNote/ram:Content` after the line identifier.
  - The line period (BG-26) as `ram:BillingSpecifiedPeriod` in `ram:SpecifiedLineTradeSettlement`, after the line's VAT, written as the invoicing period is.
  - The item in `ram:SpecifiedTradeProduct`, in the XML Schema's order:
    - the standard identifier (BT-157) as `ram:GlobalID` with its scheme as `schemeID`,
    - the seller's identifier (BT-155) as `ram:SellerAssignedID`, the buyer's (BT-156) as `ram:BuyerAssignedID`,
    - the name (BT-153),
    - the description (BT-154) as `ram:Description`,
    - each item attribute (BG-32) as a `ram:ApplicableProductCharacteristic` with its name (BT-160) as `ram:Description` and its value (BT-161) as `ram:Value`,
    - each classification identifier (BT-158) as a `ram:DesignatedProductClassification` holding a `ram:ClassCode` with its scheme (BT-158-1) as `listID` and the scheme's version (BT-158-2) as `listVersionID`,
    - then the country of origin (BT-159) as `ram:OriginTradeCountry/ram:ID`.
  - A classification without a scheme is written without one, and CEN's rules report it (`BR-65`); an item attribute without its name or value is written without it, and the rules report it (CEN's `BR-54`, for EXTENDED FeRD's `BR-FXEXT-BR-54-1` and `BR-FXEXT-BR-54-2`); for EN 16931, Factur-X's XML Schema, which requires an attribute's name and value, refuses that one before the rules run.
  - The gross price (BT-148) as `ram:GrossPriceProductTradePrice/ram:ChargeAmount`, with the price discount (BT-147) as its `ram:AppliedTradeAllowanceCharge` with the charge indicator `false` and `ram:ActualAmount`;
  - the base quantity (BT-149), with its unit (BT-150) as `unitCode`, as `ram:BasisQuantity` of the net price and, where the gross price is written, of the gross price too, so that both prices are for the same quantity.
  - A price discount without a gross price, which UBL can hold, can't be written: CII holds the discount only within the gross price, and writing computes no value the model doesn't hold ([REQ-001-URS-NF001](req-001-core.md#req-001-urs-nf001-values-exactly-as-they-are)).
- **Line allowances and charges (BG-27, BG-28)**:
  - each as a `ram:SpecifiedTradeAllowanceCharge` in `ram:SpecifiedLineTradeSettlement`, after the line period and before the line's totals, the allowances first, written as the document's are but without VAT category, which EN 16931 doesn't give them.
  - A line allowance or charge holding a VAT category code or rate, which the model's class can hold, is refused before writing.
- **Line references (BT-128, BT-132, BT-133)**:
  - the referenced purchase order line reference (BT-132) as `ram:SpecifiedLineTradeAgreement/ram:BuyerOrderReferencedDocument/ram:LineID`, before the prices;
  - in `ram:SpecifiedLineTradeSettlement` after the line totals:
    - the line object identifier (BT-128) as a `ram:AdditionalReferencedDocument` with `ram:IssuerAssignedID`, the `ram:TypeCode` `130` and its scheme as `ram:ReferenceTypeCode`, as BT-18 is written,
    - then the line's buyer accounting reference (BT-133) as `ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID`.

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D078 Line details: an item's two attributes: written after its description and before its classifications, and read back
- D079 Line details: an item attribute without its value and one without its name: refused after writing with `BR-54` for XRechnung and `HAFL-XSD` for EN 16931, the document holding the attribute without the missing one and reading back
- D080 Line details: a classification without a scheme, also with a scheme version: written without `listID`, refused after writing with `BR-65`, and the document reads back
- D081 Line details: a base quantity but no gross price: written in the net price alone, and reads back
- D082 Line allowances and charges: a line's two allowances, with every term, and a charge: written after its period, the allowances first, and read back
- D083 Line details; Line allowances and charges; Line references: a line with every term of BT-127 to BT-133 and BG-26 to BG-31 the model holds, for EN 16931 and XRechnung: written where this requirement puts them, and read back

#### REQ-004-PRS-F013: Factur-X EXTENDED terms

**Description**: Factur-X EXTENDED's terms SHALL be written as [REQ-004-PRS-F003](#req-004-prs-f003-writing-choices) says, with these choices where the binding leaves room:

- **Factur-X EXTENDED terms** (REQ-001-PRS-F001): written for the target profile EXTENDED only, where FeRD's EXTENDED XML Schema puts them; for EN 16931 and XRechnung, which don't have them, a model holding one (a payment schedule, an order date, a fax number, a line's delivery note, a logistics charge) is refused before writing, naming the term.
  - The order dates (BT-X-146, BT-X-147) as the `ram:FormattedIssueDateTime/qdt:DateTimeString` with `format="102"` of the order document beside its reference;
  - a contact's fax number (BT-X-107, BT-X-115) as `ram:FaxUniversalCommunication/ram:CompleteNumber` after its telephone number;
  - each logistics charge (BG-X-42) as a `ram:SpecifiedLogisticsServiceCharge` after the document's charges, with `ram:Description`, `ram:AppliedAmount` and a `ram:AppliedTradeTax` of type code `VAT` with its category code and rate;
  - a line's delivery note (BG-X-83) as `ram:SpecifiedLineTradeDelivery/ram:DeliveryNoteReferencedDocument` after the invoiced quantity, with `ram:IssuerAssignedID`, `ram:LineID` and its date.
  - A payment schedule is written as one `ram:SpecifiedTradePaymentTerms` for each term, in order, each with its description, due date, partial amount (`ram:PartialPaymentAmount`) and discount terms (`ram:ApplicableTradePaymentDiscountTerms` with `ram:BasisDateTime`, `ram:BasisPeriodMeasure` with its `unitCode`, `ram:BasisAmount`, `ram:CalculationPercent` and `ram:ActualDiscountAmount`), the direct debit mandate (BT-89) in the first, in place of the single payment term BT-9 and BT-20 give otherwise;
    - BT-9 and BT-20 are then missing or the schedule's, each that of the first term holding one, as reading gives them (REQ-003-PRS-F015), and a model whose BT-9 or BT-20 differs from the schedule's is refused before writing, naming the term.
    - A schedule that reading wouldn't give back is refused before writing:
      - one of a single term without a partial amount or discount terms, which is BT-9 and BT-20;
      - a term or discount terms holding no term;
      - a basis period unit (BT-X-284) without its basis period (BT-X-283).
    - A description is written as BT-20 is, with the line feed BT-20 gets after XRechnung's discount terms (REQ-001-PRS-F008, REQ-004-PRS-F011).

**Related URS**: REQ-004-URS-F001

**Definition of Done**:

- D084 a model holding every Factur-X EXTENDED term of the model, written as EXTENDED: written where this requirement puts them, and reads back to that model, without findings
- D085 a payment schedule, an order date, a fax number, a line's delivery note and a logistics charge, for EN 16931 and XRechnung: each refused before writing, naming the term
- D086 a payment schedule without BT-9 and BT-20: written, and both read back as the schedule's
- D087 a BT-9 that only the schedule's second term holds: the schedule's, written and read back
- D088 a BT-9 or BT-20 other than the schedule's, and a BT-9 where no term holds one: refused before writing, naming the term
- D089 a schedule of a single term without a partial amount or discount terms, one with a term holding no term, one whose discount terms hold no term, and a basis period unit (BT-X-284) without its basis period (BT-X-283): each refused before writing
- D090 a payment schedule with a direct debit mandate (BT-89): written in the first `ram:SpecifiedTradePaymentTerms` alone, and reads back
- D091 a payment schedule with XRechnung's discount terms as a description: written with a line feed after them, and reads back

#### REQ-004-PRS-F004: XML Schema

**Description**: A written invoice SHALL be valid against the CII D16B XML Schema and, for the target profile `urn:cen.eu:en16931:2017`, against Factur-X's XML Schema of the EN 16931 profile, for EXTENDED against Factur-X's XML Schema of the EXTENDED profile. A schema violation is a `HAFL-XSD` finding ([REQ-002-PRS-F010](req-002-conformance.md#req-002-prs-f010-haflingers-own-findings)).

**Related URS**: REQ-004-URS-F002

**Definition of Done**:

- D092 every invoice written in the round trip of REQ-004-PRS-F006: valid against the CII D16B XML Schema
- D093 every KoSIT file's model written as EN 16931: valid against Factur-X's XML Schema of the EN 16931 profile too
- D094 an invoice without its number (BT-1) and a document with an unknown element: a `HAFL-XSD` finding, for EN 16931 of both XML Schemas
- D095 a document with an element CII D16B allows and Factur-X's EN 16931 profile doesn't: `HAFL-XSD` from Factur-X's XML Schema, which is applied for EN 16931 and not for XRechnung
- D096 an EXTENDED invoice without its number (BT-1): `HAFL-XSD` findings of both the CII D16B XML Schema and Factur-X's XML Schema of the EXTENDED profile

#### REQ-004-PRS-F005: Official rules

**Description**: A written invoice SHALL be validated with the rule set of its target profile ([REQ-002-PRS-F003](req-002-conformance.md#req-002-prs-f003-rule-sets)) and, for the target profile `urn:cen.eu:en16931:2017`, which a ZUGFeRD PDF labels Factur-X EN 16931 (REQ-004-PRS-F007), also with FeRD's Factur-X rules of the EN 16931 profile; for EXTENDED, the rule set is FeRD's Factur-X rules of the EXTENDED profile, which carry EN 16931's rules as EXTENDED widens them. It SHALL be handed out only when it is valid as [REQ-002-PRS-F002](req-002-conformance.md#req-002-prs-f002-findings) defines.

**Related URS**: REQ-004-URS-F002 | **Rationale**: A recipient may check a ZUGFeRD PDF with FeRD's rules rather than CEN's; FeRD's rules of the profile also reject what the profile doesn't use, such as a line's VAT exemption reason.

**Definition of Done**:

- D097 in the round trip of REQ-004-PRS-F006, every `fatal` or `error` finding of a KoSIT file written as XRechnung 3.0: a rule on one of two lists, of rules that need a business term the model doesn't hold and of rules that a code only the file's own profile allows fails
- D098 a listed rule that no longer fires on any file: the test fails
- D099 an XRechnung without payment instructions: refused after writing with KoSIT's `BR-DE-1`
- D100 for EN 16931, FeRD's Factur-X rules of the EN 16931 profile run beside CEN's; for XRechnung they don't
- D101 in the round trip of REQ-004-PRS-F006, every invoice handed out as EN 16931: passes FeRD's Factur-X rules of the EN 16931 profile without `fatal` or `error`
- D102 KoSIT case 01.01a written as EXTENDED: passes FeRD's EXTENDED XML Schema and rules and reads back to its model
- D103 a model holding every Factur-X EXTENDED term of the model, written as EXTENDED: passes FeRD's EXTENDED XML Schema and rules and reads back to its model
- D104 an EXTENDED invoice whose BT-112 doesn't match its amount due: refused with `BR-FXEXT-CO-16`, a rule of FeRD's EXTENDED profile
- D105 in the round trip of REQ-004-PRS-F006, every invoice handed out, as XRechnung and as EN 16931: accepted by KoSIT's validator (REQ-002-PRS-F007)

#### REQ-004-PRS-F006: Round trip over the KoSIT suite

**Description**: For every file of the KoSIT test suite, CII and UBL, the document written from its model (handed out, or carried by the refusal) SHALL read back to that model, its BT-24 written as XRechnung 3.0 where it names XRechnung's extension or CVD, which aren't target profiles (REQ-004-PRS-F002), and its preceding invoices (BG-3) reduced to the first where it holds more than CII D16B can, with `haflinger.read_invoice`, without findings, and with KoSIT's reading stylesheet.

**Related URS**: REQ-004-URS-F003, REQ-004-URS-NF001

**Definition of Done**:

- D106 every file's document, handed out or carried by the refusal: read by `read_invoice` to the model it was written from, without findings
- D107 every file's document, handed out or carried by the refusal: read by KoSIT's reading stylesheet to the model it was written from

#### REQ-004-PRS-F007: ZUGFeRD PDF

**Description**:

- **Result**: With the extra `pdf` installed, `haflinger.pdf.embed(pdf: bytes, xml: bytes, *, timeout: float = …) -> bytes` SHALL return the given PDF as PDF/A-3 with the XML embedded as `factur-x.xml`, with the relationship `/Alternative` and the XMP metadata (profile, file name, version, document type) that ZUGFeRD and Factur-X require, and the pages unchanged.
- **Metadata**: The PDF's XMP metadata and document information are replaced by those of the invoice (title, subject and keywords naming the document `Refund` for the type code (BT-3) 381 and `Invoice` otherwise, as `factur-x` names it, title and subject with BT-1, BT-2 and BT-27, author BT-27), and a reader opening it shows its attachments (`/PageMode /UseAttachments`).
- **Refusals**: `embed` SHALL raise `InvoiceWriteError`, and no other exception, when:
  - either argument isn't `bytes`, or the `timeout` isn't valid;
  - the PDF isn't readable, or its XMP metadata declares no conformance to PDF/A-1, -2 or -3 (the reason says that the input must be PDF/A);
  - or the PDF holds what embedding would drop: a name tree (`/Names`: embedded files, named destinations and the others) or associated files of the document (`/AF`);
  - the XML isn't a CII invoice whose BT-24 is exactly `urn:cen.eu:en16931:2017` or `urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended`, with no whitespace around it, the ZUGFeRD / Factur-X EN 16931 or EXTENDED profile, and names that profile alone as KoSIT's scenarios compare it ([REQ-002-PRS-F003](req-002-conformance.md#req-002-prs-f003-rule-sets)), which a comment or a processing instruction that splits it doesn't;
    - XRechnung, the third target profile of REQ-004-PRS-F002, is sent as XML;
    - the reason quotes BT-24 shortened to its start and its end, as findings quote values;
  - the XML fails REQ-004-PRS-F004 or REQ-004-PRS-F005, with the findings, or can't be checked by them because it is larger than the size limit validation accepts, the rules don't end within `timeout` or their worker dies ([REQ-002-PRS-NF004](req-002-conformance.md#req-002-prs-nf004-time-limit), [REQ-002-PRS-NF007](req-002-conformance.md#req-002-prs-nf007-calls-that-end-early-and-workers-that-fail));
  - the PDF `factur-x` writes doesn't read back as one PDF carrying the XML byte for byte as its only embedded file, `factur-x.xml`; its embedded file and the catalogue's associated files (`/AF`) don't relate it as `/Alternative`; or its XMP metadata isn't readable, or doesn't declare PDF/A-3b (exactly one `pdfaid:part` `3` and one `pdfaid:conformance` `B`), a PDF/A extension schema of Factur-X's namespace naming its four properties, and, in that namespace, exactly one of each: the profile, `EN 16931` or `EXTENDED`, the file name `factur-x.xml`, the version `1.0` and the document type `INVOICE`, each as written, as an element or an attribute, whatever its prefix; the reason names what differs.
    - Haflinger's tests check the release of `factur-x` they run with, and a caller may run another.
    - The result is read back with `haflinger.pdf.extract_xml` and its limits ([REQ-003-PRS-F007](req-003-incoming-invoices.md#req-003-prs-f007-zugferd-pdfs)), so a result above 100 MiB is refused as unreadable: `embed` hands out only what Haflinger reads with its defaults, and an invoice PDF of that size means something upstream is broken.

**Related URS**: REQ-004-URS-F002, REQ-004-URS-F004 | **Rationale**: ZUGFeRD PDFs go to businesses, XRechnung to public authorities as XML (Intended Use). ZUGFeRD 2.5.2 allows only `/Alternative` for the EN 16931 and EXTENDED profiles in Germany, and Factur-X allows it in France: the PDF shows the same invoice as the XML, which is up to the caller, who renders the PDF. ZUGFeRD's XRECHNUNG profile in a PDF (`xrechnung.xml`) is an open question; `factur-x` doesn't write it.

**Definition of Done**:

- D108 Result: an invoice of EN 16931 and one of EXTENDED, each embedded into a PDF/A and into the same file after incremental updates: `haflinger.pdf.extract_xml` on the result returns the XML byte for byte
- D109 Result: the same four results: read with `read_invoice` to the invoice's model
- D110 Result: the result for an incrementally updated PDF/A: one PDF that a strict reader reads, with `factur-x.xml` its only embedded file
- D111 Result: the XMP of the result: the invoice's profile, `EN 16931` or `EXTENDED`, the file name `factur-x.xml`, the version `1.0` and the document type `INVOICE`
- D112 Result: the embedded file's relationship: `/Alternative`
- D113 Result: the page content: equal to the input's, also after incremental updates
- D114 Result: veraPDF on the results for EN 16931 and EXTENDED, with and without incremental updates: PDF/A-3, and on the PDF/A-2 input: not (veraPDF runs as an oracle in CI and where it is installed)
- D115 Result: a PDF/A of each part, 1, 2 and 3: embedded
- D116 Result: a PDF/A whose page content holds the text `%PDF-`: embedded
- D117 Result: a PDF/A whose XMP uses another prefix for the PDF/A namespace: embedded
- D118 Result: a PDF/A with a catalogue `/Dests`: embedded, the named destinations kept
- D119 Result: an invoice with an attachment (BG-24) of more than 10 MB: embedded
- D120 Result: results whose XMP gives a property as an attribute or with another prefix: embedded
- D121 Metadata: the input's XMP metadata: replaced by the invoice's
- D122 Metadata: an input whose document information has a `/Producer` and a key of its own: neither left, and the invoice's title, subject, keywords and author in their place
- D123 Metadata: the type codes 380, 381 and 384: the document named `Invoice`, `Refund` and `Invoice` in title, subject and keywords
- D124 Metadata: a reader opening the result shows its attachments (`/PageMode` `/UseAttachments`)
- D125 Refusals: a PDF or an XML that isn't `bytes`: refused
- D126 Refusals: a `timeout` of zero, below it, above a year, not finite, a `bool` or a `str`: refused
- D127 Refusals: a PDF that isn't readable: refused
- D128 Refusals: a PDF without XMP metadata, and one that declares PDF/A-4: refused, the reason saying that the input must be PDF/A
- D129 Refusals: a PDF whose XMP mentions `pdfaid:part` in a description without declaring it: refused
- D130 Refusals: a PDF/A with embedded files, and one with another name tree (`/JavaScript`): refused, naming the name tree
- D131 Refusals: a PDF/A with associated files (`/AF`): refused
- D132 Refusals: a UBL invoice, and XML that can't be read: refused
- D133 Refusals: a CII invoice with XRechnung's BT-24: refused, naming what it takes
- D134 Refusals: a CII invoice without BT-24: refused, saying that it is missing
- D135 Refusals: a BT-24 with whitespace around it: refused
- D136 Refusals: a BT-24 that a comment or a processing instruction splits: refused as naming no profile
- D137 Refusals: a BT-24 of 1,000,000 characters: refused with a reason under 1,000 that quotes its start and its end
- D138 Refusals: an XML above the size limit: refused
- D139 Refusals: an invoice that breaks Factur-X's XML Schema, and one whose encoding declaration the schema check can't take (`latin_1`): refused with `HAFL-XSD` among the findings
- D140 Refusals: an invoice whose BT-112 is off by one cent: refused with `BR-CO-15` among the findings
- D141 Refusals: an invoice that fails only FeRD's rules of the profile: refused, with their finding
- D142 Refusals: rules that don't end within `timeout`: refused, naming the limit
- D143 Refusals: results whose XMP declares another PDF/A part or conformance, a part twice or no conformance: refused, naming what differs
- D144 Refusals: results whose XMP gives another profile, file name, version or document type, a version twice or none, or Factur-X's properties in another namespace: refused, naming what differs
- D145 Refusals: results whose XMP has no extension schema of Factur-X's namespace naming all four properties: refused, saying so
- D146 Refusals: results whose XMP isn't readable: refused, saying so
- D147 Refusals: results whose invoice is related as `/Data` or is missing from `/AF`: refused
- D148 Refusals: results a strict reader refuses: refused
- D149 Refusals: results with another embedded file beside the invoice, with the invoice under another name, or with the XML written otherwise: refused
- D150 Refusals: a result Haflinger can't read back, as one above its size limit: refused

## PRS — Non-Functional

#### REQ-004-PRS-NF001: Speed

**Description**: Writing, without the checks of REQ-004-PRS-F004 and REQ-004-PRS-F005, SHALL take at most 10 ms for a file of the KoSIT test suite and 5 s for the 25.7 MB Peppol invoice of [REQ-002-PRS-NF002](req-002-conformance.md#req-002-prs-nf002-speed), on the reference machine. The rules' time is bounded by REQ-002-PRS-NF002.

**Related URS**: REQ-004-URS-NF002

**Definition of Done**:

- D151 a run over the KoSIT suite and the ZUGFeRD corpus's 25.7 MB Peppol invoice, without the checks: meets the two limits, its figures recorded with the release, together with the machine they ran on (processor, Python version) (benchmark)

## Acceptance Criteria

- `write_cii` writes only the three target profiles, hands out only invoices that pass the XML Schema and the rules, and refuses the rest with the reason, and after writing with findings and the document.
- Every KoSIT file round-trips through the writer and reads back unchanged with both readers.
- Every rule a written KoSIT file still fails is listed with the business term the model lacks.
- ZUGFeRD PDFs are made only from PDF/A input and valid XML, carry the XML byte for byte with the metadata of their profile, and are PDF/A-3 by veraPDF's verdict.

## Assumptions

- With the terms of [ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md)'s first step in the model, `write_cii` hands out 82 of the 86 KoSIT models as EN 16931 and as XRechnung, and 81 as EXTENDED, whose rules also refuse the minimal test file without a VAT total (BT-110, `BR-FXEXT-CO-15`). Two of the others use XRechnung's extension (third party payments, `BR-CO-16`; schemes for digital health apps, `BR-CL-10`), whose terms are outside the model; the two files of the CVD case classify a vehicle by the scheme `CVD` (BT-158-1), which only XRechnung's CVD allows beside UNTDID 7143 (`BR-CL-13`), and CVD is no target profile (REQ-004-PRS-F002). The rules refuse all four with findings naming the rule each fails: those named here as EN 16931 and XRechnung, FeRD's own as EXTENDED.
- Factur-X's XML Schemas are vendored under [ADR-008](../arc42/adr/ADR-008-vendoring-official-files.md) ([ITEM-002](../backlog/item-002-official-test-material.md)).
- `factur-x` produces PDF/A-3 when its input is PDF/A, as its changelog states (tested there with veraPDF); it doesn't convert other PDFs to PDF/A.

## Open Questions

- More target profiles (BASIC) when a customer needs them?
- XRechnung as a ZUGFeRD PDF (profile XRECHNUNG, `xrechnung.xml`), which `factur-x` doesn't write: needed by any recipient?
