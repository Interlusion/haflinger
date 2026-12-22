# Changelog

What changed in each release of Haflinger, for its callers. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html): while Haflinger is at 0.x, a minor version may break the interface ([ADR-013](https://github.com/Interlusion/haflinger/blob/main/docs/arc42/adr/ADR-013-releases.md)).

## [Unreleased]

## [0.7.2] - 2026-12-22

### Fixed

- A PDF that gives the invoice's file name, its embedded file, the filter or a decode parameter as `null`, or as a reference to an object that isn't there, reads as if that value weren't given, as the PDF format has it; so does a file name or embedded file that isn't of its type. Such a file name was refused with `NoInvoiceError`, though the PDF held the invoice.
- `write_cii`'s refusal of a Factur-X EXTENDED term for EN 16931 or XRechnung says that only the target profile EXTENDED has it; it still said that no target profile has.
- `read_invoice` reports an order date (BT-X-147, BT-X-146) it leaves out, because another order document of the CII invoice gives the reference (BT-13, BT-14) or a date before it, with a `HAFL-DROPPED` finding; it left it out silently.

## [0.7.1] - 2026-12-15

### Changed

- The findings of the Peppol rules XRechnung includes for a missing electronic address, `PEPPOL-EN16931-R010` (the buyer's) and `PEPPOL-EN16931-R020` (the seller's), and for a direct debit without a mandate reference, `PEPPOL-EN16931-R061`, name their terms: BT-49, BT-34 and BT-89. Their texts name none and they are located at an element that gives no field, so `Finding.terms` was empty.

## [0.7.0] - 2026-12-08

### Added

- The Factur-X EXTENDED terms ERPNext fills, by FeRD's IDs, read from CII: `Invoice.payment_schedule`, each payment term a `PaymentTerm` with its description (BT-20), due date (BT-9), partial amount (BT-X-275) and discount terms (`PaymentDiscount`, BG-X-44), read in every profile where an invoice holds more than one payment term or one with a partial amount or discount terms; `Invoice.purchase_order_date` (BT-X-147) and `sales_order_date` (BT-X-146); `Contact.fax` (BT-X-107, BT-X-115); `InvoiceLine.delivery_note` (`DeliveryNote`, BG-X-83); and in EXTENDED, `Invoice.logistics_charges` (`LogisticsCharge`, BG-X-42). A finding's `terms` can name these IDs. `write_cii` writes them for the new target profile EXTENDED and refuses them for EN 16931 and XRechnung, which don't have them.
- Factur-X EXTENDED as a target profile: `TARGET_PROFILES` gains `urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended`, which `write_cii` writes with the EXTENDED terms the model holds (a payment schedule as one payment term each, BT-9 and BT-20 then missing or the schedule's) and checks with FeRD's EXTENDED XML Schema and rules, and `haflinger.pdf.embed` embeds with the conformance level `EXTENDED`.

### Changed

- The worker process that runs the official rules ends once it has had no call for 5 minutes, so that a long-lived host doesn't keep its memory, about 215 MB, while idle; the next call starts it again, which takes up to a second more. The environment variable `HAFLINGER_WORKER_IDLE` sets the idle time in seconds, 0 keeping the worker as long as the calling process lives, as it was before; a value that isn't a number of seconds from 0 to a year is refused as an invalid `HAFLINGER_RULES_TIMEOUT` is.
- Several payment terms in one invoice no longer give `HAFL-DROPPED` findings for the further due dates (BT-9) and descriptions (BT-20): the payment schedule holds them, and BT-9 and BT-20 stay the first's. A CII contact holding only a fax number is now the contact.

### Fixed

- Reading a Factur-X EXTENDED invoice no longer counts a line twice: a line whose subtype isn't `DETAIL`, such as `GROUP` or `INFORMATION`, which EXTENDED doesn't count in the totals, was read as an invoice line beside the lines it groups; it is now left out with a `HAFL-DROPPED` finding naming its subtype and its identifier (BT-126).

## [0.6.0] - 2026-12-06

### Added

- `TimeLimitError`, a subclass of `InvoiceReadError`, for a time limit passed, so that a caller tells it from a refusal of the input: `validate` and `check_german_vat` raise it when the official rules don't end within `timeout`, waiting for another call included, and `haflinger.pdf.extract_xml` and `read_invoice` when looking for the invoice in a PDF takes more than 3 s. The rules may end on a later try or with a higher `timeout`; a PDF takes milliseconds, and one past its 3 s is hostile or malformed and fails again. A worker that dies or can't be started, and a `timeout` that isn't valid, stay `InvoiceReadError`; `write_cii` and `embed` keep `InvoiceWriteError`. Code catching `InvoiceReadError` catches it, as before.
- `invoice_to_data` and `invoice_from_data`: the model as a `dict` that `json.dumps` takes as it is, and back, so that an invoice goes to another process or into storage without pickle. Each group is an object of its present terms by the model's field names, repeated groups are lists, numbers are their `Decimal`'s `str()`, dates `YYYY-MM-DD`, and an attachment's content is Base64 or, with `contents="omit"`, left out. Reading refuses any other form with `InvoiceReadError`, naming the path, such as `lines[1].net_amount`; writing refuses a value its field doesn't take with `InvoiceWriteError`. A round trip gives the same `Invoice`, except that a group without a present term comes back as `None`.

## [0.5.0] - 2026-12-06

### Added

- `NoInvoiceError` and `InputTooLargeError`, subclasses of `InvoiceReadError`, so that a caller tells two refusals apart without matching the reason's text. `haflinger.pdf.extract_xml` and `read_invoice` raise `NoInvoiceError` for a readable PDF that holds no embedded invoice, such as a scanned paper invoice, an XML under another name than the four invoice names included; a PDF that isn't readable, or holds an invoice that isn't taken out, stays `InvoiceReadError`, and so does one whose catalogue or tree of embedded files is broken, with a reason of its own, where before it was said to hold no invoice. Every entry point that takes `max_size` raises `InputTooLargeError` for input larger than it, and `extract_xml` and `read_invoice` also for an embedded invoice that inflates beyond it. Code catching `InvoiceReadError` catches both, as before.

## [0.4.0] - 2026-12-03

### Added

- `is_credit_note(type_code)` says whether an invoice is a credit note, by its type code (BT-3): `True` for the codes CEN's rule `BR-CL-01` allows in a UBL credit note, in the official rules Haflinger bundles (81, 83, 261, 262, 296, 308, 381, 396, 420, 458, 502, 503 and 532), `False` for any other and for `None`.
- `Skonto`, `skonto_terms(*skontos)` and `read_skonto(payment_terms)` write early-payment discounts into the payment terms (BT-20) and read them from it, as lines such as `#SKONTO#TAGE=14#PROZENT=2.00#`, in the form XRechnung's rule `BR-DE-18` checks. `skonto_terms` refuses with `InvoiceWriteError` a value it would have to round; `read_skonto` leaves out lines of any other form.
- `Finding.terms`: the business terms a finding concerns, such as `("BT-3",)` for `BR-CL-01` on an invoice type code, so that a caller can show it beside its field for that term. They are the terms the finding's text names, or else the fields read from the element at its location, a unit code (BT-130) or a scheme (`BT-29-1`) in its attributes included; `()` where none is known. The findings of `validate`, `check_german_vat`, `read_invoice` and `InvoiceWriteError` carry them; `Finding` takes `terms` as an optional keyword. The `HAFL-DROPPED` text for a UBL VAT entry's second `cac:TaxCategory` lists BT-118, BT-119, BT-120 and BT-121 instead of "BT-118 to BT-121".

### Fixed

- `read_invoice`'s `HAFL-VALUE` finding for a date that isn't one in its form reads "is not written as a date in the form YYYYMMDD" (CII) or "… YYYY-MM-DD" (UBL). Before, it read "as a date as YYYYMMDD".
- `haflinger.pdf.embed`'s refusal of a CII invoice without BT-24 says "this is cii without BT-24". Before, it read "this is cii with BT-24 None".

## [0.3.1] - 2026-11-30

### Fixed

- `read_invoice` leaves out a UBL seller's, buyer's or tax representative's `cac:PartyTaxScheme` whose `cac:TaxScheme` has no `cbc:ID` with a `HAFL-DROPPED` finding naming its `cbc:CompanyID`, as it does a CII tax registration without `schemeID`. Before, it dropped the VAT identifier (BT-31, BT-48, BT-63) or the seller's tax registration identifier (BT-32) without a finding; CEN's rules count such a tax scheme for neither.
- `haflinger.pdf.embed` replaces the PDF's document information with the invoice's, as its docstring says. Before, the input's other entries, such as `/Producer` and keys of its own, stayed in the result beside the invoice's title, subject, author and keywords.
- `read_invoice` leaves out a UBL tax representative's `cac:PartyTaxScheme` of another tax scheme than VAT, such as `VA`, with a `HAFL-DROPPED` finding naming BT-63 and quoting its `cbc:CompanyID`, as it does in CII. Before, it dropped the identifier without a finding.
- `read_invoice` reads a UBL VAT total (BT-110, BT-111) from the `cbc:TaxAmount` its `cac:TaxTotal` was chosen by. Before, where a first `cbc:TaxAmount` held an element and a second one a value, it read the first, which its `HAFL-VALUE` finding calls missing, and lost the second without a finding.
- `haflinger.pdf.extract_xml`, and `read_invoice` with a PDF, refuse an embedded invoice stored with FlateDecode and decode parameters other than none or a `/Predictor` of 1 with a reason naming the parameters. Before, the reason said that FlateDecode isn't decoded.
- `haflinger.pdf.extract_xml`, and `read_invoice` with a PDF, read a PDF whose tree of embedded files gives its `/Names` or `/Kids` array as a reference to an object, which the PDF format allows, and take an embedded invoice whose `/Filter` or `/DecodeParms` array, or a `/Predictor` of 1 within its decode parameters, is one. Before, such a tree was read as holding no embedded files, and such a filter or predictor refused.
- A `HAFL-XSD` finding located at a line names the input's line also where the invoice's XML declaration spans several lines. Before, it named the line above.
- `validate`, and `write_cii` for XRechnung, keep the findings of XRechnung's rules where CEN's rules, which XRechnung's rule sets run too, fail on the invoice with a `HAFL-RULES` finding, and the other way round, as KoSIT's validator does. Before, such a rule set gave only `HAFL-RULES`.
- `write_cii` refuses a number below 1 with 1,000 digits after the point, as it has more than 1,000 digits in plain notation, its leading `0` included. Before, it wrote it, and `validate` refused the invoice it wrote.
- `haflinger.pdf.embed` refuses an XML whose BT-24 a comment or a processing instruction splits, such as `urn:cen.eu:en16931<!-- -->:2017`, as KoSIT's validator then chooses no scenario and rejects the invoice; the reason names BT-24's pieces. Before, it compared BT-24's text with the comment left out and handed out a ZUGFeRD PDF its recipient's validator refuses.
- `write_cii` refuses a credit transfer (BG-17) that holds its provider (BT-86) but no account (BT-84, BT-85), as EN 16931 requires BT-84. Before, under a means code other than `30` and `58`, which CEN's `BR-50` checks, it wrote the provider alone, and the invoice read back without the credit transfer.
- `haflinger.pdf.embed` quotes BT-24 in its refusal of another profile shortened to its start and its end, as findings quote values. Before, the reason held a long BT-24 whole.
- `read_invoice`, `validate`, `check_german_vat` and `haflinger.pdf.embed` read an invoice whose XML declaration names UTF-8 otherwise, such as `encoding="UTF8"`, as UTF-8, as validation's XML Schema check and KoSIT's validator do. Before, they refused it as not well-formed at its first character beyond ASCII, such as an umlaut.
- `haflinger.pdf.extract_xml`, and `read_invoice` and `haflinger.pdf.embed` with a PDF, leave a profiler the calling thread has set as it is, and then apply no time limit. Before, a profiler set from C, as pyinstrument sets one, made them refuse every PDF as not readable and was unset.
- `read_invoice` reports a value written only after an element within it, such as `<ram:Name><b/>Example GmbH</ram:Name>`, with a `HAFL-VALUE` finding and reads it as missing, as it does one written before the element. Before, it took the value's group for empty, so that a payee (BG-10), a document reference or another group was left out without a finding.

## [0.3.0] - 2026-11-26

### Added

- `check_german_vat(data)` checks a CII invoice or a UBL invoice or credit note that German invoicing law (§14 UStG) governs, which the caller decides, for what §14(4) UStG asks beyond the rules of its profile: KoSIT's German rules of XRechnung run on any profile and give `BR-DE-TMP-32` (the time of supply, `information`), `BR-DE-3`, `BR-DE-4`, `BR-DE-8` and `BR-DE-9` (city and post code of seller and buyer). Factur-X MINIMUM and BASIC WL get `HAFL-DE-PROFILE`, as they are no e-invoices under §14(1) UStG; small invoices of at most 250 EUR (§33 UStDV) drop the time of supply and the buyer's address, credit notes (`381`) and advance payments (`386`) the time of supply. It refuses what `validate` refuses, checks the XML Schema first and takes `max_size` and `timeout`. Every finding is meant to be shown, whatever its flag; `is_valid` isn't for them ([ADR-014](https://github.com/Interlusion/haflinger/blob/main/docs/arc42/adr/ADR-014-german-vat-checks.md)).

## [0.2.1] - 2026-11-20

### Fixed

- `read_invoice` leaves out a UBL VAT breakdown entry (`cac:TaxSubtotal`) or line tax category (`cac:ClassifiedTaxCategory`) of a tax other than VAT, such as `GST`, with a `HAFL-DROPPED` finding naming its tax scheme, as it does in CII, and a `cac:TaxTotal` holding only such entries gives no VAT total (BT-110, BT-111). Before, it read them as VAT without a finding; CEN's rules reject such an invoice. Of two `cac:TaxTotal` in one currency, the one holding the VAT breakdown gives BT-110, also where one without subtotals comes first, which before took BT-110 and left the breakdown out.
- `haflinger.pdf.embed` checks the PDF it writes and refuses, with `InvoiceWriteError` naming what differs, one that doesn't relate the invoice as `/Alternative`, or whose XMP metadata doesn't declare PDF/A-3b, an extension schema of Factur-X's namespace and, in that namespace, exactly one profile `EN 16931`, file name `factur-x.xml`, version `1.0` and document type `INVOICE`. Before, it handed out whatever `factur-x` wrote: the tests check the release they run with, and the extra `pdf` allows any from 7.9 on.

## [0.2.0] - 2026-11-18

An alpha. A finding's `location` is written anew, so code that reads it may need to change.

### Changed

- A finding's `location` is written as the official rules write theirs, an XPath whose every step is `Q{namespace}name[position]`, for Haflinger's own findings and the XML Schema check's too: it selects its element with no prefixes declared. Before, those gave paths with prefixes that nothing declared, and a UBL root without one. Where the XML Schema check names no element, or one that can't be told from its siblings, its finding still gives the line, `line n`.
- A refusal of `write_cii` for a term within an invoice line names the line: its position and its identifier (BT-126). A refusal for an entry of a group names its position among them.
- `validate` refuses an invoice whose empty elements' locations total more than 10,000,000 characters, with `InvoiceReadError`: each empty element fails `PEPPOL-EN16931-R008`, and a few hundred nested deep in a long namespace gave findings that took gigabytes.
- Tested on Linux on ARM and on macOS on Apple Silicon too, besides Linux on x86; the package names macOS among its operating systems.
- veraPDF, the reference PDF/A validator, checks in CI that the PDFs `haflinger.pdf.embed` writes are PDF/A-3.
- KoSIT's validator, the official tool, checks in CI that it gives the same verdict and the same findings as `validate` over KoSIT's test suite and the invoices `write_cii` writes from it.
- phax's converter `en16931-cii2ubl` checks in CI that the UBL copies it makes of the invoices `write_cii` writes from KoSIT's test suite, and of the ZUGFeRD corpus's CII invoices, read to the same model as the CII invoices.

### Fixed

- `validate`, `read_invoice` and `haflinger.pdf.embed` refuse an invoice any of whose BT-24 elements names another edition than 2017 anywhere in its whole text. Before, they checked only the start of the BT-24 that reading takes, the first that holds a value: an invoice whose second BT-24 names another edition, whose BT-24 holds an element, or whose BT-24 names another edition after a comment, was read with a `HAFL-DROPPED` or `HAFL-VALUE` finding or none; `embed` now refuses it with the edition as its reason. The reason quotes BT-24 shortened.
- `validate` runs the rules on a UBL invoice whose extension (`ext:ExtensionContent`) is nested more than 96 levels deep, or holds an element of more than 200 attributes, as KoSIT's validator does. Before, Saxon refused it at SaxonC's strict limits, 100 levels and 200 attributes, and `validate` gave a `HAFL-RULES` finding that made the invoice invalid. Saxon now parses up to 2,048 levels, where the XML Schema check stops with a `HAFL-XSD` finding, and up to 10,000 attributes, the limit of KoSIT's validator.
- `validate` compares BT-24 as KoSIT's validator does where a comment or a processing instruction splits it: by its whole text for XRechnung in a UBL invoice, by each piece of text otherwise, every BT-24 element counted, a Factur-X profile only where no profile of KoSIT's matches. Before, it compared the text with comments left out, and could run another profile's rules than KoSIT's validator, or a profile's rules where KoSIT's validator chooses none. A BT-24 that matches more than one profile names none, as in KoSIT's validator: CEN's rules run, with a `HAFL-PROFILE` warning.
- `read_invoice` reports a CII seller's or buyer's tax registration it leaves out, one with another `schemeID` than `VA` or, for the seller, `FC`, or none, with a `HAFL-DROPPED` finding; before, it left it out without one. Among them is `schemeID` `VAT`, which some producers write for `VA`; the official rules don't count it as a VAT identifier either. A CII tax representative's registration without `schemeID` is no longer read as its VAT identifier (BT-63), as CEN's `BR-56` counts only `VA`; it is left out with a finding too.
- `read_invoice` reads a UBL party's tax scheme `VAT` in any case, as CEN's rules do: a seller's `vat` gives its VAT identifier (BT-31), not its tax registration identifier (BT-32), a buyer's its VAT identifier (BT-48), which was left out, and a tax representative's its VAT identifier (BT-63), which was left out too.
- `validate` no longer raises `UnicodeDecodeError` for an invoice with an element whose prefixed name is longer than 98 bytes and holds characters outside ASCII; the XML Schema check's finding gives its line.

## [0.1.0] - 2026-11-11

The first release, an alpha; the README lists its known limits.

### Added

- One model of the EN 16931 business terms, frozen dataclasses with amounts as `Decimal` exactly as written.
- `read_invoice`: invoices in CII and UBL, and ZUGFeRD and Factur-X PDFs with the extra `pdf`, read into the model, with findings for what reading couldn't take in; outside input parsed without DTDs, entities or network access, within a size limit.
- `validate` and `is_valid`: the XML Schema, then the official rules chosen by BT-24: CEN's EN 16931 rules, KoSIT's XRechnung 3.0 rules and FeRD's Factur-X rules per profile, run unchanged in a worker process within a time limit.
- `write_cii` and `TARGET_PROFILES`: CII for EN 16931 and XRechnung 3.0, handed out only when it passes the XML Schema and the official rules of its target profile.
- `haflinger.pdf.extract_xml` and `haflinger.pdf.embed`, with the extra `pdf`: the invoice taken out of a ZUGFeRD PDF, and embedded into a PDF/A as a ZUGFeRD PDF of the profile EN 16931.
- The official files: KoSIT's validator configuration for XRechnung 3.0.2 (`v2026-08-31`, with CEN's rules 1.3.16), KoSIT's visualisation (`v2026-10-13`), FeRD's ZUGFeRD 2.5.2 (Factur-X 1.09.2) and SchXslt 1.10.1.

[0.1.0]: https://github.com/Interlusion/haflinger/tree/v0.1.0
[0.2.0]: https://github.com/Interlusion/haflinger/compare/v0.1.0...v0.2.0
[0.2.1]: https://github.com/Interlusion/haflinger/compare/v0.2.0...v0.2.1
[0.3.0]: https://github.com/Interlusion/haflinger/compare/v0.2.1...v0.3.0
[0.3.1]: https://github.com/Interlusion/haflinger/compare/v0.3.0...v0.3.1
[0.4.0]: https://github.com/Interlusion/haflinger/compare/v0.3.1...v0.4.0
[0.5.0]: https://github.com/Interlusion/haflinger/compare/v0.4.0...v0.5.0
[0.6.0]: https://github.com/Interlusion/haflinger/compare/v0.5.0...v0.6.0
[0.7.0]: https://github.com/Interlusion/haflinger/compare/v0.6.0...v0.7.0
[0.7.1]: https://github.com/Interlusion/haflinger/compare/v0.7.0...v0.7.1
[0.7.2]: https://github.com/Interlusion/haflinger/compare/v0.7.1...v0.7.2
[unreleased]: https://github.com/Interlusion/haflinger/compare/v0.7.2...HEAD
