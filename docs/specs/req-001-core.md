# REQ-001: Haflinger Core — Requirement Specification

| Meta | Value |
| :- | :- |
| **Status** | Baselined |
| **Version** | 0.41 |
| **Date** | 2026-12-21 |
| **Next case key** | D097 |
| **Author** | loxy (drafted with Claude) |

## Intended Use

Haflinger is a Python library for e-invoicing, `haflinger`. It holds one model of the EN 16931 business terms, reads invoices received in CII, UBL and ZUGFeRD PDFs into it, validates them with the official rules, and writes invoices as CII and ZUGFeRD PDFs. Any Python software can build on it; the first is Haflinger Saddle, an ERPNext app in its own repository, that maps ERPNext's purchase and sales invoices to and from the model.

This base spec holds what every other spec shares: the personas, stories and terms, the model, and the rules for values, outside input and its size, refusals and findings. Conformance (REQ-002), incoming invoices (REQ-003) and outgoing invoices (REQ-004) build on it; the [specs index](README.md) says what goes where.

Out of scope: Peppol transport; the ERPNext app and its requirements (its own repository, [ADR-001](../arc42/adr/ADR-001-library-and-app.md)).

Key constraints: few runtime dependencies, installable next to the versions its host pins ([ADR-002](../arc42/adr/ADR-002-toolchain.md)); official artefacts are used unchanged and no business rule is reimplemented ([ADR-003](../arc42/adr/ADR-003-integrate-dont-implement.md)); Apache-2.0 ([ADR-009](../arc42/adr/ADR-009-licences-and-name.md)).

## Personas

### REQ-001-P1. The operator

- **Role**: Runs a company's books in software built on Haflinger, ERPNext first; sends invoices to customers and receives invoices from suppliers.
- **Expectations**: Invoices in whatever format the other side uses, CII or UBL, ZUGFeRD or XRechnung, handled the same way.
- **Pain points**: An e-invoicing app that rejects UBL or an unfamiliar profile and leaves the invoice to be typed by hand.
- **Underlying fear**: A value dropped or misread without a word, so that a wrong amount reaches the books, or an invoice sent that the customer's system rejects.

### REQ-001-P2. The maintainer

- **Role**: Keeps Haflinger current with new releases of XRechnung, EN 16931 and ZUGFeRD. Usually an agent, reviewed by a person.
- **Expectations**: Official test files and rules as the reference, so that a new release shows exactly what changed.
- **Pain points**: Behaviour that can only be checked inside a running ERP system.
- **Underlying fear**: A new release that breaks something no test notices.

### REQ-001-P3. The integrator

- **Role**: Builds software on the library: the ERPNext app, another ERP integration, a service or a script.
- **Expectations**: One typed model, independent of the syntax; refusals and findings that say what is wrong.
- **Pain points**: Exceptions that differ by syntax or entry point, and values whose type depends on the input.
- **Underlying fear**: Building on a value the library guessed.

## User Stories

- REQ-001-P1-1. As the operator, I need every invoice in the same form, whatever syntax it came in or goes out in, so that the format a supplier or customer chose makes no difference to me.
- REQ-001-P1-2. As the operator, I need anything Haflinger can't handle refused or reported with a reason, so that nothing wrong reaches the books or a customer unnoticed.
- REQ-001-P2-1. As the maintainer, I need behaviour checked against the official test files and rules, so that I can adopt a new release of them and see what changed.
- REQ-001-P3-1. As the integrator, I need each value named by its EN 16931 business term, so that I can map it to my own system without reading CII or UBL.
- REQ-001-P3-2. As the integrator, I need to know which of the library's names I can build on, so that an update doesn't break my software through a name I couldn't tell was internal.
- REQ-001-P3-3. As the integrator, I need to know whether an invoice is a credit note, so that I can book it as one without keeping my own list of type codes.
- REQ-001-P3-4. As the integrator, I need to state an early-payment discount (Skonto) on an invoice I send and to know the ones on an invoice I receive, so that I don't have to know how XRechnung writes them.
- REQ-001-P3-5. As the integrator, I need the model as plain data and back, so that I can hand an invoice to another process or store it without pickle and without a converter of my own that falls behind the model.

## Requirement Rules

- SHALL = mandatory · SHOULD = recommended · MAY = optional
- Every SHALL verifiable (test / benchmark / inspection / analysis)
- One requirement = one idea
- The requirements of this spec apply to every spec listed in the [index](README.md); another spec may tighten them, never loosen them. An exception is made only here, by naming it and the spec it applies to.

## Terms

