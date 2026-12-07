"""Haflinger: e-invoicing on one EN 16931 model.

An invoice is read into the model, validated with the official rules and written as CII:

- `read_invoice(data)` reads a CII or UBL invoice, or with the extra `pdf` a ZUGFeRD PDF, into a
  `ReadResult`: the `Invoice` and the findings of reading it, which are no verdict (REQ-003);
- `validate(data)` checks a CII or UBL invoice against its XML Schema and the official rules of
  its profile and returns their findings; `is_valid(findings)` says whether none of them is
  `fatal` or `error`. A `HAFL-PROFILE` warning says that the profile's own rules weren't run,
  only CEN's EN 16931 rules (REQ-002);
- `check_german_vat(data)` checks a CII or UBL invoice that German invoicing law (§14 UStG)
  governs for what §14(4) UStG asks beyond its profile's rules, with KoSIT's German rules on
  any profile but Factur-X MINIMUM and BASIC WL, which get `HAFL-DE-PROFILE`; every finding is
  meant to be shown (REQ-002, ADR-014);
- `write_cii(invoice)` writes an `Invoice` whose BT-24 is one of `TARGET_PROFILES` as CII, when
  it passes the XML Schema and the official rules; otherwise it raises `InvoiceWriteError`, a
  refusal whatever findings it holds (REQ-004).

Beside them, `is_credit_note(invoice.type_code)` says whether an invoice is a credit note, by its
type code (BT-3) and the codes the bundled official rules give a credit note; `skonto_terms`
writes early-payment discounts (`Skonto`) into the payment terms (BT-20) in XRechnung's form, and
`read_skonto` reads them from it (REQ-001). `invoice_to_data(invoice)` turns an `Invoice` into
data that `json.dumps` takes as it is, and `invoice_from_data(data)` turns it back, refusing any
other form, so that an invoice goes to another process or into storage without pickle (REQ-001).

Each finding names the business terms it concerns in `terms`, where they can be told
(REQ-002-PRS-F016).

`haflinger.pdf`, with the extra `pdf`, takes the invoice out of a ZUGFeRD PDF with
`extract_xml(data)` and puts CII of the target profile EN 16931 or EXTENDED into one with
`embed(pdf, xml)`. `InvoiceReadError` refuses input that can't be read, and from `validate` also
says that the rules gave no verdict, as when their worker died. Three of its subclasses let a
caller tell refusals apart: `NoInvoiceError`, a PDF that holds no invoice, such as a scanned paper
invoice, `InputTooLargeError`, input larger than `max_size`, and `TimeLimitError`, a time limit
passed, no verdict on the invoice. The names
in `__all__` here and in `haflinger.pdf` are the API; every other module is internal (ADR-012).
"""

from haflinger._data import invoice_from_data, invoice_to_data
from haflinger._errors import (
    InputTooLargeError,
    InvoiceReadError,
    InvoiceWriteError,
    NoInvoiceError,
    TimeLimitError,
)
from haflinger._findings import Finding, Flag, is_valid
from haflinger._model import (
    AllowanceCharge,
    Attachment,
    Contact,
    CreditTransfer,
    Delivery,
    DeliveryNote,
    DirectDebit,
    Identifier,
    Invoice,
    InvoiceLine,
    ItemAttribute,
    ItemClassification,
    LogisticsCharge,
    Note,
    Party,
    Payee,
    PaymentCard,
    PaymentDiscount,
    PaymentInstructions,
    PaymentTerm,
    Period,
    PrecedingInvoice,
    SupportingDocument,
    Syntax,
    TaxRepresentative,
    Totals,
    VatBreakdown,
    is_credit_note,
)
from haflinger._payment_terms import Skonto, read_skonto, skonto_terms
from haflinger._read import ReadResult, read_invoice
from haflinger._validation import check_german_vat, validate
from haflinger._write import TARGET_PROFILES, write_cii

__all__ = [
    "TARGET_PROFILES",
    "AllowanceCharge",
    "Attachment",
    "Contact",
    "CreditTransfer",
    "Delivery",
    "DeliveryNote",
    "DirectDebit",
    "Finding",
    "Flag",
    "Identifier",
    "InputTooLargeError",
    "Invoice",
    "InvoiceLine",
    "InvoiceReadError",
    "InvoiceWriteError",
    "ItemAttribute",
    "ItemClassification",
    "LogisticsCharge",
    "NoInvoiceError",
    "Note",
    "Party",
    "Payee",
    "PaymentCard",
    "PaymentDiscount",
    "PaymentInstructions",
    "PaymentTerm",
    "Period",
    "PrecedingInvoice",
    "ReadResult",
    "Skonto",
    "SupportingDocument",
    "Syntax",
    "TaxRepresentative",
    "TimeLimitError",
    "Totals",
    "VatBreakdown",
    "check_german_vat",
    "invoice_from_data",
    "invoice_to_data",
    "is_credit_note",
    "is_valid",
    "read_invoice",
    "read_skonto",
    "skonto_terms",
    "validate",
    "write_cii",
]
