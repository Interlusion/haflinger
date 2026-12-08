<p align="center"><img src="https://raw.githubusercontent.com/Interlusion/haflinger/main/docs/assets/logo.png" alt="Haflinger's logo: a Haflinger horse with a blond mane, a visor and a gold tooth" width="160"></p>

<h1 align="center">Haflinger</h1>

E-invoicing in Python: ZUGFeRD, XRechnung and Peppol, on one model of the EN 16931 business terms. Built for ERPNext first. *Das Zugpferd für ZUGFeRD und XRechnung.*

**Status:** built from its specs: reading CII, UBL and ZUGFeRD PDFs, validating with the official rules, writing CII and ZUGFeRD PDFs (EN 16931); the model holds the document's terms (references, parties, delivery, payment, allowances and charges, totals, VAT breakdown, supporting documents with their attachments) and a line's references, period, allowances and charges, price and item with its attributes: 82 of the 86 invoices of KoSIT's test suite, read and written again as XRechnung 3.0 with at most one preceding invoice, pass the official rules. Released on PyPI, an alpha: while Haflinger is at 0.x, a minor version may change the API ([changelog](https://github.com/Interlusion/haflinger/blob/main/CHANGELOG.md)), and the known limits below say what it doesn't do yet.

## What it is

- **A Python library.** One model of the EN 16931 business terms. It reads invoices in CII, UBL and from ZUGFeRD PDFs, validates them with the official rules, and writes CII and ZUGFeRD PDFs. Any Python software can use it; it needs no ERP system to run or to be tested.
- **Built on the official artefacts**: KoSIT's and CEN's rules run unchanged, and the official test files are the reference ([ADR-003](https://github.com/Interlusion/haflinger/blob/main/docs/arc42/adr/ADR-003-integrate-dont-implement.md)).
- **ERPNext first.** [Haflinger Saddle](https://github.com/Interlusion/haflinger-saddle), an ERPNext app in its own repository, maps ERPNext's sales and purchase invoices to and from the model ([ADR-001](https://github.com/Interlusion/haflinger/blob/main/docs/arc42/adr/ADR-001-library-and-app.md)).

## What it is not

- Not a Peppol access point: Peppol goes through a certified provider.
- Not affiliated with or endorsed by Frappe Technologies. ERPNext and Frappe are their trademarks.

## Installation

From PyPI, with the extra `pdf` for ZUGFeRD PDFs; Python 3.14 (later versions should work, but aren't tested), tested on Linux on x86 and ARM and on macOS on Apple Silicon:

```sh
uv add "haflinger[pdf]"    # or: pip install "haflinger[pdf]"
```

## Example

Reading, validating and writing an invoice:

```python
from dataclasses import replace
from pathlib import Path

from haflinger import TARGET_PROFILES, is_valid, read_invoice, validate, write_cii

data = Path("invoice.xml").read_bytes()  # CII or UBL
result = read_invoice(data)  # the model, and what reading couldn't take in
findings = validate(data)  # the XML Schema's and the official rules' verdict, within 60 s
invoice = result.invoice
print(invoice.number, invoice.totals and invoice.totals.amount_due, is_valid(findings))

# CII, handed out only when it passes the XML Schema and the official rules
# of its target profile: plain EN 16931, XRechnung 3.0 or Factur-X EXTENDED
xml = write_cii(replace(invoice, specification_id=TARGET_PROFILES[0]))
```

`is_valid` judges the rules that ran: where BT-24 names no supported profile, or none, `validate` runs CEN's EN 16931 rules alone and adds a `HAFL-PROFILE` warning. Reading's findings are no verdict, and an `InvoiceWriteError` is a refusal whatever findings it holds.

Each finding names the business terms it concerns in `terms`, such as `("BT-3",)` for an invoice type code the code list doesn't hold, so that it can be shown beside the field for that term: the terms the rule's text names, or else the fields read from the element the finding is located at; empty where none is known ([REQ-002-PRS-F016](https://github.com/Interlusion/haflinger/blob/main/docs/specs/req-002-conformance.md#req-002-prs-f016-the-terms-of-a-finding)).

Where German invoicing law (§14 UStG) governs an invoice, which the caller decides, `check_german_vat(data)` reports what §14(4) UStG asks beyond the rules of its profile, with KoSIT's German rules on any profile: the time of supply, and city and post code of seller and buyer. Factur-X MINIMUM and BASIC WL get `HAFL-DE-PROFILE` instead, as they are no e-invoices under §14(1) UStG. Every finding is meant to be shown, whatever its flag; `is_valid` isn't for them. Its docstring lists what it doesn't check ([ADR-014](https://github.com/Interlusion/haflinger/blob/main/docs/arc42/adr/ADR-014-german-vat-checks.md)).

`is_credit_note(invoice.type_code)` says whether an invoice is a credit note, by its type code (BT-3) and the codes the bundled official rules give a credit note, 381 and 81 among them.

Early-payment discounts (Skonto) have no business term in EN 16931; XRechnung states them in the payment terms (BT-20) as lines such as `#SKONTO#TAGE=14#PROZENT=2.00#`. `skonto_terms(Skonto(days=14, percent=Decimal("2.00")))` writes those lines, or `None` for no discount, to put into `Invoice.payment_terms`, and `read_skonto(invoice.payment_terms)` reads them back as `Skonto` values.

`invoice_to_data(invoice)` turns an `Invoice` into a `dict` that `json.dumps` takes as it is, numbers and dates as text and an attachment's content as Base64 or, with `contents="omit"`, left out; `invoice_from_data(data)` turns it back into the same `Invoice` and refuses any other form with `InvoiceReadError`, naming the path, such as `lines[1].net_amount`. An invoice goes so to another process or into storage without pickle ([REQ-001-PRS-F009](https://github.com/Interlusion/haflinger/blob/main/docs/specs/req-001-core.md#req-001-prs-f009-the-model-as-data)).

Factur-X EXTENDED goes far beyond EN 16931; Haflinger holds of it only the terms ERPNext fills, by FeRD's IDs, and writes EXTENDED with these alone ([ADR-007](https://github.com/Interlusion/haflinger/blob/main/docs/arc42/adr/ADR-007-model-scope-and-editions.md)):

| In the model | Terms | What it is |
| :- | :- | :- |
| `Invoice.payment_schedule`, of `PaymentTerm` and `PaymentDiscount` | BT-20-00, BT-X-275, BG-X-44 | Instalments, each with its description, due date and amount, and early-payment discounts |
| `Invoice.purchase_order_date`, `Invoice.sales_order_date` | BT-X-147, BT-X-146 | The dates of the purchase order (BT-13) and the sales order (BT-14) |
| `Contact.fax` | BT-X-107, BT-X-115 | The seller's and the buyer's contact fax number |
| `InvoiceLine.delivery_note`, a `DeliveryNote` | BG-X-83 | A line's delivery note: its number, line and date |
| `Invoice.logistics_charges`, of `LogisticsCharge` | BG-X-42 | Freight and other logistics service charges, which count in the totals |

Reading takes them from an invoice of any profile, logistics charges from EXTENDED only. `write_cii` writes them for the target profile EXTENDED and refuses a model holding one for EN 16931 or XRechnung, which don't have them.

The names `haflinger` and `haflinger.pdf` export are the API; every other module is internal ([ADR-012](https://github.com/Interlusion/haflinger/blob/main/docs/arc42/adr/ADR-012-public-api.md)).

The official rules run in a worker process that Haflinger starts, within a time limit: `timeout=` on `validate`, `check_german_vat`, `write_cii` and `embed`, by default the environment variable `HAFLINGER_RULES_TIMEOUT` or 60 seconds. The worker holds about 215 MB; it ends once it has had no call for `HAFLINGER_WORKER_IDLE` seconds, by default 300, and the next call starts it again, which takes up to a second more; 0 keeps it as long as the calling process lives.

A ZUGFeRD PDF, with the extra `pdf`: `read_invoice` reads it directly; validate the invoice embedded in it.

```python
from haflinger.pdf import embed, extract_xml

pdf = Path("invoice.pdf").read_bytes()
findings = validate(extract_xml(pdf))
# PDF/A in, PDF/A-3 out; the CII of the target profile EN 16931 or EXTENDED
zugferd = embed(Path("rendered-pdfa.pdf").read_bytes(), xml)
```

Input that can't be read is refused with `InvoiceReadError` and a reason for people. Three of its subclasses let a caller tell refusals apart without reading the reason: `NoInvoiceError`, a PDF that holds no invoice, such as a scanned paper invoice; `InputTooLargeError`, input, or an invoice embedded in a PDF, larger than `max_size`; and `TimeLimitError`, a time limit passed, no verdict on the invoice: the official rules' `timeout`, which a later try or a higher `timeout` may meet, or the 3 s of looking for the invoice in a PDF, which only a hostile or malformed PDF passes.

## Known limits

What Haflinger doesn't do yet ([backlog](https://github.com/Interlusion/haflinger/blob/main/docs/backlog/backlog.md)):

- **Writing** targets EN 16931, XRechnung 3.0 and Factur-X EXTENDED, as CII: not XRechnung's extension or CVD, the other Factur-X profiles, or UBL; EXTENDED with the EXTENDED terms the model holds only. `write_cii` refuses a model whose BT-24 names another profile before it writes, as it does 8 of KoSIT's 86 test invoices, which name XRechnung's extension or CVD; written as XRechnung 3.0 instead, 4 of them fail the official rules on codes or terms only their own profile allows.
- **One preceding invoice**: CII D16B holds one (BG-3), so `write_cii` refuses a model with more, as UBL invoices can carry, before it writes.
- **ZUGFeRD PDFs**: `embed` writes the profiles EN 16931 and EXTENDED only, from a PDF that already is PDF/A-1, -2 or -3 and holds no name tree (`/Names`, such as named destinations or embedded files) and no associated files (`/AF`), which embedding would drop.
- **Peppol**: the Peppol BIS rules don't run; a Peppol invoice gets CEN's EN 16931 rules and a `HAFL-PROFILE` warning.
- **The 2017 edition only**: the model holds the terms of EN 16931-1:2017, and reading, validation and writing refuse an invoice of another edition, such as 2026, naming it; extensions, such as XRechnung's, stay in the original invoice.
- **Factur-X EXTENDED**: an EXTENDED invoice is read as its EN 16931 part, with the EXTENDED terms ERPNext fills, listed above, and validated with FeRD's EXTENDED rules; its other values stay in the original. Some are left out with a `HAFL-DROPPED` finding: a term the model holds once but the invoice repeats, a tax other than VAT, a charge on a line's price, an item attribute's type code or measured value, and a line that groups or informs (a subtype other than `DETAIL`), which EXTENDED doesn't count in the totals. Writing EXTENDED writes them ([ITEM-017](https://github.com/Interlusion/haflinger/blob/main/docs/backlog/archive/item-017-extended-subset.md)).
- **ZUGFeRD 1.0**: reading takes ZUGFeRD 2 and Factur-X, which are CII D16B; a ZUGFeRD 1.0 invoice (`CrossIndustryDocument`), as XML or in a PDF, is refused with `InvoiceReadError` naming the format.
- **Nesting and other limits**: `validate` gives `HAFL-XSD` for a document nested deeper than 2,048 elements, where the XML Schema check stops, though KoSIT's validator checks it; and `validate` and `check_german_vat` refuse, with `InvoiceReadError`, an invoice that holds more than 1,000 empty elements or empty elements whose locations total more than 10,000,000 characters, a number of more than 1,000 digits, or a telephone number of more than 100 characters, on which the rules would take minutes or gigabytes.
- **Platforms**: tested with Python 3.14 on Linux on x86 and ARM and on macOS on Apple Silicon, not on Intel Macs; the official rules run in a worker process that needs a POSIX system, so not Windows, and `saxonche` has no wheel for musl (Alpine).
- **Large outside input**: reading a hostile file near the default `max_size` takes a lot of memory; pass a smaller `max_size` for invoices from outside.

## Development

Python 3.14 and [uv](https://docs.astral.sh/uv/); details in the [development guide](https://github.com/Interlusion/haflinger/blob/main/docs/guides/development.md).

```sh
uv sync --all-extras
uv run pytest
```

Documentation: [docs/README.md](https://github.com/Interlusion/haflinger/blob/main/docs/README.md).

## Scope

Haflinger is maintained for our own use, first for ERPNext. Contributions are welcome ([contributing](https://github.com/Interlusion/haflinger/blob/main/CONTRIBUTING.md)); support isn't promised. Report vulnerabilities privately, as the [security policy](https://github.com/Interlusion/haflinger/blob/main/SECURITY.md) describes.

## Licence

Haflinger's code is Apache-2.0. The package also ships official files under their own terms, unchanged: CEN's EN 16931 rules under EUPL-1.2, SchXslt under MIT, the XML Schemas of UN/CEFACT, OASIS and W3C under the notices in their headers, and two schemas of ETSI's that carry none. [THIRD-PARTY-NOTICES](https://github.com/Interlusion/haflinger/blob/main/THIRD-PARTY-NOTICES) lists them with their terms ([ADR-009](https://github.com/Interlusion/haflinger/blob/main/docs/arc42/adr/ADR-009-licences-and-name.md)).

Validation runs the official rules with The Saxon XSLT and XQuery Processor from Saxonica Limited (https://www.saxonica.com/): SaxonC-HE, installed as the `saxonche` package under MPL-2.0. Haflinger requires it and ships none of its files.