General vocabulary (CIUS, Leitweg-ID, Peppol …): the [E-Invoicing 101 glossary](../guides/e-invoicing-101.md#glossary).

- **Business term**: a value defined by EN 16931-1, with its ID (`BT-n`); a **business group** (`BG-n`) is a set of them. A field ERPNext has but EN 16931 doesn't define is not one.
- **Factur-X EXTENDED term**: a value the Factur-X EXTENDED profile defines beyond EN 16931, identified by FeRD's ID (`BT-X-n`, `BG-X-n`, and `BT-20-00` for the repeated payment terms). The model holds those REQ-001-PRS-F001's table lists, the ones ERPNext fills ([ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md)); the others stay in the original.
- **CII**: the UN/CEFACT Cross Industry Invoice syntax, version D16B, root `rsm:CrossIndustryInvoice` in namespace `urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100`. ZUGFeRD, Factur-X and XRechnung use it. ZUGFeRD 1.0's `CrossIndustryDocument` is not CII in this sense.
- **UBL**: the OASIS UBL 2.1 syntax, roots `Invoice` and `CreditNote` in their UBL 2.1 namespaces. Peppol BIS and XRechnung use it.
- **Edition**: the version of EN 16931-1 an invoice follows, as its specification identifier (BT-24) names it. A BT-24 that starts with `urn:cen.eu:en16931:` names the four-digit year that follows as its edition (`urn:cen.eu:en16931:2017#compliant#…` and `urn:cen.eu:en16931:2017:compliant:…` name 2017). The identifiers of REQ-002-PRS-F003 that don't start that way (Factur-X and ZUGFeRD MINIMUM and BASIC WL) name 2017. Any other BT-24, or none, names no edition.
- **Profile**: the CIUS or ZUGFeRD/Factur-X profile an invoice claims in BT-24, with its version: XRechnung 3.0, Factur-X EXTENDED, plain EN 16931 and so on.
- **Model**: the Python objects that hold an invoice's business terms.
- **Outside input**: anything Haflinger receives to read or validate, and the XML embedded in a PDF it receives. An invoice Haflinger has just written is not outside input to the writer, but is to anyone who receives it.
- **Value as written**: a value's characters in the XML. A number is written in the lexical form of XML Schema's `xs:decimal`: an optional sign, ASCII digits, and an optional decimal point with more digits; no exponent, no grouping, no other digits. A date is written in the form its syntax binding sets.
- **Refusal**: an exception with a reason, raised instead of a result.
- **Finding**: one failed rule of a validation, or one problem Haflinger itself reports, with the rule's ID; defined in REQ-002.
- **Official rules**: the Schematron rules published by CEN (EN 16931), KoSIT (XRechnung) and FeRD (Factur-X/ZUGFeRD profiles), compiled to XSLT. Rules Haflinger writes itself are not official rules.
- **Rule set**: the official rules an invoice is checked against, chosen by its syntax and profile (REQ-002).
- **Official test files**: test material published with the official rules or by the standards' communities: KoSIT's XRechnung test suite, CEN's per-rule unit tests, the ZUGFeRD corpus. Files Haflinger's own tests construct are not.
- **KoSIT test suite**: the business cases of [`itplr-kosit/xrechnung-testsuite`](https://github.com/itplr-kosit/xrechnung-testsuite), each as a CII file, a UBL file or both: the standard and technical cases in both syntaxes, the extension cases in one.
- **ZUGFeRD PDF**: a PDF with an invoice in XML embedded as a file, as ZUGFeRD 2 and Factur-X define it. A PDF without such a file, or with a ZUGFeRD 1.0 file, is not one.
- **Reference machine**: the machine speed requirements are measured on: a laptop or server processor from 2023 or later, measured on one core with the file already in memory. The limits leave several times the time measured in the spikes, so that machines of this description meet them; each benchmark records the machine it ran on.

## URS — Functional

#### REQ-001-URS-F001: One model for every syntax

**Description**: The library SHALL hold an invoice as one model of EN 16931 business terms, the same whatever syntax the invoice is read from or written to.

**Related User Stories**: REQ-001-P1-1, REQ-001-P3-1 | **Rationale**: Everything built on the model (writing, validation of results, the software that uses the library) is then built once ([ADR-001](../arc42/adr/ADR-001-library-and-app.md)).

#### REQ-001-URS-F002: Values named by business term

**Description**: Each value in the model SHALL be identifiable by its EN 16931 business term or group ID.

**Related User Stories**: REQ-001-P3-1

#### REQ-001-URS-F003: The edition known

**Description**: The model SHALL record which EN 16931 edition an invoice follows.

**Related User Stories**: REQ-001-P1-2 | **Rationale**: Both editions are in use until March 2029; an invoice read as the wrong one is misread ([ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md)).

#### REQ-001-URS-F004: Credit notes known

**Description**: The library SHALL tell whether an invoice is a credit note, by the official rules.

**Related User Stories**: REQ-001-P3-3 | **Rationale**: Which type codes are a credit note's is part of the official rules and changes with them; a caller's own copy of the list would fall behind.

#### REQ-001-URS-F005: Skonto

**Description**: The library SHALL write and read early-payment discounts (Skonto) in the payment terms (BT-20) as XRechnung's rules state them.

**Related User Stories**: REQ-001-P3-4 | **Rationale**: EN 16931:2017 has no business term for Skonto; XRechnung states it in BT-20 as a text convention, which its rule `BR-DE-18` checks. Format knowledge belongs in the library ([ADR-001](../arc42/adr/ADR-001-library-and-app.md)).

#### REQ-001-URS-F006: The model as data

**Description**: The library SHALL turn the model into data that JSON can carry, and such data back into the model, the same model again.

**Related User Stories**: REQ-001-P3-5 | **Rationale**: A caller that reads outside input in a child process hands the model back to its parent; pickle can run code from the data it loads, and data from a process that read outside input is no safer than the input. A converter beside the model follows its changes.

## URS — Non-Functional

#### REQ-001-URS-NF001: Values exactly as they are

**Description**: The library SHALL NOT round, reformat, fill in or invent a value, on reading or on writing.

**Related User Stories**: REQ-001-P1-2 | **Rationale**: The operator's underlying fear.

**Exceptions**, the only ones:

- **Surrounding whitespace on reading** (REQ-003): whitespace around a value is removed, and an element empty after that counts as missing.
- **Exponent notation on writing** (REQ-004): a `Decimal` in exponent notation, which only a model built in code can hold, is written in plain notation with the same value.
- **Notation of numbers on reading** (REQ-003): a number keeps its value and its decimal places, not the characters that carry neither: a `+` sign, leading zeros, a decimal point without digits after it, a missing zero before it. `+0336.90` reads as `336.90`, `336.` as `336` and `.5` as `0.5`.
- **The VAT point date code in CII** (REQ-003, REQ-004): CII writes BT-8 with the codes of UNTDID 2475, `5` (date of invoice), `29` (date of delivery) and `72` (paid to date), where EN 16931 and UBL use those of UNTDID 2005 for the same dates, `3`, `35` and `432`; CEN's rules accept only the first in CII and only the second in UBL (`BR-CL-06`). The model holds EN 16931's code: a CII `5`, `29` or `72` reads as `3`, `35` or `432` and is written back as it was, so that the CII and the UBL file of an invoice read alike and a model read from either is written as valid CII. A CII `3`, `35` or `432`, which CEN's rules reject there, is EN 16931's code for its date and is written as CII's; a model holding `5`, `29` or `72` is refused before writing, naming EN 16931's code, so that every model written reads back alike. Any other code is read and written as it is.
- **A line feed after XRechnung's discount terms on writing** (REQ-004): payment terms (BT-20) that hold a line starting with `#` and end with a `#…#` run are written with a line feed after it, which XRechnung's `BR-DE-18` requires; reading removes it again as surrounding whitespace.
- **Base64 of an attached document** (REQ-003, REQ-004): the attached document (BT-125) is a file's bytes, which the XML carries as Base64 text. Reading decodes the text, without the whitespace `xs:base64Binary` allows within it, and writing encodes the bytes without line breaks: the bytes stay exactly as they are, the text that carries them may change ([ADR-011](../arc42/adr/ADR-011-attached-documents.md)).

#### REQ-001-URS-NF002: Refuse or report, never guess

**Description**: What the library can't handle SHALL be refused or reported, naming the business term or the rule concerned.

**Related User Stories**: REQ-001-P1-2, REQ-001-P3-1

#### REQ-001-URS-NF003: Safe with outside input

**Description**: Processing outside input SHALL NOT expand entities, resolve external resources, access the network or execute content.

**Related User Stories**: REQ-001-P1-2 | **Rationale**: Incoming invoices come from anyone.

#### REQ-001-URS-NF004: Standalone

**Description**: The library SHALL run and be tested without any ERP system.

**Related User Stories**: REQ-001-P2-1, REQ-001-P3-1 | **Rationale**: Behaviour checkable against the official files alone, and usable by any software ([ADR-001](../arc42/adr/ADR-001-library-and-app.md)).

#### REQ-001-URS-NF005: A known interface

**Description**: The library SHALL tell the names a caller may build on from its internals.

**Related User Stories**: REQ-001-P3-2 | **Rationale**: A name that looks public is used, and then can't change ([ADR-012](../arc42/adr/ADR-012-public-api.md)).

## PRS — Functional

#### REQ-001-PRS-F001: Business terms

**Description**: The model SHALL hold these business terms, and the Factur-X EXTENDED terms the table marks, under these names; the table is what identifies each field's business term. The column EN 16931 marks the terms EN 16931 requires; what happens when one is missing is REQ-003's on reading and REQ-004's on writing. A missing term is `None`, a missing repeated group an empty tuple.

| Model | BT | Term | EN 16931 |
| :- | :- | :- | :- |
| `Invoice.number` | BT-1 | Invoice number | required |
| `Invoice.issue_date` | BT-2 | Invoice issue date | required |
| `Invoice.type_code` | BT-3 | Invoice type code | required |
| `Invoice.currency_code` | BT-5 | Invoice currency code | required |
| `Invoice.tax_currency_code` | BT-6 | VAT accounting currency code |  |
| `Invoice.vat_point_date` | BT-7 | Value added tax point date |  |
| `Invoice.vat_point_date_code` | BT-8 | Value added tax point date code, EN 16931's code of UNTDID 2005 (3, 35 or 432) in either syntax (REQ-001-URS-NF001) |  |
| `Invoice.due_date` | BT-9 | Payment due date |  |
| `Invoice.buyer_reference` | BT-10 | Buyer reference (Leitweg-ID) |  |
| `Invoice.project_reference` | BT-11 | Project reference |  |
| `Invoice.contract_reference` | BT-12 | Contract reference |  |
| `Invoice.purchase_order_reference` | BT-13 | Purchase order reference |  |
| `Invoice.purchase_order_date` | BT-X-147 | Purchase order date; Factur-X EXTENDED |  |
| `Invoice.sales_order_reference` | BT-14 | Sales order reference |  |
| `Invoice.sales_order_date` | BT-X-146 | Sales order date; Factur-X EXTENDED |  |
| `Invoice.receiving_advice_reference` | BT-15 | Receiving advice reference |  |
| `Invoice.despatch_advice_reference` | BT-16 | Despatch advice reference |  |
| `Invoice.tender_or_lot_reference` | BT-17 | Tender or lot reference |  |
| `Invoice.invoiced_object_id` | BT-18 | Invoiced object identifier, an Identifier: `value` BT-18 (required in the group), `scheme` BT-18-1 |  |
| `Invoice.buyer_accounting_reference` | BT-19 | Buyer accounting reference |  |
| `Invoice.business_process` | BT-23 | Business process type |  |
| `Invoice.specification_id` | BT-24 | Specification identifier | required |
| `Invoice.payment_terms` | BT-20 | Payment terms |  |
| `Invoice.payment_schedule` | BT-20-00 | Payment terms of their own, any number; Factur-X EXTENDED: each a PaymentTerm: `description` BT-20, `due_date` BT-9, `partial_amount` BT-X-275, `discount` (BG-X-44) |  |
| `PaymentTerm.discount` | BG-X-44 | Payment discount terms; Factur-X EXTENDED: `basis_date` BT-X-282, `basis_period` BT-X-283, `basis_period_unit` BT-X-284, `basis_amount` BT-X-285, `percent` BT-X-286, `amount` BT-X-287 |  |
| `Invoice.notes` | BG-1 | Invoice note: `subject_code` BT-21, `text` BT-22 (required in the group) |  |
| `Invoice.preceding_invoices` | BG-3 | Preceding invoice references, any number: `number` BT-25 (required in the group), `issue_date` BT-26 |  |
| `Invoice.seller` | BG-4 | Seller | required |
| `Invoice.buyer` | BG-7 | Buyer | required |
| `Party.name` | BT-27, BT-44 | Seller name, buyer name | required |
| `Party.trading_name` | BT-28, BT-45 | Trading name |  |
| `Party.identifiers` | BT-29, BT-46 | Seller identifiers, any number; buyer identifier, at most one; each an Identifier: `value` BT-29, BT-46 (required in the group), `scheme` BT-29-1, BT-46-1 |  |
| `Party.legal_registration_id` | BT-30, BT-47 | Legal registration identifier, an Identifier: `value` BT-30, BT-47 (required in the group), `scheme` BT-30-1, BT-47-1 |  |
| `Party.vat_id` | BT-31, BT-48 | VAT identifier |  |
| `Party.tax_registration_id` | BT-32 | Seller tax registration identifier; the seller's alone |  |
| `Party.additional_legal_information` | BT-33 | Seller additional legal information; the seller's alone |  |
| `Party.electronic_address` | BT-34, BT-49 | Electronic address, an Identifier: `value` BT-34, BT-49 (required in the group), `scheme` BT-34-1, BT-49-1 (required in the group) |  |
| `Party.address_line_1` | BT-35, BT-50 | Address line 1 |  |
| `Party.address_line_2` | BT-36, BT-51 | Address line 2 |  |
| `Party.address_line_3` | BT-162, BT-163 | Address line 3 |  |
| `Party.city` | BT-37, BT-52 | City |  |
| `Party.post_code` | BT-38, BT-53 | Post code |  |
| `Party.country_subdivision` | BT-39, BT-54 | Country subdivision |  |
| `Party.country_code` | BT-40, BT-55 | Country code | required |
| `Party.contact` | BG-6, BG-9 | Contact: `point` BT-41, BT-56, `telephone` BT-42, BT-57, `email` BT-43, BT-58, `fax` BT-X-107, BT-X-115 (Factur-X EXTENDED) |  |
| `Invoice.payee` | BG-10 | Payee, where it isn't the seller: `name` BT-59 (required in the group), `identifier` BT-60, an Identifier with its scheme BT-60-1, `legal_registration_id` BT-61, an Identifier with its scheme BT-61-1 |  |
| `Invoice.tax_representative` | BG-11 | Seller tax representative party: `name` BT-62 (required in the group), `vat_id` BT-63 (required in the group), and its postal address (BG-12, required in the group): `address_line_1` BT-64, `address_line_2` BT-65, `address_line_3` BT-164, `city` BT-66, `post_code` BT-67, `country_subdivision` BT-68, `country_code` BT-69 (required in the group) |  |
| `Invoice.delivery` | BG-13 | Delivery information: `party_name` BT-70, `location` BT-71, an Identifier with its scheme BT-71-1, `date` BT-72, and the deliver to address (BG-15): `address_line_1` BT-75, `address_line_2` BT-76, `address_line_3` BT-165, `city` BT-77, `post_code` BT-78, `country_subdivision` BT-79, `country_code` BT-80 (required in the address) |  |
| `Invoice.invoicing_period` | BG-14 | Invoicing period: `start` BT-73, `end` BT-74 |  |
| `Invoice.payment_instructions` | BG-16 | Payment instructions: `means_code` BT-81 (required in the group), `means_text` BT-82, `remittance_information` BT-83 |  |
| `PaymentInstructions.credit_transfers` | BG-17 | Credit transfers, any number: `account_id` BT-84 (required in the group), `account_name` BT-85, `provider_id` BT-86 |  |
| `PaymentInstructions.card` | BG-18 | Payment card information: `account_number` BT-87 (required in the group), `holder_name` BT-88 |  |
| `PaymentInstructions.direct_debit` | BG-19 | Direct debit: `mandate_reference` BT-89, `creditor_id` BT-90, `debited_account_id` BT-91 |  |
| `Invoice.allowances` | BG-20 | Document level allowances, any number: `amount` BT-92 (required in the group), `base_amount` BT-93, `percentage` BT-94, `vat_category_code` BT-95 (required in the group), `vat_rate` BT-96, `reason` BT-97, `reason_code` BT-98 |  |
| `Invoice.charges` | BG-21 | Document level charges, any number, with the fields of an allowance: `amount` BT-99 (required in the group), `base_amount` BT-100, `percentage` BT-101, `vat_category_code` BT-102 (required in the group), `vat_rate` BT-103, `reason` BT-104, `reason_code` BT-105 |  |
| `Invoice.logistics_charges` | BG-X-42 | Logistics service charges, any number; Factur-X EXTENDED: `description` BT-X-271, `amount` BT-X-272, `vat_category_code` BT-X-273, `vat_rate` BT-X-274 |  |
| `Invoice.totals` | BG-22 | Document totals | required |
| `Totals.line_net_total` | BT-106 | Sum of invoice line net amounts | required |
| `Totals.allowance_total` | BT-107 | Sum of allowances on document level |  |
| `Totals.charge_total` | BT-108 | Sum of charges on document level |  |
| `Totals.total_without_vat` | BT-109 | Invoice total amount without VAT | required |
| `Totals.vat_total` | BT-110 | Invoice total VAT amount |  |
| `Totals.vat_total_in_tax_currency` | BT-111 | Invoice total VAT amount in accounting currency |  |
| `Totals.total_with_vat` | BT-112 | Invoice total amount with VAT | required |
| `Totals.prepaid_amount` | BT-113 | Paid amount |  |
| `Totals.rounding_amount` | BT-114 | Rounding amount |  |
| `Totals.amount_due` | BT-115 | Amount due for payment | required |
| `Invoice.vat_breakdown` | BG-23 | VAT breakdown, at least one | required |
| `VatBreakdown.taxable_amount` | BT-116 | VAT category taxable amount | required |
| `VatBreakdown.tax_amount` | BT-117 | VAT category tax amount | required |
| `VatBreakdown.category_code` | BT-118 | VAT category code | required |
| `VatBreakdown.rate` | BT-119 | VAT category rate |  |
| `VatBreakdown.exemption_reason` | BT-120 | VAT exemption reason text |  |
| `VatBreakdown.exemption_reason_code` | BT-121 | VAT exemption reason code |  |
| `Invoice.supporting_documents` | BG-24 | Additional supporting documents, any number: `reference` BT-122 (required in the group), `description` BT-123, `external_location` BT-124, `attachment` BT-125 |  |
| `SupportingDocument.attachment` | BT-125 | Attached document, an Attachment: `content` BT-125 (required in the group), the file's bytes, `mime_code` BT-125-1 (required in the group), `filename` BT-125-2 (required in the group) |  |
| `Invoice.lines` | BG-25 | Invoice lines, at least one | required |
| `InvoiceLine.id` | BT-126 | Invoice line identifier | required |
| `InvoiceLine.note` | BT-127 | Invoice line note |  |
| `InvoiceLine.object_id` | BT-128 | Invoice line object identifier, an Identifier: `value` BT-128 (required in the group), `scheme` BT-128-1 |  |
| `InvoiceLine.quantity` | BT-129 | Invoiced quantity | required |
| `InvoiceLine.unit_code` | BT-130 | Invoiced quantity unit of measure | required |
| `InvoiceLine.net_amount` | BT-131 | Invoice line net amount | required |
| `InvoiceLine.purchase_order_line_reference` | BT-132 | Referenced purchase order line reference |  |
| `InvoiceLine.buyer_accounting_reference` | BT-133 | Invoice line Buyer accounting reference |  |
| `InvoiceLine.period` | BG-26 | Invoice line period: `start` BT-134, `end` BT-135 |  |
| `InvoiceLine.delivery_note` | BG-X-83 | Line delivery note; Factur-X EXTENDED: `reference` BT-X-92, `line_id` BT-X-93, `date` BT-X-94 |  |
| `InvoiceLine.allowances` | BG-27 | Invoice line allowances, any number, each an AllowanceCharge without VAT category: `amount` BT-136 (required in the group), `base_amount` BT-137, `percentage` BT-138, `reason` BT-139, `reason_code` BT-140 |  |
| `InvoiceLine.charges` | BG-28 | Invoice line charges, any number, with the fields of a line allowance: `amount` BT-141 (required in the group), `base_amount` BT-142, `percentage` BT-143, `reason` BT-144, `reason_code` BT-145 |  |
| `InvoiceLine.net_price` | BT-146 | Item net price | required |
| `InvoiceLine.price_discount` | BT-147 | Item price discount |  |
| `InvoiceLine.gross_price` | BT-148 | Item gross price |  |
| `InvoiceLine.base_quantity` | BT-149 | Item price base quantity |  |
| `InvoiceLine.base_quantity_unit_code` | BT-150 | Item price base quantity unit of measure code |  |
| `InvoiceLine.vat_category_code` | BT-151 | Invoiced item VAT category code | required |
| `InvoiceLine.vat_rate` | BT-152 | Invoiced item VAT rate |  |
| `InvoiceLine.item_name` | BT-153 | Item name | required |
| `InvoiceLine.item_description` | BT-154 | Item description |  |
| `InvoiceLine.seller_item_id` | BT-155 | Item Seller's identifier |  |
| `InvoiceLine.buyer_item_id` | BT-156 | Item Buyer's identifier |  |
| `InvoiceLine.standard_item_id` | BT-157 | Item standard identifier, an Identifier: `value` BT-157 (required in the group), `scheme` BT-157-1 (required in the group) |  |
| `InvoiceLine.item_classifications` | BT-158 | Item classification identifiers, any number; each an ItemClassification: `value` BT-158 (required in the group), `scheme` BT-158-1 (required in the group), `scheme_version` BT-158-2 |  |
| `InvoiceLine.item_country_of_origin` | BT-159 | Item country of origin |  |
| `InvoiceLine.item_attributes` | BG-32 | Item attributes, any number; each an ItemAttribute: `name` BT-160 (required in the group), `value` BT-161 (required in the group) |  |

**Related URS**: REQ-001-URS-F001, REQ-001-URS-F002

**Definition of Done**:

- D001 the model's fields: those this table names, `syntax` (REQ-001-PRS-F002) and `edition` (REQ-001-PRS-F003), no others
- D002 the model and each of its groups built with nothing: each missing term `None`, each missing repeated group an empty tuple
- D003 KoSIT case 01.01a, in CII and in UBL: read to one exact expected model

#### REQ-001-PRS-F002: Equality and origin

**Description**:

- **Equality**: Two models SHALL compare equal when all their business terms are equal; numbers compare by value (`10.50` equals `10.5`).
- **Syntax**: `Invoice.syntax` SHALL record the syntax an invoice was read from (`"cii"` or `"ubl"`), or `None` for a model built otherwise, and SHALL NOT take part in the comparison.
- **Attachment**: An attachment's content (BT-125) SHALL compare by its bytes; the attachment's `repr` SHALL give the content's size, media type and file name, not the content itself, so that a model in a log or a failing test stays readable ([ADR-011](../arc42/adr/ADR-011-attached-documents.md)).

**Related URS**: REQ-001-URS-F001

**Definition of Done**:

- D004 Equality; Syntax: KoSIT case 01.01a, read from CII and from UBL: equal models, whose `syntax` is `"cii"` and `"ubl"`
- D005 Syntax: a model built in code: `syntax` is `None`
- D006 Equality: two models that differ only in `10.50` and `10.5`: equal
- D007 Attachment: two attachments with the same bytes, media type and file name: equal; with other bytes: not equal
- D008 Attachment: the `repr` of an attachment, and of the supporting document that holds it: its size, media type and file name, not its content; of content that isn't bytes, its type

#### REQ-001-PRS-F003: Edition

**Description**: `Invoice.edition` SHALL give the edition BT-24 names, as the term Edition defines it, as a string (`"2017"`), or `None` when BT-24 names none. It SHALL follow from BT-24 alone and SHALL NOT be set on its own.

**Related URS**: REQ-001-URS-F003

**Definition of Done**:

- D009 every identifier of REQ-002-PRS-F003, the alternative spellings included: `"2017"`
- D010 every file of the KoSIT test suite: `"2017"`
- D011 `urn:cen.eu:en16931:2026`: `"2026"`
- D012 the Peppol BIS identifier: `"2017"`
- D013 no BT-24, `urn:example:other`, and `urn:cen.eu:en16931:` followed by no year, five digits or digits other than ASCII's: `None`
- D014 setting `edition` on its own: an `AttributeError`

#### REQ-001-PRS-F004: Exact values

**Description**:

- **Values**: Amounts, quantities, prices and rates SHALL be finite `decimal.Decimal` values with the digits as written, apart from the notation REQ-001-URS-NF001 excepts; dates SHALL be `datetime.date`.
- **Numbers in the XML**: A number SHALL be taken from the XML only when it is written as the term Value as written defines.

**Related URS**: REQ-001-URS-NF001

**Definition of Done**:

- D015 Values: every number and date read from every file of the KoSIT test suite: a finite `Decimal`, a `datetime.date`
- D016 Values: an amount written with more decimal places than its currency has, in CII and in UBL: read with the same digits, compared as strings
- D017 Values: an amount with more decimal places than its currency has, a quantity of `1.000` and a VAT rate of `7.00`: written and read back with the same digits
- D018 Numbers in the XML: `1_000`, `1E+2`, `١٢`, `1 000`, `1,5`, `NaN`, `Infinity` and `--1`: not taken as numbers
- D019 Numbers in the XML: `+336.9`, `336.`, `.9` and `-0.00`: taken as numbers
- D020 Values; Numbers in the XML: `+0336.90`: read as `336.90`

#### REQ-001-PRS-F005: Refusals and findings name their subject

**Description**:

- **Refusal**: A refusal's reason SHALL name:
  - the business term or group (`BT-n`, `BG-n`) it concerns, where there is one, or for a refusal of the model as data the path of fields instead (REQ-001-PRS-F009)
  - for a term or group within an invoice line (BG-25) also the line: its position among the lines and its identifier (BT-126), where it has one
- **Finding**: Reading's findings on a value of a business term (REQ-003-PRS-F008) SHALL name that term or its group in their text; a UBL `cac:TaxTotal` of another tax than VAT is no term's. A finding SHALL carry the ID of its rule, empty where the rule set gives none, and a location that selects its element with no prefixes declared, or `line n` where the XML Schema check names no element or one Haflinger can't tell from its siblings ([REQ-002-PRS-F002](req-002-conformance.md#req-002-prs-f002-findings)).

**Related URS**: REQ-001-URS-NF002

**Definition of Done**:

- D021 Finding: a malformed BT-9: the finding's text names `BT-9`
- D022 Refusal: a model with a float in BT-112: the reason names `BT-112`
- D023 Refusal: a model whose second line has BT-130 without BT-129: the reason names `BT-130`, the line's position and its BT-126, or for a line without BT-126 the position alone
- D024 Finding: a description (BT-123) in the additional document of BT-11, BT-17 or BT-18: the finding names BT-123 and that term
- D025 Finding: a UBL additional document's type code holding an element: the finding names BG-24 and BT-18, and in a credit note also BT-11
- D026 Finding: a credit note's second BT-11, a UBL payee's second BT-61 and a UBL payment means text (BT-82) given otherwise in another payment means: the finding on each names its term
- D027 Finding: a UBL VAT entry's second `cac:TaxCategory`: the finding names BT-118 to BT-121
- D028 Finding: a CII BT-8 holding an element: the finding names BT-8
- D029 Finding: for every file of the KoSIT suite's standard cases, every value that is read, as other text in its element reads otherwise, holding an element after its text: a `HAFL-VALUE` finding naming a term REQ-001-PRS-F001's table gives the fields its text gives or that the findings on the other text name; not the codes that select VAT, which give no term
- D030 Finding: each of these values written as `x`, which is no number or date: the `HAFL-VALUE` finding it gets, where it gets one, names such a term too
- D031 Finding: every element that gives a value, in the first file of the KoSIT suite's standard cases holding one at its path, followed by a copy of it whose values other than codes read otherwise: the model changes, or a `HAFL-DROPPED` finding names a term of the fields it gives, a group holding them, or a group the model holds as another's fields, as the seller's postal address (BG-5)
- D032 Refusal: for every file of the KoSIT suite's standard cases, every field and every entry of a tuple of the model read from it, given a value of no type the model takes: a refusal naming its term, or the term holding it for an identifier's value or scheme, and for a line's term starting with the line

#### REQ-001-PRS-F006: The public interface

**Description**:

- **Modules**: `haflinger` and `haflinger.pdf` SHALL be the library's only public modules; the name of every other module of the package SHALL start with an underscore.
- **Names**: The public names SHALL be those the `__all__` of `haflinger` and of `haflinger.pdf` lists, each importable from its module:
  - `haflinger`:
    - the entry points `read_invoice` (REQ-003-PRS-F001), `validate` (REQ-002-PRS-F001), `check_german_vat` (REQ-002-PRS-F012) and `write_cii` (REQ-004-PRS-F001)
    - the model's classes (REQ-001-PRS-F001), `is_credit_note` (REQ-001-PRS-F007), `Skonto`, `skonto_terms` and `read_skonto` (REQ-001-PRS-F008), `invoice_to_data` and `invoice_from_data` (REQ-001-PRS-F009) and `Syntax`, the type of `Invoice.syntax` (REQ-001-PRS-F002)
    - `ReadResult`
    - `Finding`, `Flag` and `is_valid` (REQ-002-PRS-F002)
    - `TARGET_PROFILES` (REQ-004-PRS-F002)
    - `InvoiceReadError`, its subclasses `NoInvoiceError` (REQ-003-PRS-F007), `InputTooLargeError` (REQ-001-PRS-NF003) and `TimeLimitError` (REQ-002-PRS-NF004), and `InvoiceWriteError`
  - `haflinger.pdf`, with the extra `pdf`: `extract_xml` (REQ-003-PRS-F007) and `embed` (REQ-004-PRS-F007)
- **Docstring**: The docstring of `haflinger` SHALL name its entry points and `haflinger.pdf`'s.
- **Internal names**: Every other name, and every name in a module whose name starts with an underscore, is internal.

**Related URS**: REQ-001-URS-NF005 | **Rationale**: [ADR-012](../arc42/adr/ADR-012-public-api.md). `haflinger.pdf` is a module of its own because it needs the extra; importing `haflinger` doesn't.

**Definition of Done**:

- D033 Modules: the package's modules other than `haflinger` and `haflinger.pdf`: their names start with an underscore
- D034 Names: the `__all__` of `haflinger` and of `haflinger.pdf`: exactly these names
- D035 Names: each of these names: resolves in its module
- D036 Names: `NoInvoiceError`, `InputTooLargeError` and `TimeLimitError`: subclasses of `InvoiceReadError`
- D037 Docstring: the docstring of `haflinger`: names the six entry points

#### REQ-001-PRS-F007: Credit notes

**Description**: `is_credit_note(type_code)` SHALL return `True` for an invoice type code (BT-3) that CEN's rule `BR-CL-01`, in the release Haflinger bundles, allows in a UBL credit note's `cbc:CreditNoteTypeCode`, and `False` for any other value, `None` included. In the release bundled now these are 81, 83, 261, 262, 296, 308, 381, 396, 420, 458, 502, 503 and 532. A code is compared as written, as the model holds it.

**Related URS**: REQ-001-URS-F004 | **Rationale**: A function beside the model, of the type code alone, so that it answers alike for an invoice read and one a caller builds, and the model keeps to EN 16931's business terms ([ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md)); no business term says whether an invoice is a credit note. Code 81, a credit note related to goods or services in UNTDID 1001, is on both of `BR-CL-01`'s lists, as UBL allows it in an invoice too; it is a credit note by its name and its list. A UBL `CreditNote` whose type code is an invoice's is no credit note by its code; `BR-CL-01` reports it. The codes are written out in the code, and a test compares them with the bundled rules, so that an update of CEN's rules that changes the list fails it; a release runs the tests against its wheel, so none ships with a list the rules don't give.

**Definition of Done**:

- D038 each of the codes above: `True`
- D039 `380`, `384`, `389`, `" 381"`, an empty text and `None`: `False`
- D040 the codes above: equal to the list of `cbc:CreditNoteTypeCode` in `BR-CL-01` of the bundled CEN UBL stylesheet
- D041 the type code of CEN's example UBL credit note, read: `True`; that of KoSIT case 01.01a, read: `False`

#### REQ-001-PRS-F008: Skonto

**Description**:

- **Discount**: A `Skonto` SHALL hold one discount for early payment:
  - `days` (`TAGE`), an `int`
  - `percent` (`PROZENT`), a `Decimal`
  - `base_amount` (`BASISBETRAG`), a `Decimal` or `None`, given only where the discount applies to less than the amount due (BT-115)
- **Lines**: `skonto_terms(*skontos)` SHALL return their lines for BT-20 in XRechnung's form, `#SKONTO#TAGE=n#PROZENT=p#` with `BASISBETRAG=b#` after the percentage where there is a base amount, in the order given and joined by a line feed, the percentage and the base amount with two decimal places, and `None` for no `Skonto`, as a missing BT-20 is.
- **Refusal**: `skonto_terms` SHALL raise `InvoiceWriteError` naming BT-20 for:
  - a value that isn't a `Skonto`
  - days that aren't an `int` from 0 to 999,999,999
  - a percentage that isn't a finite `Decimal` without a minus sign
  - a base amount that isn't a finite `Decimal`
  - a percentage or base amount it would have to round to two decimal places
- **Reading**: `read_skonto(payment_terms)` SHALL return a `Skonto` for each line of BT-20 that, without surrounding whitespace, has XRechnung's form, in order, its days as a number and its percentage and base amount as written, and `()` for `None`; a line of any other form is not read, and a `TAGE` of more than nine digits isn't either.

**Related URS**: REQ-001-URS-F005 | **Rationale**: The form is the one XRechnung's rule `BR-DE-18` checks in the release Haflinger bundles: capitals, no whitespace within a line, two decimal places, a base amount that may be negative, and a line feed after the last line, which `write_cii` adds (REQ-004). Functions beside the model keep BT-20 as text, which may hold other payment terms beside the discounts ([ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md)); the caller puts the lines into BT-20. Neither XRechnung's rule nor its message says from which date the days count, and Haflinger doesn't interpret them. A line read is no finding: its text stays in BT-20, and for an XRechnung invoice `BR-DE-18` reports one of another form. Nine digits keep reading outside input from converting a number without bound (REQ-001-PRS-NF001).

**Definition of Done**:

- D042 Lines: the values of KoSIT case 01.10a's three discounts: its three lines, in the order given, joined by a line feed
- D043 Lines: a percentage of `2` and a base amount of `-5.5`: `PROZENT=2.00#` and after it `BASISBETRAG=-5.50#`
- D044 Lines: no `Skonto`: `None`
- D045 Refusal: a percentage of `2.125` and a base amount of `1.005`, which would be rounded: `InvoiceWriteError` naming BT-20
- D046 Refusal: a negative, negative zero or infinite percentage and one as a `float`: `InvoiceWriteError` naming BT-20
- D047 Refusal: days of `-1`, of 1,000,000,000 and of `True`: `InvoiceWriteError` naming BT-20
- D048 Refusal: a value that isn't a `Skonto`: `InvoiceWriteError` naming BT-20
- D049 Refusal: a base amount of `NaN` and one as a `float`: `InvoiceWriteError` naming BT-20
- D050 Reading: KoSIT case 01.10a, in CII and in UBL: the three `Skonto`s with the values of its three lines, in order
- D051 Reading: a line with a base amount, spaces around it: read, with its base amount
- D052 Reading: lines of other text, a lower-case `#skonto#`, a percentage with one decimal place and a `TAGE` of ten digits: left out
- D053 Reading: `None`: `()`
- D054 Discount; Lines; Reading: the lines of discounts with and without a base amount, read again: the same values
- D055 Lines: an XRechnung invoice written with these lines: passes `BR-DE-18`

#### REQ-001-PRS-F009: The model as data

**Description**:

- **Writing**: `invoice_to_data(invoice, *, contents="base64")` SHALL return the `Invoice` as a `dict` that `json.dumps` takes as it is.
  - The invoice and each group in it SHALL be an object of its present terms, keyed by the model's field names; a term is present unless it is `None`, an empty tuple or a group none of whose terms is present.
  - A repeated group SHALL be a list of objects, `{}` for an element without a present term, so that positions stay.
  - Text SHALL be written as it is, a `Decimal` as its `str()` with a capital `E`, whatever the thread's `decimal` context says, a date as `YYYY-MM-DD`, an attachment's content (BT-125) as Base64 without line breaks, or left out with `contents="omit"`, and `Invoice.syntax` as it is; `Invoice.edition` follows from BT-24 and isn't written.
  - `invoice_to_data` SHALL refuse with `InvoiceWriteError`:
    - an invoice that isn't an `Invoice`
    - a value whose type isn't its field's, a subclass included (a `float` for a `Decimal`, a `datetime` for a date, a `list` for a tuple)
    - a `Decimal` that isn't finite
    - a `contents` other than `"base64"` and `"omit"`
- **Reading**: `invoice_from_data(data)` SHALL return the `Invoice` such data holds.
  - `invoice_from_data` SHALL refuse with `InvoiceReadError`:
    - data that isn't an object
    - a key that is no field of its group
    - a value of another form than `invoice_to_data` writes for its field:
      - text that isn't a string
      - a number other than a string that is a finite `Decimal`'s `str()`, such as `-1.50` or `1E+2`
      - a date other than a string `YYYY-MM-DD` naming a day
      - content that isn't Base64 as `invoice_to_data` writes it
      - a `syntax` other than `"cii"` and `"ubl"`
      - a group that isn't an object, or is an empty one
      - a repeated group that isn't a list of objects, or is an empty one
      - `null` for any term
- **Path**: Each refusal of a value, by either function, SHALL name the path of the value by field names and list positions from 0, such as `seller.contact.email` or `lines[1].net_amount`.
- **Round trip**: An invoice written and read back SHALL equal the invoice, `syntax` included, except that a group without a present term comes back as `None`, and with `contents="omit"` an attachment's content as `None`.

**Related URS**: REQ-001-URS-F006 | **Rationale**: Field names, not business term IDs: a field such as `Party.name` holds BT-27 for the seller and BT-44 for the buyer, and REQ-001-PRS-F001's table maps each path to its term, so refusals name the path. Numbers as text: most JSON readers make JSON numbers floats, which lose digits (REQ-001-PRS-F004); `str()` gives the same `Decimal` back, digits and exponent. Leaving the content out suits a caller that keeps the files apart; Base64 is the form the XML carries it in ([ADR-011](../arc42/adr/ADR-011-attached-documents.md)). The conversion follows the fields' type annotations, so that a term added to the model, of a type its fields have now, is in the data without a change; a field renamed changes the data as it changes the model. One form for each value keeps the reader strict: data from a process that read outside input is outside input itself.

**Definition of Done**:

- D056 Writing: an invoice with text, a date, numbers, a contact, a line and an attached document: an object of its present terms alone by the model's field names, `119.00` and `1E+2` as written, the date as `YYYY-MM-DD`, the content as Base64, `syntax` as it is
- D057 Writing: an invoice whose BT-24 names an edition: no `edition` in the data
- D058 Writing; Reading; Round trip: the model of every file of the KoSIT test suite, in both syntaxes, written, passed through `json.dumps` and `json.loads` and read back: equal, `syntax` included, its numbers the same as strings
- D059 Writing; Reading; Round trip: a model with every field of every group present, written, passed through `json.dumps` and `json.loads` and read back: equal, `syntax` included, its numbers the same as strings
- D060 Writing; Reading; Round trip: this model, written and read where the thread's `decimal` context writes a lower-case `e`: the same data, and equal when read back
- D061 Writing; Round trip: `contents="omit"`: an attached document's content comes back `None`, every other term the same
- D062 Writing; Round trip: a group without a present term: left out, comes back `None`
- D063 Writing; Round trip: an invoice line without a present term: `{}`, comes back a line
- D064 Writing; Path: a `float` for a `Decimal`, a `datetime` for a date, a `list` for a tuple, an `int` for text, a contact for a party, a `syntax` of `"xml"`, and a subclass of a group, of `Decimal` or of `str`: refused with `InvoiceWriteError`, naming the path, as `lines[0].id`
- D065 Writing; Path: a `NaN` and an infinite `Decimal`: refused with `InvoiceWriteError`, naming the path
- D066 Writing: a `Party` or a subclass of `Invoice` in the place of the invoice: refused with `InvoiceWriteError`
- D067 Writing: `contents="size"`: refused with `InvoiceWriteError`
- D068 Reading: `None`, a list, a text and an object with a key that isn't text: refused with `InvoiceReadError`
- D069 Reading; Path: an unknown key, `seller.nmae`, and `edition`: refused with `InvoiceReadError`, naming the path
- D070 Reading; Path: a number or a list for a text: refused with `InvoiceReadError`, naming the path, as `seller.contact.email`
- D071 Reading; Path: a JSON number, `1e2`, `01`, `-0.5E-7`, `1.0E+00`, `1_000`, ` 1`, `+1`, `.5` or `1.` as the second line's net amount: refused with `InvoiceReadError`, naming `lines[1].net_amount`
- D072 Reading; Path: `NaN`, `Infinity` and an exponent beyond what `Decimal` holds, also where the thread's `decimal` context doesn't trap it: refused with `InvoiceReadError`, naming the path
- D073 Reading; Path: `2026-02-30`, `20260101`, `2026-W49-7` and a date with a time: refused with `InvoiceReadError`, naming the path
- D074 Reading; Path: content that isn't Base64, is without its padding or broken by whitespace, `QR==` for `QQ==`, and non-ASCII content: refused with `InvoiceReadError`, naming the path
- D075 Reading; Path: a `syntax` of `"xml"`: refused with `InvoiceReadError`, naming `syntax`
- D076 Reading; Path: a group that isn't an object or is `{}`, and a repeated group that isn't a list, holds a text or is `[]`: refused with `InvoiceReadError`, naming the path
- D077 Reading; Path: `null` for a term, a group and a repeated group: refused with `InvoiceReadError`, naming the path

## PRS — Non-Functional

#### REQ-001-PRS-NF001: Outside input

**Description**:

- **Declarations**: XML that contains a document type declaration or an entity declaration SHALL be refused before any reader, stylesheet or rule processes it; XML embedded in a PDF SHALL be parsed by nothing else before this check.
- **References**: Nothing referenced in outside input, in XML or in a PDF (external file specifications, URLs, actions), SHALL be fetched, opened or run.
- **Files**: Reading and validation SHALL create no file and write nothing from an input to the file system; Python's bytecode cache of the library's own modules, which the interpreter writes on import as the caller has set it (REQ-002-PRS-NF005), is no such file.
- **Embedding**: `haflinger.pdf.embed`, whose input is the caller's own PDF, SHALL hand it to `factur-x` through a private temporary directory that is removed afterwards, leaving no file behind, and without `factur-x`'s check against a Saxon server, so that embedding opens no network connection.
- **Values**: The library SHALL use no value from an input as a path, URL or command; values such as file names are handed back as data.
- **Attachments**: An attached document's content (BT-125) SHALL be neither opened, rendered nor checked against its media type ([ADR-011](../arc42/adr/ADR-011-attached-documents.md)).

**Related URS**: REQ-001-URS-NF003

**Definition of Done**:

- D078 Declarations: an internal DTD, an internal entity, one that expands to others included, and an external entity: refused by `read_invoice` and by `validate`
- D079 Declarations: a PDF whose embedded XML declares an external entity: refused by `read_invoice`
- D080 Declarations: nothing reads an input's XML, embedded in a PDF or not, before this check (inspection)
- D081 References: a PDF whose file specification names a file outside it and embeds none: refused, that file not opened
- D082 References: no reference in an input is fetched, opened or run (inspection)
- D083 Files: reading a CII file, a UBL file and a ZUGFeRD PDF, and validating KoSIT case 01.01a and a Factur-X EXTENDED invoice: the calling process asks for no temporary file or directory
- D084 Files: reading and validation create no file and write nothing from an input (inspection)
- D085 Embedding: `haflinger.pdf.embed`: leaves no file in the working directory or the temporary one
- D086 Embedding: `haflinger.pdf.embed`: opens no network connection
- D087 Values: no input value reaches a path, URL or command (inspection)
- D088 Attachments: an attached document whose bytes are no PDF, its media type `application/pdf`: written, and read back with the same bytes
- D089 Attachments: no attached document is opened or rendered (inspection)

#### REQ-001-PRS-NF002: No Frappe

**Description**: Importing and using the library SHALL load no module of Frappe or ERPNext, the ERP system its first user runs on.

**Related URS**: REQ-001-URS-NF004

**Definition of Done**:

- D090 stand-ins for `frappe` and `erpnext` importable, as they are in a bench, and a fresh interpreter that imports every module of the library, reads CII, UBL and a ZUGFeRD PDF, validates, writes and embeds: neither stand-in imported, in it or in the rules' worker process, whose findings show it ran

#### REQ-001-PRS-NF003: Size limit

**Description**: Every entry point that takes outside input (`read_invoice`, `validate`, `check_german_vat`, `haflinger.pdf.extract_xml`) SHALL take a keyword argument `max_size`, in bytes, by default 100 MiB (104,857,600 bytes), and SHALL refuse input larger than it before parsing it, with `haflinger.InputTooLargeError`, a subclass of `InvoiceReadError`. XML embedded in a PDF SHALL count against the same limit, checked while it is decompressed, and is refused alike.

**Related URS**: REQ-001-URS-NF003 | **Rationale**: The default lies above the largest real invoice seen, 61.1 MB in the ZUGFeRD corpus; a caller with less memory to spare passes a lower `max_size`. The limit is the caller's, so a refusal by it has a class of its own: the caller can say so, or retry with a higher limit, without matching the reason's text. The memory reading takes is measured (REQ-003-PRS-NF002).

**Definition of Done**:

- D091 an input larger than `max_size`, for each entry point: `InputTooLargeError`, the reason naming the limit
- D092 an input as large as `max_size`, for each entry point: taken
- D093 each entry point without a `max_size`: 100 MiB, 104,857,600 bytes
- D094 104,857,601 spaces, which are no XML, to `read_invoice` without a `max_size`: refused for their size, naming 104,857,600 bytes, not as XML that is not well-formed
- D095 a PDF whose embedded file inflates beyond `max_size`: `InputTooLargeError` from `extract_xml`, without inflating it completely
- D096 a PDF whose embedded file inflates beyond `max_size`: `InputTooLargeError` from `read_invoice`

## Acceptance Criteria

- The model holds the business terms of REQ-001-PRS-F001, with equality and edition as REQ-001-PRS-F002 and REQ-001-PRS-F003 say.
- No value is rounded, reformatted or invented on reading or writing.
- Outside XML with a DTD or entity is refused before anything processes it, also when embedded in a PDF; outside input beyond its size limit is refused before parsing.
- Every refusal names its business term where there is one, every finding its rule where the rule set gives one.
- The library loads no Frappe or ERPNext module.
- The public names are those of `haflinger` and `haflinger.pdf`; every other module is private.
- `is_credit_note` tells a credit note by its type code, as the bundled official rules list them.
- Skonto is written into BT-20 and read from it in XRechnung's form.
- The model turns into JSON-ready data and back into the same model.

## Assumptions

- The model grows by need, in the order [ADR-007](../arc42/adr/ADR-007-model-scope-and-editions.md) sets. Which editions Haflinger supports is REQ-002's ([REQ-002-PRS-F009](req-002-conformance.md#req-002-prs-f009-editions-supported)).

## Open Questions

None at present. How the model takes in the 2026 edition is [ITEM-001](../backlog/item-001-en16931-2026.md)'s.
