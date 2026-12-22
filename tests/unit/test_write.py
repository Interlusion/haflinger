"""Writing CII (REQ-004), on the model of KoSIT case 01.01a written as plain EN 16931."""

import base64
import contextlib
import re
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from haflinger import (
    TARGET_PROFILES,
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
    InvoiceReadError,
    InvoiceWriteError,
    ItemAttribute,
    ItemClassification,
    LogisticsCharge,
    Note,
    Payee,
    PaymentCard,
    PaymentDiscount,
    PaymentInstructions,
    PaymentTerm,
    Period,
    PrecedingInvoice,
    SupportingDocument,
    TaxRepresentative,
    VatBreakdown,
    read_invoice,
    validate,
    write_cii,
)
from haflinger._xsd import check_cii

ROOT = Path(__file__).resolve().parents[2]
CII = ROOT / "tests/data/kosit-testsuite/instances/standard/01.01a-INVOICE_uncefact.xml"
EN16931 = "urn:cen.eu:en16931:2017"
XRECHNUNG = f"{EN16931}#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
EXTENDED = f"{EN16931}#conformant#urn:factur-x.eu:1p0:extended"

INVOICE = replace(read_invoice(CII.read_bytes()).invoice, specification_id=EN16931)
assert INVOICE.totals is not None
assert INVOICE.seller is not None
assert INVOICE.buyer is not None
TOTALS, SELLER, BUYER, LINE = INVOICE.totals, INVOICE.seller, INVOICE.buyer, INVOICE.lines[0]
PDF_ATTACHMENT = Attachment(content=b"%PDF-1.7\n", mime_code="application/pdf", filename="a-1.pdf")
FIRST_LINE = f"invoice line 1 (BT-126 {LINE.id!r}): "


def assert_names_the_line(invoice: Any, refusal: InvoiceWriteError) -> None:
    """A refusal for a term within the first line names that line first (REQ-001-PRS-F005)."""
    within = isinstance(invoice, Invoice) and invoice.lines[:1] != (LINE,)
    assert str(refusal).startswith(FIRST_LINE) == within, refusal


def written(invoice: Any) -> bytes:
    """The written document, handed out or carried by the refusal after writing."""
    try:
        return write_cii(invoice)
    except InvoiceWriteError as error:
        refusal = error
    assert refusal.document is not None, refusal
    return refusal.document


# REQ-004-PRS-F001


# REQ-004-D001
def test_writes_a_valid_invoice() -> None:
    document = write_cii(INVOICE)
    assert document.startswith(b'<?xml version="1.0" encoding="UTF-8"?>\n<rsm:CrossIndustryInvoice')
    document.decode("utf-8")
    assert read_invoice(document).invoice == INVOICE


# REQ-004-D002
def test_refuses_an_invalid_invoice_after_writing() -> None:
    invoice = replace(INVOICE, totals=replace(TOTALS, total_with_vat=Decimal("336.91")))
    with pytest.raises(InvoiceWriteError, match="BR-CO-15") as refusal:
        write_cii(invoice)
    assert "BR-CO-15" in {finding.rule for finding in refusal.value.findings}
    assert refusal.value.document is not None
    assert read_invoice(refusal.value.document).invoice == invoice


# REQ-004-D014, REQ-004-D015, REQ-004-D018, REQ-004-D019, REQ-004-D020, REQ-004-D022, REQ-004-D023,
# REQ-004-D026, REQ-004-D027, REQ-004-D029, REQ-004-D041, REQ-004-D042, REQ-004-D043
# REQ-001-D022
@pytest.mark.parametrize(
    ("invoice", "reason"),
    [
        (replace(INVOICE, totals=replace(TOTALS, total_with_vat=336.9)), "BT-112 is not a finite"),
        (replace(INVOICE, totals=replace(TOTALS, amount_due=Decimal("NaN"))), "BT-115 is not a"),
        (replace(INVOICE, issue_date="2016-04-04"), "BT-2 is not a date"),
        (replace(INVOICE, issue_date=datetime(2016, 4, 4, 12)), "BT-2 is not a date"),
        (replace(INVOICE, seller=replace(SELLER, name=" Example GmbH")), "BT-27 has whitespace"),
        (replace(INVOICE, seller=replace(SELLER, name="")), "BT-27 is empty"),
        (replace(INVOICE, number=123456), "BT-1 is not a str"),
        (
            replace(
                INVOICE, lines=(replace(LINE, item_name="Zeitschrift\x01"), *INVOICE.lines[1:])
            ),
            "BT-153 holds a character XML doesn't allow",
        ),
        (
            replace(INVOICE, totals=replace(TOTALS, vat_total_in_tax_currency=Decimal("22.04"))),
            "BT-111 needs the VAT accounting currency code (BT-6)",
        ),
        (
            replace(INVOICE, lines=(replace(LINE, quantity=None), *INVOICE.lines[1:])),
            "BT-130 needs the invoiced quantity (BT-129)",
        ),
        (
            replace(INVOICE, lines=(replace(LINE, price_discount=Decimal(1)), *INVOICE.lines[1:])),
            "BT-147 needs the item gross price (BT-148)",
        ),
        (
            replace(
                INVOICE,
                lines=(replace(LINE, base_quantity_unit_code="C62"), *INVOICE.lines[1:]),
            ),
            "BT-150 needs the item price base quantity (BT-149)",
        ),
        (replace(INVOICE, vat_point_date="2016-04-01"), "BT-7 is not a date"),
        (replace(INVOICE, vat_breakdown=(), vat_point_date="2016-04-01"), "BT-7 is not a date"),
        (
            replace(INVOICE, vat_point_date_code="29"),
            "BT-8 holds CII's code '29'; the model holds EN 16931's, '35'",
        ),
        (replace(INVOICE, vat_point_date_code=3), "BT-8 is not a str"),
        (
            replace(INVOICE, vat_breakdown=(), vat_point_date=date(2016, 4, 1)),
            "BT-7 needs a VAT breakdown (BG-23), which is missing",
        ),
        (
            replace(INVOICE, vat_breakdown=(), vat_point_date_code="3"),
            "BT-8 needs a VAT breakdown (BG-23), which is missing",
        ),
        (
            replace(
                INVOICE, lines=(replace(LINE, standard_item_id="4000001000005"), *INVOICE.lines[1:])
            ),
            "BT-157 is not an Identifier",
        ),
        (
            replace(INVOICE, lines=(replace(LINE, object_id="O-1"), *INVOICE.lines[1:])),
            "BT-128 is not an Identifier",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(LINE, item_classifications=[ItemClassification(value="49021000")]),
                    *INVOICE.lines[1:],
                ),
            ),
            "BT-158 is not a tuple of ItemClassification",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(LINE, item_attributes=[ItemAttribute(name="Farbe", value="Rot")]),
                    *INVOICE.lines[1:],
                ),
            ),
            "BG-32 is not a tuple of ItemAttribute",
        ),
        (
            replace(
                INVOICE, lines=(replace(LINE, item_attributes=("Farbe: Rot",)), *INVOICE.lines[1:])
            ),
            "BG-32 holds something other than ItemAttribute",
        ),
        (
            replace(
                INVOICE,
                lines=(replace(LINE, item_classifications=("49021000",)), *INVOICE.lines[1:]),
            ),
            "BT-158 holds something other than ItemClassification",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(
                        LINE,
                        item_classifications=(ItemClassification(value="49021000", scheme=1),),  # pyright: ignore[reportArgumentType]
                    ),
                    *INVOICE.lines[1:],
                ),
            ),
            "BT-158-1 is not a str",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(
                        LINE,
                        item_classifications=(
                            ItemClassification(
                                value="49021000", scheme="HS", scheme_version=" 2022"
                            ),
                        ),
                    ),
                    *INVOICE.lines[1:],
                ),
            ),
            "BT-158-2 has whitespace around it",
        ),
        (replace(INVOICE, invoiced_object_id="O-18"), "BT-18 is not an Identifier"),
        (
            replace(INVOICE, supporting_documents=[SupportingDocument(reference="A-1")]),
            "BG-24 is not a tuple of SupportingDocument",
        ),
        (
            replace(
                INVOICE,
                supporting_documents=(SupportingDocument(reference=1),),  # pyright: ignore[reportArgumentType]
            ),
            "BT-122 is not a str",
        ),
        (replace(INVOICE, payee="Example Factoring GmbH"), "BG-10 is not a Payee"),
        (replace(INVOICE, tax_representative="Example"), "BG-11 is not a TaxRepresentative"),
        (
            replace(INVOICE, seller=replace(SELLER, legal_registration_id="HRB 1")),
            "BT-30 is not an Identifier",
        ),
        (replace(INVOICE, notes=[Note(text="a list")]), "BG-1 is not a tuple of Note"),
        (replace(INVOICE, seller="Example GmbH"), "BG-4 is not a Party"),
        (replace(INVOICE, seller=replace(SELLER, contact="Sales")), "BG-6 is not a Contact"),
        (
            replace(INVOICE, seller=replace(SELLER, identifiers=[Identifier(value="A1")])),
            "BT-29 is not a tuple of Identifier",
        ),
        (
            replace(INVOICE, buyer=replace(BUYER, electronic_address="buyer@info.de")),
            "BT-49 is not an Identifier",
        ),
        ("<Invoice/>", "the invoice is not an Invoice"),
        (
            replace(INVOICE, lines=(LINE, "line 2")),
            "BG-25 holds something other than InvoiceLine as its entry 2: 'line 2'",
        ),
    ],
    ids=[
        "float",
        "nan",
        "str-date",
        "datetime",
        "whitespace",
        "empty",
        "int-text",
        "control-character",
        "bt-111-without-bt-6",
        "bt-130-without-bt-129",
        "bt-147-without-bt-148",
        "bt-150-without-bt-149",
        "str-vat-point-date",
        "str-vat-point-date-without-bg-23",
        "ciis-vat-point-date-code",
        "int-vat-point-date-code",
        "bt-7-without-bg-23",
        "bt-8-without-bg-23",
        "str-standard-item-id",
        "str-line-object",
        "list-item-classifications",
        "list-item-attributes",
        "str-item-attribute",
        "str-item-classification",
        "int-classification-scheme",
        "whitespace-classification-version",
        "str-invoiced-object",
        "list-supporting-documents",
        "int-supporting-document-reference",
        "str-payee",
        "str-tax-representative",
        "str-legal-registration",
        "list",
        "str-party",
        "str-contact",
        "list-identifiers",
        "str-electronic-address",
        "not-an-invoice",
        "str-line",
    ],
)
def test_refuses_before_writing(invoice: Any, reason: str) -> None:
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)) as refusal:
        write_cii(invoice)
    assert_names_the_line(invoice, refusal.value)
    assert refusal.value.findings == ()
    assert refusal.value.document is None


# REQ-004-D041, REQ-004-D044
# REQ-001-D023
@pytest.mark.parametrize(
    ("line_id", "named"),
    [("L-2", "invoice line 2 (BT-126 'L-2')"), (None, "invoice line 2 (without BT-126)")],
    ids=["with-bt-126", "without-bt-126"],
)
def test_a_refusal_within_a_line_names_the_line(line_id: str | None, named: str) -> None:
    """REQ-001-PRS-F005: its position among the lines and its BT-126, so that a caller with many
    lines needn't search them all."""
    second = replace(INVOICE.lines[1], id=line_id, quantity=None)
    with pytest.raises(InvoiceWriteError) as refusal:
        write_cii(replace(INVOICE, lines=(INVOICE.lines[0], second)))
    assert str(refusal.value) == (
        f"{named}: BT-130 needs the invoiced quantity (BT-129), which is missing"
    )
    assert refusal.value.document is None


# REQ-004-D028
def test_a_no_break_space_around_a_text_is_written() -> None:
    """Whitespace around a text is XML whitespace, which reading removes; a no-break space is
    kept, as reading keeps it."""
    invoice = replace(
        INVOICE,
        number="\N{NO-BREAK SPACE}123456XX",
        seller=replace(SELLER, name="Example GmbH\N{NO-BREAK SPACE}"),
    )
    assert read_invoice(write_cii(invoice)).invoice == invoice


# REQ-004-PRS-F002


# REQ-004-D047, REQ-004-D048
def test_target_profiles_are_those_written() -> None:
    assert TARGET_PROFILES == (EN16931, XRECHNUNG, EXTENDED)
    for profile in TARGET_PROFILES:
        invoice = replace(INVOICE, specification_id=profile)
        assert read_invoice(write_cii(invoice)).invoice == invoice


# REQ-004-D049, REQ-004-D050, REQ-004-D051, REQ-004-D052
# REQ-002-D072
@pytest.mark.parametrize(
    "specification_id",
    [
        f"{EN16931}#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0",
        "urn:factur-x.eu:1p0:minimum",
        f"{EN16931}:compliant:factur-x.eu:1p0:basic",
        f"{EN16931}:compliant:factur-x.eu:1p0:extended",
        "urn:cen.eu:en16931:2026",
        None,
    ],
)
def test_refuses_other_target_profiles(specification_id: str | None) -> None:
    with pytest.raises(InvoiceWriteError, match=r"BT-24 .* is no target profile") as refusal:
        write_cii(replace(INVOICE, specification_id=specification_id))
    assert refusal.value.document is None


# REQ-004-D099
def test_writes_xrechnung_with_its_rules() -> None:
    """KoSIT case 01.01a, whose terms the model holds, passes KoSIT's XRechnung rules; without
    its payment instructions it fails BR-DE-1."""
    invoice = replace(INVOICE, specification_id=XRECHNUNG)
    assert read_invoice(write_cii(invoice)).invoice == invoice
    with pytest.raises(InvoiceWriteError, match="BR-DE-1") as refusal:
        write_cii(replace(invoice, payment_instructions=None))
    assert refusal.value.document is not None


# REQ-004-PRS-F003


# REQ-004-D054
# REQ-001-D017
def test_numbers_keep_their_digits() -> None:
    line = replace(LINE, quantity=Decimal("1.000"), vat_rate=Decimal("7.00"))
    invoice = replace(INVOICE, lines=(line, *INVOICE.lines[1:]))
    document = written(invoice)
    assert b'<ram:BilledQuantity unitCode="XPP">1.000</ram:BilledQuantity>' in document
    back = read_invoice(document).invoice.lines[0]
    assert (str(back.quantity), str(back.vat_rate)) == ("1.000", "7.00")


# REQ-004-D055
def test_an_exponent_is_written_plain() -> None:
    line = replace(LINE, quantity=Decimal("1E+2"))
    document = written(replace(INVOICE, lines=(line, *INVOICE.lines[1:])))
    assert b'<ram:BilledQuantity unitCode="XPP">100</ram:BilledQuantity>' in document


# REQ-004-D056
def test_the_elements_the_xml_schema_requires_are_written_even_when_empty() -> None:
    document = written(Invoice(specification_id=EN16931, lines=(InvoiceLine(),)))
    for element in (
        b"AssociatedDocumentLineDocument",
        b"SpecifiedLineTradeSettlement",
        b"ApplicableHeaderTradeAgreement",
        b"ApplicableHeaderTradeDelivery",
        b"ApplicableHeaderTradeSettlement",
    ):
        assert b"<ram:" + element + b" />" in document


# REQ-004-D053
def test_missing_terms_are_left_out() -> None:
    invoice = replace(
        INVOICE,
        buyer_reference=None,
        business_process=None,
        notes=(),
        seller=replace(
            SELLER,
            trading_name=None,
            legal_registration_id=None,
            electronic_address=None,
            address_line_1=None,
            city=None,
            post_code=None,
            contact=None,
        ),
        buyer=replace(BUYER, identifiers=(), electronic_address=None, address_line_1=None),
        lines=tuple(
            replace(
                line,
                note=None,
                purchase_order_line_reference=None,
                period=None,
                item_description=None,
                seller_item_id=None,
                item_classifications=(),
            )
            for line in INVOICE.lines
        ),
    )
    document = written(invoice)
    for tag in (
        b"ram:BuyerReference",
        b"ram:DefinedTradeContact",
        b"ram:URIUniversalCommunication",
        b"ram:LineOne",
        b"ram:CityName>[Seller",
        b"ram:ID>[Buyer",
        b"ram:BusinessProcessSpecifiedDocumentContextParameter",
        b"ram:IncludedNote",
        b"ram:BillingSpecifiedPeriod",
        b"ram:TaxCurrencyCode",
        b"ram:SpecifiedLegalOrganization",
        b"ram:SellerAssignedID",
        b"ram:GrossPriceProductTradePrice",
        b"ram:BasisQuantity",
        b"ram:BuyerOrderReferencedDocument",
        b"ram:AdditionalReferencedDocument",
        b"ram:SpecifiedProcuringProject",
        b"ram:DespatchAdviceReferencedDocument",
        b"ram:ReceivableSpecifiedTradeAccountingAccount",
        b"ram:DesignatedProductClassification",
        b"ram:OriginTradeCountry",
        b"ram:ApplicableProductCharacteristic",
    ):
        assert tag not in document
    assert b"<ram:ApplicableHeaderTradeDelivery />" in document
    assert read_invoice(document).invoice == invoice


def test_a_carriage_return_reads_back() -> None:
    invoice = replace(INVOICE, notes=(Note(text="first\r\nsecond"),))
    assert read_invoice(written(invoice)).invoice == invoice


def test_dates_before_1000() -> None:
    invoice = replace(INVOICE, issue_date=date(999, 1, 2))
    assert b">09990102</udt:DateTimeString>" in written(invoice)


# REQ-004-PRS-F004


# REQ-004-D094
def test_a_schema_violation_is_hafl_xsd() -> None:
    """ExchangedDocument needs its ID (BT-1), in both XML Schemas of the EN 16931 profile."""
    with pytest.raises(InvoiceWriteError) as refusal:
        write_cii(replace(INVOICE, number=None))
    findings = [f for f in refusal.value.findings if f.rule == "HAFL-XSD"]
    assert [f.text.split(":")[0] for f in findings] == [
        "CII D16B XML Schema",
        "Factur-X EN 16931 XML Schema",
    ]
    assert all(f.flag == "fatal" and "ID" in f.text for f in findings)


# REQ-004-D094
def test_the_schema_check_reports_each_violation() -> None:
    document = write_cii(INVOICE).replace(b"<ram:TypeCode>380</ram:TypeCode>", b"<ram:Unknown/>")
    findings = check_cii(document)
    assert [finding.rule for finding in findings] == ["HAFL-XSD"]
    assert findings[0].location.startswith("/")


def test_a_huge_text_is_written() -> None:
    """A text over libxml2's default limit of 10 MB passes the schema check (`huge_tree`)."""
    document = write_cii(replace(INVOICE, notes=(Note(text="A" * 11_000_000),)))
    assert b"A" * 11_000_000 in document


# REQ-004-D012
@pytest.mark.parametrize("reason", ["the input is larger than max_size", "the rules' worker died"])
def test_a_document_validation_refuses_is_refused_after_writing(
    monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    """Validation's own refusals, such as the size limit or a worker that dies, become
    InvoiceWriteError with the document."""

    def refuse(data: bytes, *also: str, timeout: float | None = None) -> list[object]:
        raise InvoiceReadError(reason)

    monkeypatch.setattr("haflinger._write.check_rules", refuse)
    with pytest.raises(InvoiceWriteError, match=reason) as refusal:
        write_cii(INVOICE)
    assert refusal.value.document is not None
    assert refusal.value.findings == ()


# REQ-004-D057
def test_bt_111_in_the_invoice_currency_reads_back() -> None:
    invoice = replace(
        INVOICE,
        tax_currency_code="EUR",
        totals=replace(TOTALS, vat_total_in_tax_currency=TOTALS.vat_total),
    )
    assert read_invoice(written(invoice)).invoice == invoice


# REQ-004-PRS-F004: Factur-X's XML Schema of the EN 16931 profile


# REQ-004-D095
def test_en16931_is_checked_against_factur_xs_schema_too() -> None:
    """ExchangedDocument may hold a name in CII D16B, not in Factur-X's EN 16931 profile."""
    document = write_cii(INVOICE).replace(
        b"<ram:ID>123456XX</ram:ID>", b"<ram:ID>123456XX</ram:ID><ram:Name>Rechnung</ram:Name>", 1
    )
    assert check_cii(document) == []
    findings = check_cii(document, factur_x_en16931=True)
    assert [finding.rule for finding in findings] == ["HAFL-XSD"]
    assert findings[0].text.startswith("Factur-X EN 16931 XML Schema: ")


# REQ-004-D095
def test_xrechnung_isnt_checked_against_factur_xs_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[bool] = []

    def check(document: bytes, *, factur_x_en16931: bool = False) -> list[object]:
        calls.append(factur_x_en16931)
        return []

    monkeypatch.setattr("haflinger._xsd.check_cii", check)
    with contextlib.suppress(InvoiceWriteError):
        write_cii(replace(INVOICE, specification_id=XRECHNUNG))
    with contextlib.suppress(InvoiceWriteError):
        write_cii(INVOICE)
    assert calls == [False, True]


# The second review of 2026-11-01


# REQ-004-D025, REQ-004-D031
@pytest.mark.parametrize(
    ("invoice", "reason"),
    [
        (replace(INVOICE, notes=(Note(),)), "BG-1 holds a note with neither subject code nor text"),
        (
            replace(INVOICE, totals=replace(TOTALS, amount_due=Decimal("1E+999999999"))),
            "BT-115 has more than 1,000 digits",
        ),
        (
            replace(INVOICE, totals=replace(TOTALS, amount_due=Decimal("1" * 1001))),
            "BT-115 has more than 1,000 digits",
        ),
        (
            replace(INVOICE, totals=replace(TOTALS, amount_due=Decimal("0." + "1" * 1000))),
            "BT-115 has more than 1,000 digits",
        ),
        (
            replace(INVOICE, totals=replace(TOTALS, amount_due=Decimal("0E-1000"))),
            "BT-115 has more than 1,000 digits",
        ),
    ],
    ids=["empty-note", "huge-exponent", "long-number", "below-one", "zero-with-1000-places"],
)
def test_refuses_what_cant_be_written_sensibly(invoice: Any, reason: str) -> None:
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)) as refusal:
        write_cii(invoice)
    assert_names_the_line(invoice, refusal.value)
    assert refusal.value.document is None


# REQ-004-PRS-F001: parties


# REQ-004-D022, REQ-004-D026, REQ-004-D032, REQ-004-D033, REQ-004-D034, REQ-004-D035, REQ-004-D036,
# REQ-004-D037, REQ-004-D038, REQ-004-D039, REQ-004-D040
@pytest.mark.parametrize(
    ("invoice", "reason"),
    [
        (
            replace(INVOICE, seller=replace(SELLER, contact=Contact())),
            "BG-6 holds a contact without any term",
        ),
        (
            replace(INVOICE, buyer=replace(BUYER, contact=Contact())),
            "BG-9 holds a contact without any term",
        ),
        (
            replace(INVOICE, seller=replace(SELLER, identifiers=(Identifier(scheme="0088"),))),
            "BG-4 holds an identifier without its value (BT-29)",
        ),
        (
            replace(INVOICE, buyer=replace(BUYER, electronic_address=Identifier(scheme="EM"))),
            "BG-7 holds an electronic address without its value (BT-49)",
        ),
        (
            replace(INVOICE, seller=replace(SELLER, electronic_address=Identifier(value="a@b.de"))),
            "BG-4 holds an electronic address without its scheme (BT-34-1)",
        ),
        (
            replace(INVOICE, payment_instructions=PaymentInstructions()),
            "BG-16 holds payment instructions without any term",
        ),
        (
            replace(
                INVOICE,
                payment_instructions=PaymentInstructions(
                    means_code="58", credit_transfers=(CreditTransfer(),)
                ),
            ),
            "BG-17 holds a credit transfer without any term",
        ),
        (
            replace(
                INVOICE,
                payment_instructions=PaymentInstructions(
                    means_code="42", credit_transfers=(CreditTransfer(provider_id="EXMPDEFFXXX"),)
                ),
            ),
            "BG-17 holds a credit transfer whose provider (BT-86) has no account (BT-84, BT-85)",
        ),
        (
            replace(
                INVOICE,
                payment_instructions=PaymentInstructions(
                    means_code="48", card=PaymentCard(holder_name="Max Muster")
                ),
            ),
            "BG-18 holds a card without its account number (BT-87)",
        ),
        (
            replace(
                INVOICE,
                payment_instructions=PaymentInstructions(
                    means_code="59", direct_debit=DirectDebit()
                ),
            ),
            "BG-19 holds a direct debit without any term",
        ),
        (
            replace(INVOICE, payment_instructions="58"),
            "BG-16 is not a PaymentInstructions",
        ),
        (
            replace(
                INVOICE,
                payment_instructions=PaymentInstructions(
                    means_code="58",
                    credit_transfers=[CreditTransfer(account_id="DE1")],  # pyright: ignore[reportArgumentType]
                ),
            ),
            "BG-17 is not a tuple of CreditTransfer",
        ),
        (
            replace(
                INVOICE,
                preceding_invoices=(PrecedingInvoice(number="R-0"), PrecedingInvoice(number="R-1")),
            ),
            "BG-3 holds more preceding invoices than CII D16B can, which is one",
        ),
        (
            replace(INVOICE, preceding_invoices=(PrecedingInvoice(),)),
            "BG-3 holds a preceding invoice without any term",
        ),
        (
            replace(INVOICE, delivery=Delivery()),
            "BG-13 holds delivery information without any term",
        ),
        (replace(INVOICE, invoicing_period=Period()), "BG-14 holds a period without any term"),
        (
            replace(INVOICE, lines=(replace(LINE, period=Period()), *INVOICE.lines[1:])),
            "BG-26 holds a period without any term",
        ),
        (
            replace(INVOICE, allowances=(AllowanceCharge(),)),
            "BG-20 holds an allowance without any term",
        ),
        (replace(INVOICE, charges=(AllowanceCharge(),)), "BG-21 holds a charge without any term"),
        (
            replace(
                INVOICE, lines=(replace(LINE, allowances=(AllowanceCharge(),)), *INVOICE.lines[1:])
            ),
            "BG-27 holds a line allowance without any term",
        ),
        (
            replace(
                INVOICE, lines=(replace(LINE, charges=(AllowanceCharge(),)), *INVOICE.lines[1:])
            ),
            "BG-28 holds a line charge without any term",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(LINE, allowances=[AllowanceCharge(amount=Decimal(1))]),
                    *INVOICE.lines[1:],
                ),
            ),
            "BG-27 is not a tuple of AllowanceCharge",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(
                        LINE,
                        charges=(AllowanceCharge(amount=Decimal(1), vat_category_code="S"),),
                    ),
                    *INVOICE.lines[1:],
                ),
            ),
            "BG-28 holds a VAT category code or rate, which a line charge hasn't",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(
                        LINE, allowances=(AllowanceCharge(amount=Decimal(1), vat_rate=Decimal(7)),)
                    ),
                    *INVOICE.lines[1:],
                ),
            ),
            "BG-27 holds a VAT category code or rate, which a line allowance hasn't",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(
                        LINE,
                        allowances=(
                            AllowanceCharge(amount=Decimal(1), reason=" x", vat_category_code="S"),
                        ),
                    ),
                    *INVOICE.lines[1:],
                ),
            ),
            "BG-27 holds a VAT category code or rate, which a line allowance hasn't",
        ),
        (
            replace(INVOICE, allowances=[AllowanceCharge(amount=Decimal(1))]),
            "BG-20 is not a tuple of AllowanceCharge",
        ),
        (
            replace(INVOICE, delivery=Delivery(city="")),
            "BT-77 is empty; a missing term is None",
        ),
        (replace(INVOICE, delivery="Lager"), "BG-13 is not a Delivery"),
        (replace(INVOICE, invoicing_period="March"), "BG-14 is not a Period"),
        (
            replace(INVOICE, lines=(replace(LINE, period="2016"), *INVOICE.lines[1:])),
            "BG-26 is not a Period",
        ),
        (
            replace(INVOICE, preceding_invoices=[PrecedingInvoice(number="R-0")]),
            "BG-3 is not a tuple of PrecedingInvoice",
        ),
        (
            replace(INVOICE, buyer=replace(BUYER, tax_registration_id="201/113/40209")),
            "BT-32 is the seller's alone; the buyer (BG-7) has none",
        ),
        (
            replace(
                INVOICE,
                buyer=replace(BUYER, identifiers=(Identifier(value="A1"), Identifier(value="B2"))),
            ),
            "BG-7 holds more than one identifier (BT-46)",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(LINE, standard_item_id=Identifier(scheme="0160")),
                    *INVOICE.lines[1:],
                ),
            ),
            "BG-31 holds a standard identifier without its value (BT-157)",
        ),
        (
            replace(
                INVOICE,
                lines=(replace(LINE, object_id=Identifier(scheme="ABZ")), *INVOICE.lines[1:]),
            ),
            "BG-25 holds an object identifier without its value (BT-128)",
        ),
        (
            replace(
                INVOICE,
                lines=(
                    replace(LINE, item_classifications=(ItemClassification(scheme="HS"),)),
                    *INVOICE.lines[1:],
                ),
            ),
            "BG-31 holds an item classification without its value (BT-158)",
        ),
        (
            replace(
                INVOICE,
                lines=(replace(LINE, item_attributes=(ItemAttribute(),)), *INVOICE.lines[1:]),
            ),
            "BG-32 holds an item attribute without any term",
        ),
        (
            replace(INVOICE, specification_id=EXTENDED, logistics_charges=(LogisticsCharge(),)),
            "BG-X-42 holds a logistics service charge without any term",
        ),
        (
            replace(
                INVOICE,
                specification_id=EXTENDED,
                lines=(replace(LINE, delivery_note=DeliveryNote()), *INVOICE.lines[1:]),
            ),
            "BG-X-83 holds a delivery note without any term",
        ),
        (
            replace(INVOICE, invoiced_object_id=Identifier(scheme="ABZ")),
            "the invoice holds an invoiced object identifier without its value (BT-18)",
        ),
        (replace(INVOICE, payee=Payee()), "BG-10 holds a payee without any term"),
        (
            replace(INVOICE, supporting_documents=(SupportingDocument(),)),
            "BG-24 holds a supporting document without any term",
        ),
        (
            replace(INVOICE, tax_representative=TaxRepresentative()),
            "BG-11 holds a tax representative without any term",
        ),
        (
            replace(INVOICE, buyer=replace(BUYER, additional_legal_information="GmbH")),
            "BT-33 is the seller's alone; the buyer (BG-7) has none",
        ),
        (
            replace(INVOICE, buyer=replace(BUYER, additional_legal_information="")),
            "BT-33 is the seller's alone; the buyer (BG-7) has none",
        ),
        (
            replace(
                INVOICE, seller=replace(SELLER, legal_registration_id=Identifier(scheme="0002"))
            ),
            "BG-4 holds a legal registration identifier without its value (BT-30)",
        ),
        (
            replace(INVOICE, payee=Payee(name="Example", identifier=Identifier(scheme="0088"))),
            "BG-10 holds an identifier without its value (BT-60)",
        ),
    ],
    ids=[
        "empty-seller-contact",
        "empty-buyer-contact",
        "identifier-without-value",
        "electronic-address-without-value",
        "electronic-address-without-scheme",
        "empty-instructions",
        "empty-credit-transfer",
        "provider-without-account",
        "card-without-number",
        "empty-direct-debit",
        "str-instructions",
        "list-credit-transfers",
        "two-preceding-invoices",
        "empty-preceding-invoice",
        "empty-delivery",
        "empty-period",
        "empty-line-period",
        "empty-allowance",
        "empty-charge",
        "empty-line-allowance",
        "empty-line-charge",
        "list-line-allowances",
        "line-charge-with-vat-category",
        "line-allowance-with-vat-rate",
        "line-allowance-with-vat-category-before-its-other-terms",
        "list-allowances",
        "empty-city",
        "str-delivery",
        "str-period",
        "str-line-period",
        "list-preceding-invoices",
        "buyer-tax-registration",
        "two-buyer-identifiers",
        "standard-item-id-without-value",
        "line-object-without-value",
        "item-classification-without-value",
        "empty-item-attribute",
        "empty-logistics-charge",
        "empty-delivery-note",
        "invoiced-object-without-value",
        "empty-payee",
        "empty-supporting-document",
        "empty-tax-representative",
        "buyer-bt-33",
        "empty-buyer-bt-33",
        "legal-registration-without-value",
        "payee-identifier-without-value",
    ],
)
def test_refuses_parties_that_cant_be_written(invoice: Any, reason: str) -> None:
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)) as refusal:
        write_cii(invoice)
    assert_names_the_line(invoice, refusal.value)
    assert refusal.value.document is None


# REQ-004-PRS-F009: parties


# REQ-004-D065
def test_writes_the_parties_terms_and_reads_them_back() -> None:
    seller = replace(
        SELLER,
        identifiers=(
            Identifier(value="A1"),
            Identifier(value="4000001000005", scheme="0088"),
        ),
        tax_registration_id="201/113/40209",
        address_line_2="Hinterhaus",
        address_line_3="3. OG",
        country_subdivision="Berlin",
    )
    buyer = replace(BUYER, contact=Contact(point="Einkauf", email="buyer@info.de"))
    document = written(replace(INVOICE, seller=seller, buyer=buyer))
    assert (
        b"<ram:SellerTradeParty><ram:ID>A1</ram:ID>"
        b'<ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>' in document
    )
    vat_id, after = b'<ram:ID schemeID="VA">', b"</ram:SpecifiedTaxRegistration>"
    registrations = document.partition(vat_id)[2].partition(after)[2]
    assert registrations.startswith(
        b'<ram:SpecifiedTaxRegistration><ram:ID schemeID="FC">201/113/40209</ram:ID>'
    )
    assert b"<ram:PersonName>Einkauf</ram:PersonName>" in document
    assert (
        b"<ram:LineOne>[Seller address line 1]</ram:LineOne><ram:LineTwo>Hinterhaus</ram:LineTwo>"
        b"<ram:LineThree>3. OG</ram:LineThree><ram:CityName>[Seller city]</ram:CityName>"
        b"<ram:CountryID>DE</ram:CountryID>"
        b"<ram:CountrySubDivisionName>Berlin</ram:CountrySubDivisionName>" in document
    )
    back = read_invoice(document).invoice
    assert back.seller == seller
    assert back.buyer == buyer


# REQ-004-D074
def test_writes_payment_terms_and_instructions_and_reads_them_back() -> None:
    instructions = PaymentInstructions(
        means_code="58",
        means_text="SEPA credit transfer",
        remittance_information="R-1",
        credit_transfers=(
            CreditTransfer(
                account_id="DE16000000002345678901",
                account_name="Example GmbH",
                provider_id="EXMPDEFFXXX",
            ),
            CreditTransfer(account_id="12345678"),
        ),
        card=PaymentCard(account_number="1234", holder_name="Max Muster"),
        direct_debit=DirectDebit(
            mandate_reference="M-1",
            creditor_id="DE98ZZZ09999999999",
            debited_account_id="DE79000000001234567890",
        ),
    )
    invoice = replace(INVOICE, payment_terms="30 days", payment_instructions=instructions)
    document = written(invoice)
    for expected in (
        b"<ram:CreditorReferenceID>DE98ZZZ09999999999</ram:CreditorReferenceID>"
        b"<ram:PaymentReference>R-1</ram:PaymentReference>",
        b"<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>58</ram:TypeCode>"
        b"<ram:Information>SEPA credit transfer</ram:Information>"
        b"<ram:ApplicableTradeSettlementFinancialCard><ram:ID>1234</ram:ID>"
        b"<ram:CardholderName>Max Muster</ram:CardholderName>"
        b"</ram:ApplicableTradeSettlementFinancialCard>"
        b"<ram:PayerPartyDebtorFinancialAccount><ram:IBANID>DE79000000001234567890</ram:IBANID>"
        b"</ram:PayerPartyDebtorFinancialAccount>"
        b"<ram:PayeePartyCreditorFinancialAccount><ram:IBANID>DE16000000002345678901</ram:IBANID>"
        b"<ram:AccountName>Example GmbH</ram:AccountName></ram:PayeePartyCreditorFinancialAccount>"
        b"<ram:PayeeSpecifiedCreditorFinancialInstitution><ram:BICID>EXMPDEFFXXX</ram:BICID>"
        b"</ram:PayeeSpecifiedCreditorFinancialInstitution>"
        b"</ram:SpecifiedTradeSettlementPaymentMeans>",
        b"<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>58</ram:TypeCode>"
        b"<ram:Information>SEPA credit transfer</ram:Information>"
        b"<ram:PayeePartyCreditorFinancialAccount><ram:ProprietaryID>12345678</ram:ProprietaryID>"
        b"</ram:PayeePartyCreditorFinancialAccount></ram:SpecifiedTradeSettlementPaymentMeans>",
        b"<ram:SpecifiedTradePaymentTerms><ram:Description>30 days</ram:Description>"
        b"<ram:DirectDebitMandateID>M-1</ram:DirectDebitMandateID>"
        b"</ram:SpecifiedTradePaymentTerms>",
    ):
        assert expected in document
    assert read_invoice(document).invoice == invoice


# REQ-004-D076, REQ-004-D077
def test_xrechnungs_discount_terms_end_with_a_line_feed() -> None:
    """KoSIT case 01.10a's discount terms, whose line feed at the end reading removes; a line
    starting with `#`, after spaces too, ends them, and a `#…#` run alone doesn't."""
    for terms, line_feed in (
        ("#SKONTO#TAGE=7#PROZENT=2.00#\n#SKONTO#TAGE=14#PROZENT=1.00#", "\n"),
        ("#SKONTO#TAGE=7#PROZENT=2.00#\nZahlbar netto gemaess #AGB#", "\n"),
        ("#SKONTO#TAGE=7#PROZENT=2.00#\nZahlbar netto", ""),
        ("Zahlbar sofort\n#SKONTO#TAGE=14#PROZENT=2.00#", "\n"),
        ("Zahlbar sofort\n  #SKONTO#TAGE=14#PROZENT=2.00#", "\n"),
        ("Zahlbar netto gemaess #AGB#", ""),
    ):
        invoice = replace(INVOICE, specification_id=XRECHNUNG, payment_terms=terms)
        document = write_cii(invoice)
        assert f"<ram:Description>{terms}{line_feed}</ram:Description>".encode() in document
        assert read_invoice(document).invoice == invoice


# REQ-004-D073
def test_writes_preceding_invoice_delivery_and_period_and_reads_them_back() -> None:
    invoice = replace(
        INVOICE,
        preceding_invoices=(PrecedingInvoice(number="R-0", issue_date=date(2016, 3, 1)),),
        delivery=Delivery(
            party_name="Example Lager",
            location=Identifier(value="4000001000005", scheme="0088"),
            date=date(2016, 4, 1),
            address_line_1="Lagerstr. 1",
            city="Example City",
            post_code="12345",
            country_code="DE",
        ),
        invoicing_period=Period(start=date(2016, 3, 1), end=date(2016, 3, 31)),
    )
    document = written(invoice)
    for expected in (
        b"<ram:ApplicableHeaderTradeDelivery><ram:ShipToTradeParty>"
        b'<ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>'
        b"<ram:Name>Example Lager</ram:Name><ram:PostalTradeAddress>"
        b"<ram:PostcodeCode>12345</ram:PostcodeCode><ram:LineOne>Lagerstr. 1</ram:LineOne>"
        b"<ram:CityName>Example City</ram:CityName><ram:CountryID>DE</ram:CountryID>"
        b"</ram:PostalTradeAddress></ram:ShipToTradeParty><ram:ActualDeliverySupplyChainEvent>"
        b'<ram:OccurrenceDateTime><udt:DateTimeString format="102">20160401</udt:DateTimeString>'
        b"</ram:OccurrenceDateTime></ram:ActualDeliverySupplyChainEvent>"
        b"</ram:ApplicableHeaderTradeDelivery>",
        b'<ram:BillingSpecifiedPeriod><ram:StartDateTime><udt:DateTimeString format="102">'
        b"20160301</udt:DateTimeString></ram:StartDateTime><ram:EndDateTime>"
        b'<udt:DateTimeString format="102">20160331</udt:DateTimeString></ram:EndDateTime>'
        b"</ram:BillingSpecifiedPeriod>",
        b"</ram:SpecifiedTradeSettlementHeaderMonetarySummation><ram:InvoiceReferencedDocument>"
        b"<ram:IssuerAssignedID>R-0</ram:IssuerAssignedID><ram:FormattedIssueDateTime>"
        b'<qdt:DateTimeString format="102">20160301</qdt:DateTimeString>'
        b"</ram:FormattedIssueDateTime></ram:InvoiceReferencedDocument>",
    ):
        assert expected in document
    assert read_invoice(document).invoice == invoice


# REQ-004-D003, REQ-004-D004, REQ-004-D005, REQ-004-D007, REQ-004-D008, REQ-004-D009, REQ-004-D010,
# REQ-004-D011, REQ-004-D071, REQ-004-D075
@pytest.mark.parametrize(
    ("invoice", "rule"),
    [
        (
            replace(
                INVOICE,
                payment_instructions=PaymentInstructions(means_text="SEPA"),
                specification_id=XRECHNUNG,
            ),
            "BR-49",
        ),
        (replace(INVOICE, payment_instructions=PaymentInstructions(means_text="SEPA")), "HAFL-XSD"),
        (
            replace(
                INVOICE,
                payment_instructions=PaymentInstructions(
                    means_code="58", credit_transfers=(CreditTransfer(account_name="Example"),)
                ),
            ),
            "BR-50",
        ),
        (
            replace(INVOICE, preceding_invoices=(PrecedingInvoice(issue_date=date(2016, 3, 1)),)),
            "BR-55",
        ),
        (
            replace(
                INVOICE,
                allowances=(AllowanceCharge(amount=Decimal(0), reason="Rabatt"),),
                totals=replace(TOTALS, allowance_total=Decimal(0)),
                specification_id=XRECHNUNG,
            ),
            "BR-32",
        ),
        (
            replace(
                INVOICE,
                allowances=(AllowanceCharge(amount=Decimal(0), reason="Rabatt"),),
                totals=replace(TOTALS, allowance_total=Decimal(0)),
            ),
            "BR-32",
        ),
        (
            replace(
                INVOICE,
                allowances=(
                    AllowanceCharge(amount=Decimal(0), vat_rate=Decimal(7), reason="Rabatt"),
                ),
                totals=replace(TOTALS, allowance_total=Decimal(0)),
                specification_id=XRECHNUNG,
            ),
            "BR-32",
        ),
        (
            replace(
                INVOICE,
                allowances=(
                    AllowanceCharge(amount=Decimal(0), vat_rate=Decimal(7), reason="Rabatt"),
                ),
                totals=replace(TOTALS, allowance_total=Decimal(0)),
            ),
            "HAFL-XSD",
        ),
        (
            replace(
                INVOICE,
                charges=(AllowanceCharge(amount=Decimal(0), reason="Fracht"),),
                totals=replace(TOTALS, charge_total=Decimal(0)),
            ),
            "BR-37",
        ),
        (
            replace(INVOICE, delivery=Delivery(city="Example City"), specification_id=XRECHNUNG),
            "BR-57",
        ),
        (replace(INVOICE, delivery=Delivery(city="Example City")), "HAFL-XSD"),
        (
            replace(
                INVOICE, supporting_documents=(SupportingDocument(description="Stundenzettel"),)
            ),
            "BR-52",
        ),
        (
            replace(INVOICE, supporting_documents=(SupportingDocument(attachment=PDF_ATTACHMENT),)),
            "BR-52",
        ),
    ],
    ids=[
        "instructions-without-means-code",
        "instructions-without-means-code-factur-x",
        "credit-transfer-without-account",
        "preceding-invoice-without-number",
        "allowance-without-vat-category",
        "allowance-without-vat-category-factur-x",
        "allowance-with-a-rate-alone",
        "allowance-with-a-rate-alone-factur-x",
        "charge-without-vat-category",
        "deliver-to-address-without-country",
        "deliver-to-address-without-country-factur-x",
        "supporting-document-without-reference",
        "supporting-document-with-an-attachment-alone",
    ],
)
def test_the_official_artefacts_refuse_a_group_without_a_term_it_needs(
    invoice: Invoice, rule: str
) -> None:
    """Written, since CII D16B can hold the rest, and refused after writing: payment
    instructions without their means code (BT-81) by BR-49, a credit transfer without its
    account (BT-84) by BR-50, a preceding invoice without its number (BT-25) by BR-55, an
    allowance without its VAT category code (BT-95) by BR-32, a deliver to address without its
    country code (BT-80) by BR-57, a supporting document without its reference (BT-122), also
    one holding only an attachment, by BR-52; for EN 16931, Factur-X's XML Schema requires BT-81
    and BT-80, and BT-95 beside a rate (REQ-004-PRS-F001, REQ-004-PRS-F008)."""
    with pytest.raises(InvoiceWriteError, match=rule) as refusal:
        write_cii(invoice)
    assert rule in {finding.rule for finding in refusal.value.findings}
    assert refusal.value.document is not None
    assert read_invoice(refusal.value.document).invoice == invoice


ALLOWANCES_AND_CHARGES = replace(
    INVOICE,
    allowances=(
        AllowanceCharge(
            amount=Decimal("10.00"),
            base_amount=Decimal("200.00"),
            percentage=Decimal(5),
            vat_category_code="S",
            vat_rate=Decimal(7),
            reason="Rabatt",
            reason_code="95",
        ),
        AllowanceCharge(
            amount=Decimal("1.00"), vat_category_code="S", vat_rate=Decimal(7), reason="Skonto"
        ),
    ),
    charges=(
        AllowanceCharge(
            amount=Decimal("4.50"),
            base_amount=Decimal("300.00"),
            percentage=Decimal("1.5"),
            vat_category_code="S",
            vat_rate=Decimal(7),
            reason="Fracht",
            reason_code="FC",
        ),
    ),
    totals=replace(
        TOTALS,
        allowance_total=Decimal("11.00"),
        charge_total=Decimal("4.50"),
        total_without_vat=Decimal("308.36"),
        vat_total=Decimal("21.59"),
        total_with_vat=Decimal("329.95"),
        amount_due=Decimal("329.95"),
    ),
    vat_breakdown=(
        replace(
            INVOICE.vat_breakdown[0], taxable_amount=Decimal("308.36"), tax_amount=Decimal("21.59")
        ),
    ),
)


# REQ-004-D064
@pytest.mark.parametrize("specification_id", [EN16931, XRECHNUNG])
def test_writes_allowances_and_charges_and_reads_them_back(specification_id: str) -> None:
    """Handed out: the totals and the VAT breakdown add up with them (BR-CO-11, BR-CO-12,
    BR-S-08)."""
    invoice = replace(ALLOWANCES_AND_CHARGES, specification_id=specification_id)
    document = write_cii(invoice)
    assert (
        b"<ram:SpecifiedTradeAllowanceCharge><ram:ChargeIndicator><udt:Indicator>false"
        b"</udt:Indicator></ram:ChargeIndicator><ram:CalculationPercent>5</ram:CalculationPercent>"
        b"<ram:BasisAmount>200.00</ram:BasisAmount><ram:ActualAmount>10.00</ram:ActualAmount>"
        b"<ram:ReasonCode>95</ram:ReasonCode><ram:Reason>Rabatt</ram:Reason><ram:CategoryTradeTax>"
        b"<ram:TypeCode>VAT</ram:TypeCode><ram:CategoryCode>S</ram:CategoryCode>"
        b"<ram:RateApplicablePercent>7</ram:RateApplicablePercent></ram:CategoryTradeTax>"
        b"</ram:SpecifiedTradeAllowanceCharge>" in document
    )
    assert (
        b"<udt:Indicator>true</udt:Indicator></ram:ChargeIndicator>"
        b"<ram:CalculationPercent>1.5</ram:CalculationPercent>"
        b"<ram:BasisAmount>300.00</ram:BasisAmount><ram:ActualAmount>4.50</ram:ActualAmount>"
        in document
    )
    assert document.index(b"<udt:Indicator>false") < document.index(b"<udt:Indicator>true")
    assert read_invoice(document).invoice == invoice


# REQ-004-PRS-F009: the payee, the tax representative and the parties' remaining terms

PAYEE_AND_REPRESENTATIVE = replace(
    INVOICE,
    seller=replace(
        SELLER,
        legal_registration_id=Identifier(value="[HRA-Eintrag]", scheme="0002"),
        additional_legal_information="Kapitalgesellschaft",
    ),
    payee=Payee(
        name="Example Factoring GmbH",
        identifier=Identifier(value="4000001000005", scheme="0088"),
        legal_registration_id=Identifier(value="HRB 12345", scheme="0002"),
    ),
    tax_representative=TaxRepresentative(
        name="Example Steuervertretung GmbH",
        vat_id="DE123456789",
        address_line_1="Musterstrasse 1",
        address_line_2="Hinterhaus",
        address_line_3="3. OG",
        city="Berlin",
        post_code="10115",
        country_subdivision="Berlin",
        country_code="DE",
    ),
)


# REQ-004-D067
@pytest.mark.parametrize("specification_id", [EN16931, XRECHNUNG])
def test_writes_the_payee_and_tax_representative_and_reads_them_back(
    specification_id: str,
) -> None:
    invoice = replace(PAYEE_AND_REPRESENTATIVE, specification_id=specification_id)
    document = write_cii(invoice)
    assert (
        b"<ram:Name>[Seller name]</ram:Name><ram:Description>Kapitalgesellschaft</ram:Description>"
        b'<ram:SpecifiedLegalOrganization><ram:ID schemeID="0002">[HRA-Eintrag]</ram:ID>'
        in document
    )
    assert (
        b"</ram:BuyerTradeParty><ram:SellerTaxRepresentativeTradeParty>"
        b"<ram:Name>Example Steuervertretung GmbH</ram:Name><ram:PostalTradeAddress>"
        b"<ram:PostcodeCode>10115</ram:PostcodeCode><ram:LineOne>Musterstrasse 1</ram:LineOne>"
        b"<ram:LineTwo>Hinterhaus</ram:LineTwo><ram:LineThree>3. OG</ram:LineThree>"
        b"<ram:CityName>Berlin</ram:CityName><ram:CountryID>DE</ram:CountryID>"
        b"<ram:CountrySubDivisionName>Berlin</ram:CountrySubDivisionName></ram:PostalTradeAddress>"
        b'<ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">DE123456789</ram:ID>'
        b"</ram:SpecifiedTaxRegistration></ram:SellerTaxRepresentativeTradeParty>" in document
    )
    assert (
        b"<ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode><ram:PayeeTradeParty>"
        b'<ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>'
        b"<ram:Name>Example Factoring GmbH</ram:Name><ram:SpecifiedLegalOrganization>"
        b'<ram:ID schemeID="0002">HRB 12345</ram:ID></ram:SpecifiedLegalOrganization>'
        b"</ram:PayeeTradeParty>" in document
    )
    assert read_invoice(document).invoice == invoice


# REQ-004-PRS-F010: the document references

REFERENCES = replace(
    INVOICE,
    project_reference="P-11",
    contract_reference="C-12",
    purchase_order_reference="PO-13",
    sales_order_reference="SO-14",
    receiving_advice_reference="R-15",
    despatch_advice_reference="D-16",
    tender_or_lot_reference="T-17",
    invoiced_object_id=Identifier(value="O-18", scheme="ABZ"),
    buyer_accounting_reference="A-19",
)


# REQ-004-D068
@pytest.mark.parametrize("specification_id", [EN16931, XRECHNUNG])
def test_writes_the_document_references_and_reads_them_back(specification_id: str) -> None:
    """In the XML Schema's order, with the project name it requires; the advice references
    without delivery information."""
    invoice = replace(REFERENCES, specification_id=specification_id)
    document = write_cii(invoice)
    assert (
        b"</ram:BuyerTradeParty><ram:SellerOrderReferencedDocument>"
        b"<ram:IssuerAssignedID>SO-14</ram:IssuerAssignedID></ram:SellerOrderReferencedDocument>"
        b"<ram:BuyerOrderReferencedDocument><ram:IssuerAssignedID>PO-13</ram:IssuerAssignedID>"
        b"</ram:BuyerOrderReferencedDocument><ram:ContractReferencedDocument>"
        b"<ram:IssuerAssignedID>C-12</ram:IssuerAssignedID></ram:ContractReferencedDocument>"
        b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>T-17</ram:IssuerAssignedID>"
        b"<ram:TypeCode>50</ram:TypeCode></ram:AdditionalReferencedDocument>"
        b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>O-18</ram:IssuerAssignedID>"
        b"<ram:TypeCode>130</ram:TypeCode><ram:ReferenceTypeCode>ABZ</ram:ReferenceTypeCode>"
        b"</ram:AdditionalReferencedDocument><ram:SpecifiedProcuringProject><ram:ID>P-11</ram:ID>"
        b"<ram:Name>Project reference</ram:Name></ram:SpecifiedProcuringProject>"
        b"</ram:ApplicableHeaderTradeAgreement>" in document
    )
    assert (
        b"<ram:ApplicableHeaderTradeDelivery><ram:DespatchAdviceReferencedDocument>"
        b"<ram:IssuerAssignedID>D-16</ram:IssuerAssignedID></ram:DespatchAdviceReferencedDocument>"
        b"<ram:ReceivingAdviceReferencedDocument><ram:IssuerAssignedID>R-15</ram:IssuerAssignedID>"
        b"</ram:ReceivingAdviceReferencedDocument></ram:ApplicableHeaderTradeDelivery>" in document
    )
    assert (
        b"<ram:ReceivableSpecifiedTradeAccountingAccount><ram:ID>A-19</ram:ID>"
        b"</ram:ReceivableSpecifiedTradeAccountingAccount></ram:ApplicableHeaderTradeSettlement>"
        in document
    )
    assert read_invoice(document).invoice == invoice


# REQ-004-D068
@pytest.mark.parametrize("specification_id", [EN16931, XRECHNUNG])
def test_writes_the_supporting_documents_and_reads_them_back(specification_id: str) -> None:
    """After BT-17's and BT-18's additional documents, each with the type code 916, in the XML
    Schema's order."""
    invoice = replace(
        REFERENCES,
        specification_id=specification_id,
        supporting_documents=(
            SupportingDocument(
                reference="A-1",
                description="Stundenzettel",
                external_location="https://example.com/a-1.pdf",
            ),
            SupportingDocument(reference="A-2"),
        ),
    )
    document = write_cii(invoice)
    assert (
        b"<ram:ReferenceTypeCode>ABZ</ram:ReferenceTypeCode></ram:AdditionalReferencedDocument>"
        b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>A-1</ram:IssuerAssignedID>"
        b"<ram:URIID>https://example.com/a-1.pdf</ram:URIID><ram:TypeCode>916</ram:TypeCode>"
        b"<ram:Name>Stundenzettel</ram:Name></ram:AdditionalReferencedDocument>"
        b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>A-2</ram:IssuerAssignedID>"
        b"<ram:TypeCode>916</ram:TypeCode></ram:AdditionalReferencedDocument>"
        b"<ram:SpecifiedProcuringProject>" in document
    )
    assert read_invoice(document).invoice == invoice


# Not ASCII, and longer than the 76 characters after which Base64 often breaks its lines.
CONTENT = bytes(range(256)) * 4


# REQ-004-D070
# REQ-001-D088
@pytest.mark.parametrize("specification_id", [EN16931, XRECHNUNG])
def test_writes_an_attached_document_as_base64_without_line_breaks(specification_id: str) -> None:
    """After the description, as the XML Schema orders it, with its media type and file name; it
    reads back to the same bytes (REQ-001-URS-NF001)."""
    attachment = Attachment(content=CONTENT, mime_code="application/pdf", filename="a-1.pdf")
    invoice = replace(
        INVOICE,
        specification_id=specification_id,
        supporting_documents=(
            SupportingDocument(reference="A-1", description="Stundenzettel", attachment=attachment),
        ),
    )
    document = write_cii(invoice)
    assert (
        b"<ram:Name>Stundenzettel</ram:Name>"
        b'<ram:AttachmentBinaryObject mimeCode="application/pdf" filename="a-1.pdf">'
        + base64.b64encode(CONTENT)
        + b"</ram:AttachmentBinaryObject></ram:AdditionalReferencedDocument>"
    ) in document
    assert read_invoice(document).invoice == invoice


# REQ-004-D014, REQ-004-D021, REQ-004-D027, REQ-004-D030
@pytest.mark.parametrize(
    ("attachment", "reason"),
    [
        ("a-1.pdf", "BT-125 is not an Attachment"),
        (
            Attachment(content="JVBERi0xLjcK", mime_code="application/pdf", filename="a-1.pdf"),  # pyright: ignore[reportArgumentType]
            "BT-125 is not bytes but str",
        ),
        (
            Attachment(mime_code="application/pdf", filename="a-1.pdf"),
            "BG-24 holds an attachment without its content (BT-125)",
        ),
        (
            Attachment(content=b"", mime_code="application/pdf", filename="a-1.pdf"),
            "BG-24 holds an attachment without its content (BT-125)",
        ),
        (
            Attachment(content=CONTENT, filename="a-1.pdf"),
            "BG-24 holds an attachment without its media type (BT-125-1)",
        ),
        (
            Attachment(content=CONTENT, mime_code="application/pdf"),
            "BG-24 holds an attachment without its file name (BT-125-2)",
        ),
        (
            Attachment(content=CONTENT, mime_code="application/pdf", filename="a-1.pdf "),
            "BT-125-2 has whitespace around it",
        ),
    ],
    ids=[
        "str-attachment",
        "str-content",
        "without-content",
        "empty-content",
        "without-media-type",
        "without-file-name",
        "file-name-with-whitespace",
    ],
)
def test_refuses_an_attachment_that_cant_be_written(attachment: Any, reason: str) -> None:
    """EN 16931 requires the content, the media type and the file name, and no official rule
    checks the last two in CII D16B; a reason never holds the content."""
    invoice = replace(
        INVOICE, supporting_documents=(SupportingDocument(reference="A-1", attachment=attachment),)
    )
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)) as refusal:
        write_cii(invoice)
    assert refusal.value.findings == ()
    assert refusal.value.document is None
    assert "JVBERi0x" not in str(refusal.value)
    assert repr(CONTENT[:16])[2:-1] not in str(refusal.value)


# REQ-004-D045
@pytest.mark.parametrize(
    "invoice",
    [
        replace(
            INVOICE,
            supporting_documents=[
                SupportingDocument(reference="A-1", attachment=CONTENT * 100)  # pyright: ignore[reportArgumentType]
            ],
        ),
        replace(INVOICE, number=" " + "1" * 100_000),
        "<Invoice>" + "x" * 100_000,
    ],
    ids=["bytes-in-a-list", "long-text", "long-str-invoice"],
)
def test_a_reason_shortens_a_long_value(invoice: Any) -> None:
    """A model built in code may hold anything, a file's bytes in the wrong place too."""
    with pytest.raises(InvoiceWriteError) as refusal:
        write_cii(invoice)
    assert len(str(refusal.value)) < 1_000


# REQ-004-D046
def test_a_reason_quotes_a_long_values_start_and_end() -> None:
    number = " A-START" + "x" * 1_000 + "END-Z"
    with pytest.raises(InvoiceWriteError, match="BT-1 has whitespace") as refusal:
        write_cii(replace(INVOICE, number=number))
    reason = str(refusal.value)
    assert "A-START" in reason
    assert "END-Z" in reason
    assert len(reason) < 400


IDENTIFIER = Identifier(scheme="0088")


# REQ-004-D033
@pytest.mark.parametrize(
    ("invoice", "term"),
    [
        (replace(INVOICE, seller=replace(SELLER, electronic_address=IDENTIFIER)), "BT-34"),
        (replace(INVOICE, buyer=replace(BUYER, identifiers=(IDENTIFIER,))), "BT-46"),
        (replace(INVOICE, buyer=replace(BUYER, legal_registration_id=IDENTIFIER)), "BT-47"),
        (replace(INVOICE, payee=Payee(name="P", legal_registration_id=IDENTIFIER)), "BT-61"),
        (replace(INVOICE, delivery=Delivery(party_name="L", location=IDENTIFIER)), "BT-71"),
    ],
    ids=["bt-34", "bt-46", "bt-47", "bt-61", "bt-71"],
)
def test_refuses_an_identifier_without_its_value(invoice: Invoice, term: str) -> None:
    with pytest.raises(InvoiceWriteError, match=rf"without its value \({term}\)") as refusal:
        write_cii(invoice)
    assert refusal.value.document is None


# REQ-004-D034
def test_refuses_the_buyers_electronic_address_without_its_scheme() -> None:
    buyer = replace(BUYER, electronic_address=Identifier(value="buyer@example.com"))
    with pytest.raises(InvoiceWriteError, match="BT-49-1") as refusal:
        write_cii(replace(INVOICE, buyer=buyer))
    assert refusal.value.document is None


# REQ-004-D040
def test_refuses_a_lines_charge_with_a_vat_rate() -> None:
    charge = AllowanceCharge(amount=Decimal(1), vat_rate=Decimal(7))
    line = replace(LINE, charges=(charge,))
    with pytest.raises(InvoiceWriteError, match="BG-28") as refusal:
        write_cii(replace(INVOICE, lines=(line, *INVOICE.lines[1:])))
    assert refusal.value.document is None


# REQ-004-D072
def test_attachments_in_two_supporting_documents_still_warn_with_cii_sr_476() -> None:
    """CEN's CII-SR-476 counts the attachments of all supporting documents, where EN 16931 gives
    each its own (ITEM-006); KoSIT's scenarios lower it to information for XRechnung. Handed
    out; once a release counts them per document, this test goes."""
    invoice = replace(
        INVOICE,
        supporting_documents=(
            SupportingDocument(reference="A-1", attachment=PDF_ATTACHMENT),
            SupportingDocument(
                reference="A-2", attachment=replace(PDF_ATTACHMENT, filename="a-2.pdf")
            ),
        ),
    )
    findings = validate(write_cii(invoice))
    assert [(f.rule, f.flag) for f in findings if f.rule == "CII-SR-476"] == [
        ("CII-SR-476", "warning")
    ]
    write_cii(replace(invoice, specification_id=XRECHNUNG))


def test_two_supporting_documents_with_descriptions_still_warn_with_cii_sr_475() -> None:
    """CEN's CII-SR-475 counts the descriptions of all supporting documents, where EN 16931 gives
    each its own (ITEM-006); once a release counts them per document, this test goes."""
    invoice = replace(
        INVOICE,
        supporting_documents=(
            SupportingDocument(reference="A-1", description="Stundenzettel"),
            SupportingDocument(reference="A-2", description="Lieferschein"),
        ),
    )
    findings = validate(write_cii(invoice))
    assert [(f.rule, f.flag) for f in findings if f.rule == "CII-SR-475"] == [
        ("CII-SR-475", "warning")
    ]


# REQ-004-D069
def test_the_advice_references_follow_the_delivery_information() -> None:
    invoice = replace(REFERENCES, delivery=Delivery(party_name="Lager Nord", country_code="DE"))
    document = write_cii(invoice)
    assert document.index(b"</ram:ShipToTradeParty>") < document.index(
        b"<ram:DespatchAdviceReferencedDocument>"
    )
    assert read_invoice(document).invoice == invoice


# REQ-004-PRS-F008: the VAT point date and its code

TAX_POINT_AFTER = b"<ram:CategoryCode>S</ram:CategoryCode>"
TAX_POINT_BEFORE = (
    b"<ram:RateApplicablePercent>7</ram:RateApplicablePercent></ram:ApplicableTradeTax>"
)


# REQ-004-D058
@pytest.mark.parametrize("specification_id", [EN16931, XRECHNUNG])
def test_writes_the_vat_point_date_and_reads_it_back(specification_id: str) -> None:
    """In the VAT breakdown's ram:ApplicableTradeTax, after its category code."""
    invoice = replace(INVOICE, specification_id=specification_id, vat_point_date=date(2016, 4, 1))
    document = write_cii(invoice)
    assert (
        TAX_POINT_AFTER
        + b'<ram:TaxPointDate><udt:DateString format="102">20160401</udt:DateString>'
        b"</ram:TaxPointDate>" + TAX_POINT_BEFORE in document
    )
    assert document.count(b"<ram:TaxPointDate>") == 1
    assert read_invoice(document).invoice == invoice


# REQ-004-D059
@pytest.mark.parametrize(
    ("term", "element"),
    [
        ({"vat_point_date": date(2016, 4, 1)}, b"<ram:TaxPointDate>"),
        ({"vat_point_date_code": "3"}, b"<ram:DueDateTypeCode>"),
    ],
    ids=["BT-7", "BT-8"],
)
def test_the_vat_point_date_is_in_the_first_of_two_vat_breakdowns(
    term: dict[str, Any], element: bytes
) -> None:
    zero = VatBreakdown(
        category_code="Z", rate=Decimal(0), taxable_amount=Decimal(0), tax_amount=Decimal(0)
    )
    invoice = replace(INVOICE, vat_breakdown=(*INVOICE.vat_breakdown, zero), **term)
    _, _, settlement = written(invoice).partition(b"<ram:ApplicableHeaderTradeSettlement>")
    first, second = settlement.split(b"<ram:ApplicableTradeTax>")[1:]
    assert element in first
    assert element not in second


# REQ-004-D043
@pytest.mark.parametrize("code", ["5", "29", "72"])
def test_refuses_ciis_vat_point_date_codes_naming_en_16931s(code: str) -> None:
    expected = {"5": "3", "29": "35", "72": "432"}[code]
    reason = f"BT-8 holds CII's code '{code}'; the model holds EN 16931's, '{expected}'"
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)) as refusal:
        write_cii(replace(INVOICE, vat_point_date_code=code))
    assert refusal.value.document is None


# REQ-004-D060
@pytest.mark.parametrize(
    ("code", "written"),
    [("3", b"5"), ("35", b"29"), ("432", b"72")],
    ids=["date-of-invoice", "date-of-delivery", "paid-to-date"],
)
def test_writes_a_vat_point_date_code_as_ciis(code: str, written: bytes) -> None:
    """EN 16931's codes of UNTDID 2005 as CII's of UNTDID 2475 (REQ-001-URS-NF001)."""
    invoice = replace(INVOICE, vat_point_date_code=code)
    document = write_cii(invoice)
    assert (
        TAX_POINT_AFTER
        + b"<ram:DueDateTypeCode>"
        + written
        + b"</ram:DueDateTypeCode>"
        + TAX_POINT_BEFORE
        in document
    )
    assert read_invoice(document).invoice == invoice


# REQ-004-D062
def test_a_cii_file_with_en_16931s_code_is_written_with_ciis() -> None:
    """A CII 35, which CEN's rules reject there, reads as EN 16931's code and is written as CII's
    29 (REQ-001-URS-NF001)."""
    header = b"<ram:BasisAmount>314.86</ram:BasisAmount><ram:CategoryCode>S</ram:CategoryCode>"
    document = written(INVOICE)
    assert document.count(header) == 1
    data = document.replace(header, header + b"<ram:DueDateTypeCode>35</ram:DueDateTypeCode>")
    invoice = read_invoice(data).invoice
    assert invoice.vat_point_date_code == "35"
    rewritten = write_cii(invoice)
    assert b"<ram:DueDateTypeCode>29</ram:DueDateTypeCode>" in rewritten
    assert read_invoice(rewritten).invoice == invoice


# REQ-004-D061
def test_writes_another_vat_point_date_code_as_it_is() -> None:
    """And refused after writing by CEN's code list (BR-CL-06)."""
    invoice = replace(INVOICE, vat_point_date_code="ZZ")
    with pytest.raises(InvoiceWriteError, match="BR-CL-06") as refusal:
        write_cii(invoice)
    assert refusal.value.document is not None
    assert b"<ram:DueDateTypeCode>ZZ</ram:DueDateTypeCode>" in refusal.value.document
    assert read_invoice(refusal.value.document).invoice == invoice


# REQ-004-D063
def test_a_vat_point_date_with_its_code_fails_br_co_03() -> None:
    """Written as the model holds it, and refused after writing (REQ-004-PRS-F001)."""
    invoice = replace(INVOICE, vat_point_date=date(2016, 4, 1), vat_point_date_code="3")
    with pytest.raises(InvoiceWriteError, match="BR-CO-03") as refusal:
        write_cii(invoice)
    assert refusal.value.document is not None
    assert read_invoice(refusal.value.document).invoice == invoice


# REQ-004-PRS-F012: a line's price and item details

LINE_DETAILS = replace(
    LINE,
    note="Lieferung direkt vom Verlag",
    object_id=Identifier(value="ANG987654321", scheme="ABZ"),
    purchase_order_line_reference="6171175.2",
    buyer_accounting_reference="4711-K",
    period=Period(start=date(2016, 7, 1), end=date(2016, 12, 31)),
    allowances=(
        AllowanceCharge(
            amount=Decimal("14.44"),
            base_amount=Decimal("288.79"),
            percentage=Decimal(5),
            reason="Rabatt",
            reason_code="95",
        ),
        AllowanceCharge(amount=Decimal("1.00"), reason="Treue"),
    ),
    # The charge makes up for the allowances, so that the line net amount (BT-131) stays as
    # EN 16931's line calculation gives it (PEPPOL-EN16931-R120).
    charges=(AllowanceCharge(amount=Decimal("15.44"), reason="Verpackung", reason_code="ABL"),),
    price_discount=Decimal("11.21"),
    gross_price=Decimal("300.00"),
    base_quantity=Decimal(1),
    base_quantity_unit_code="XPP",
    item_description="Zeitschrift Inland",
    seller_item_id="246",
    buyer_item_id="B-246",
    standard_item_id=Identifier(value="4000001000005", scheme="0160"),
    item_classifications=(
        ItemClassification(value="0721-880X", scheme="IB"),
        ItemClassification(value="49021000", scheme="HS", scheme_version="2022"),
    ),
    item_country_of_origin="DE",
    item_attributes=(
        ItemAttribute(name="Farbe", value="Rot"),
        ItemAttribute(name="Größe", value="XL"),
    ),
)


# REQ-004-D078, REQ-004-D082, REQ-004-D083
@pytest.mark.parametrize("specification_id", [EN16931, XRECHNUNG])
def test_writes_a_lines_price_and_item_details_and_reads_them_back(specification_id: str) -> None:
    """The base quantity in both prices; the item's terms in the XML Schema's order; the period
    after the line's VAT; the purchase order line before the prices, the object identifier and
    the accounting reference after the line's totals."""
    invoice = replace(
        INVOICE, specification_id=specification_id, lines=(LINE_DETAILS, *INVOICE.lines[1:])
    )
    document = write_cii(invoice)
    assert (
        b"<ram:LineID>Zeitschrift [...]</ram:LineID><ram:IncludedNote>"
        b"<ram:Content>Lieferung direkt vom Verlag</ram:Content></ram:IncludedNote>" in document
    )
    assert (
        b'<ram:SpecifiedTradeProduct><ram:GlobalID schemeID="0160">4000001000005</ram:GlobalID>'
        b"<ram:SellerAssignedID>246</ram:SellerAssignedID>"
        b"<ram:BuyerAssignedID>B-246</ram:BuyerAssignedID><ram:Name>Zeitschrift [...]</ram:Name>"
        b"<ram:Description>Zeitschrift Inland</ram:Description>"
        b"<ram:ApplicableProductCharacteristic><ram:Description>Farbe</ram:Description>"
        b"<ram:Value>Rot</ram:Value></ram:ApplicableProductCharacteristic>"
        b"<ram:ApplicableProductCharacteristic><ram:Description>"
        + "Größe".encode()
        + b"</ram:Description><ram:Value>XL</ram:Value></ram:ApplicableProductCharacteristic>"
        b"<ram:DesignatedProductClassification>"
        b'<ram:ClassCode listID="IB">0721-880X</ram:ClassCode>'
        b"</ram:DesignatedProductClassification><ram:DesignatedProductClassification>"
        b'<ram:ClassCode listID="HS" listVersionID="2022">49021000</ram:ClassCode>'
        b"</ram:DesignatedProductClassification>"
        b"<ram:OriginTradeCountry><ram:ID>DE</ram:ID></ram:OriginTradeCountry>"
        b"</ram:SpecifiedTradeProduct>" in document
    )
    assert (
        b"<ram:GrossPriceProductTradePrice><ram:ChargeAmount>300.00</ram:ChargeAmount>"
        b'<ram:BasisQuantity unitCode="XPP">1</ram:BasisQuantity><ram:AppliedTradeAllowanceCharge>'
        b"<ram:ChargeIndicator><udt:Indicator>false</udt:Indicator></ram:ChargeIndicator>"
        b"<ram:ActualAmount>11.21</ram:ActualAmount></ram:AppliedTradeAllowanceCharge>"
        b"</ram:GrossPriceProductTradePrice><ram:NetPriceProductTradePrice>"
        b"<ram:ChargeAmount>288.79</ram:ChargeAmount>"
        b'<ram:BasisQuantity unitCode="XPP">1</ram:BasisQuantity></ram:NetPriceProductTradePrice>'
        in document
    )
    assert (
        b"<ram:RateApplicablePercent>7</ram:RateApplicablePercent></ram:ApplicableTradeTax>"
        b'<ram:BillingSpecifiedPeriod><ram:StartDateTime><udt:DateTimeString format="102">'
        b"20160701</udt:DateTimeString></ram:StartDateTime><ram:EndDateTime>"
        b'<udt:DateTimeString format="102">20161231</udt:DateTimeString></ram:EndDateTime>'
        b"</ram:BillingSpecifiedPeriod>" in document
    )
    assert (
        b"</ram:BillingSpecifiedPeriod><ram:SpecifiedTradeAllowanceCharge><ram:ChargeIndicator>"
        b"<udt:Indicator>false</udt:Indicator></ram:ChargeIndicator>"
        b"<ram:CalculationPercent>5</ram:CalculationPercent>"
        b"<ram:BasisAmount>288.79</ram:BasisAmount><ram:ActualAmount>14.44</ram:ActualAmount>"
        b"<ram:ReasonCode>95</ram:ReasonCode><ram:Reason>Rabatt</ram:Reason>"
        b"</ram:SpecifiedTradeAllowanceCharge><ram:SpecifiedTradeAllowanceCharge>"
        b"<ram:ChargeIndicator><udt:Indicator>false</udt:Indicator></ram:ChargeIndicator>"
        b"<ram:ActualAmount>1.00</ram:ActualAmount><ram:Reason>Treue</ram:Reason>"
        b"</ram:SpecifiedTradeAllowanceCharge><ram:SpecifiedTradeAllowanceCharge>"
        b"<ram:ChargeIndicator><udt:Indicator>true</udt:Indicator></ram:ChargeIndicator>"
        b"<ram:ActualAmount>15.44</ram:ActualAmount><ram:ReasonCode>ABL</ram:ReasonCode>"
        b"<ram:Reason>Verpackung</ram:Reason></ram:SpecifiedTradeAllowanceCharge>"
        b"<ram:SpecifiedTradeSettlementLineMonetarySummation>" in document
    )
    assert (
        b"<ram:SpecifiedLineTradeAgreement><ram:BuyerOrderReferencedDocument>"
        b"<ram:LineID>6171175.2</ram:LineID></ram:BuyerOrderReferencedDocument>"
        b"<ram:GrossPriceProductTradePrice>" in document
    )
    assert (
        b"</ram:SpecifiedTradeSettlementLineMonetarySummation><ram:AdditionalReferencedDocument>"
        b"<ram:IssuerAssignedID>ANG987654321</ram:IssuerAssignedID><ram:TypeCode>130</ram:TypeCode>"
        b"<ram:ReferenceTypeCode>ABZ</ram:ReferenceTypeCode></ram:AdditionalReferencedDocument>"
        b"<ram:ReceivableSpecifiedTradeAccountingAccount><ram:ID>4711-K</ram:ID>"
        b"</ram:ReceivableSpecifiedTradeAccountingAccount></ram:SpecifiedLineTradeSettlement>"
        in document
    )
    assert read_invoice(document).invoice == invoice


# REQ-004-D006
def test_a_line_period_that_ends_before_it_starts_fails_br_30() -> None:
    """Written as the model holds it, and refused after writing (REQ-004-PRS-F001)."""
    period = Period(start=date(2016, 12, 31), end=date(2016, 1, 1))
    invoice = replace(INVOICE, lines=(replace(LINE, period=period), *INVOICE.lines[1:]))
    with pytest.raises(InvoiceWriteError, match="BR-30") as refusal:
        write_cii(invoice)
    assert "BR-30" in {finding.rule for finding in refusal.value.findings}
    assert refusal.value.document is not None
    assert read_invoice(refusal.value.document).invoice == invoice


# REQ-004-D080
@pytest.mark.parametrize(
    ("classification", "written"),
    [
        (ItemClassification(value="49021000"), b"<ram:ClassCode>49021000</ram:ClassCode>"),
        (
            ItemClassification(value="49021000", scheme_version="2022"),
            b'<ram:ClassCode listVersionID="2022">49021000</ram:ClassCode>',
        ),
    ],
    ids=["without-a-scheme", "a-version-without-a-scheme"],
)
def test_an_item_classification_without_a_scheme_fails_br_65(
    classification: ItemClassification, written: bytes
) -> None:
    """Written without listID, and refused after writing (REQ-004-PRS-F001)."""
    line = replace(LINE, item_classifications=(classification,))
    invoice = replace(INVOICE, lines=(line, *INVOICE.lines[1:]))
    with pytest.raises(InvoiceWriteError, match="BR-65") as refusal:
        write_cii(invoice)
    assert refusal.value.document is not None
    assert written in refusal.value.document
    assert read_invoice(refusal.value.document).invoice == invoice


# REQ-004-D079
@pytest.mark.parametrize(
    ("specification_id", "rules"),
    [(EN16931, {"HAFL-XSD"}), (XRECHNUNG, {"BR-54"})],
    ids=["en16931", "xrechnung"],
)
@pytest.mark.parametrize(
    ("attribute", "written"),
    [
        (ItemAttribute(name="Farbe"), b"<ram:Description>Farbe</ram:Description>"),
        (ItemAttribute(value="Rot"), b"<ram:Value>Rot</ram:Value>"),
    ],
    ids=["without-a-value", "without-a-name"],
)
def test_an_item_attribute_without_its_name_or_value_fails_br_54(
    specification_id: str, rules: set[str], attribute: ItemAttribute, written: bytes
) -> None:
    """Written without the missing one, and refused after writing (REQ-004-PRS-F001); for
    EN 16931, Factur-X's XML Schema, which requires both, refuses it before the rules run."""
    line = replace(LINE, item_attributes=(attribute,))
    invoice = replace(INVOICE, specification_id=specification_id, lines=(line, *INVOICE.lines[1:]))
    with pytest.raises(InvoiceWriteError) as refusal:
        write_cii(invoice)
    assert rules <= {finding.rule for finding in refusal.value.findings}
    assert refusal.value.document is not None
    assert (
        b"<ram:ApplicableProductCharacteristic>"
        + written
        + b"</ram:ApplicableProductCharacteristic>"
        in refusal.value.document
    )
    assert read_invoice(refusal.value.document).invoice == invoice


# REQ-004-D081
def test_a_base_quantity_without_a_gross_price_is_the_net_prices() -> None:
    line = replace(LINE, base_quantity=Decimal(1), base_quantity_unit_code="XPP")
    invoice = replace(INVOICE, lines=(line, *INVOICE.lines[1:]))
    document = write_cii(invoice)
    assert b"GrossPriceProductTradePrice" not in document
    assert (
        b"<ram:NetPriceProductTradePrice><ram:ChargeAmount>288.79</ram:ChargeAmount>"
        b'<ram:BasisQuantity unitCode="XPP">1</ram:BasisQuantity></ram:NetPriceProductTradePrice>'
        in document
    )
    assert read_invoice(document).invoice == invoice


# REQ-004-D066
def test_identifiers_in_another_order_are_written_as_the_schema_wants() -> None:
    seller = replace(
        SELLER,
        identifiers=(Identifier(value="4000001000005", scheme="0088"), Identifier(value="A1")),
    )
    back = read_invoice(written(replace(INVOICE, seller=seller))).invoice.seller
    assert back is not None
    assert back.identifiers == seller.identifiers[::-1]


# REQ-004-D054
# REQ-001-D017
def test_amounts_keep_their_digits() -> None:
    invoice = replace(INVOICE, totals=replace(TOTALS, total_with_vat=Decimal("336.900")))
    document = written(invoice)
    assert b"<ram:GrandTotalAmount>336.900</ram:GrandTotalAmount>" in document
    totals = read_invoice(document).invoice.totals
    assert totals is not None
    assert str(totals.total_with_vat) == "336.900"


# REQ-004-D057
def test_bt_111_with_its_own_value_reads_back() -> None:
    invoice = replace(
        INVOICE,
        tax_currency_code="GBP",
        totals=replace(TOTALS, vat_total_in_tax_currency=Decimal("18.71")),
    )
    document = written(invoice)
    assert (
        b'<ram:TaxTotalAmount currencyID="EUR">22.04</ram:TaxTotalAmount>'
        b'<ram:TaxTotalAmount currencyID="GBP">18.71</ram:TaxTotalAmount>' in document
    )
    back = read_invoice(document).invoice
    assert back == invoice
    assert back.totals is not None
    assert (back.totals.vat_total, back.totals.vat_total_in_tax_currency) == (
        Decimal("22.04"),
        Decimal("18.71"),
    )


# The third review of 2026-11-01


# REQ-004-D024, REQ-004-D055
@pytest.mark.parametrize(
    ("value", "text"),
    [
        (Decimal("9" * 1000), "9" * 1000),
        (Decimal("0." + "9" * 999), "0." + "9" * 999),
        (Decimal("0E+2000"), "0"),
        (Decimal("0E-5"), "0.00000"),
    ],
    ids=["1000-digits", "below-one", "zero-with-a-large-exponent", "zero-with-places"],
)
def test_numbers_up_to_the_limit_are_written(value: Decimal, text: str) -> None:
    """REQ-004-PRS-F001: the limit is more than 1,000 digits in plain notation."""
    document = written(replace(INVOICE, totals=replace(TOTALS, prepaid_amount=value)))
    assert f"<ram:TotalPrepaidAmount>{text}</ram:TotalPrepaidAmount>".encode() in document


# REQ-004-D100
def test_en16931_runs_ferds_rules_of_the_profile_too(monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-004-PRS-F005: for EN 16931, FeRD's Factur-X rules besides CEN's; not for XRechnung."""
    calls: list[tuple[str, ...]] = []

    def rules(data: bytes, *also: str, timeout: float | None = None) -> list[object]:
        calls.append(also)
        return []

    monkeypatch.setattr("haflinger._write.check_rules", rules)
    write_cii(INVOICE)
    with contextlib.suppress(InvoiceWriteError):
        write_cii(replace(INVOICE, specification_id=XRECHNUNG))
    assert calls == [("Factur-X EN 16931",), ()]


# REQ-004-PRS-F013: neither EN 16931 nor XRechnung has a Factur-X EXTENDED term


# REQ-004-D085
@pytest.mark.parametrize(
    ("invoice", "term"),
    [
        (replace(INVOICE, payment_schedule=(PaymentTerm(due_date=date(2026, 1, 1)),)), "BT-20-00"),
        (replace(INVOICE, purchase_order_date=date(2026, 1, 1)), "BT-X-147"),
        (replace(INVOICE, sales_order_date=date(2026, 1, 1)), "BT-X-146"),
        (replace(INVOICE, seller=replace(SELLER, contact=Contact(fax="1"))), "BT-X-107"),
        (replace(INVOICE, buyer=replace(BUYER, contact=Contact(fax="1"))), "BT-X-115"),
        (
            replace(INVOICE, lines=(replace(LINE, delivery_note=DeliveryNote(reference="D")),)),
            "BG-X-83",
        ),
        (replace(INVOICE, logistics_charges=(LogisticsCharge(amount=Decimal(1)),)), "BG-X-42"),
    ],
)
@pytest.mark.parametrize("profile", [EN16931, XRECHNUNG])
def test_refuses_a_factur_x_extended_term_before_writing(
    invoice: Invoice, term: str, profile: str
) -> None:
    with pytest.raises(InvoiceWriteError, match=re.escape(term)) as refusal:
        write_cii(replace(invoice, specification_id=profile))
    assert "which only the target profile EXTENDED has" in str(refusal.value)
    assert refusal.value.findings == ()
    assert refusal.value.document is None


# REQ-004-PRS-F013, REQ-004-PRS-F005: EXTENDED writes them, checked with FeRD's EXTENDED rules

assert SELLER.contact is not None
EXTENDED_TERMS = replace(
    INVOICE,
    specification_id=EXTENDED,
    purchase_order_reference="PO-1",
    purchase_order_date=date(2016, 3, 1),
    sales_order_reference="SO-1",
    sales_order_date=date(2016, 3, 2),
    seller=replace(SELLER, contact=replace(SELLER.contact, fax="+49 1234-5679")),
    buyer=replace(BUYER, contact=Contact(point="Einkauf", fax="+49 1234-9999")),
    lines=(
        replace(
            LINE, delivery_note=DeliveryNote(reference="DN-1", line_id="1", date=date(2016, 4, 1))
        ),
        *INVOICE.lines[1:],
    ),
    logistics_charges=(
        LogisticsCharge(
            description="Fracht",
            amount=Decimal("10.00"),
            vat_category_code="S",
            vat_rate=Decimal(7),
        ),
    ),
    totals=replace(
        TOTALS,
        charge_total=Decimal("10.00"),
        total_without_vat=Decimal("324.86"),
        vat_total=Decimal("22.74"),
        total_with_vat=Decimal("347.60"),
        amount_due=Decimal("347.60"),
    ),
    vat_breakdown=(
        replace(
            INVOICE.vat_breakdown[0], taxable_amount=Decimal("324.86"), tax_amount=Decimal("22.74")
        ),
    ),
    due_date=date(2016, 5, 1),
    payment_terms="Rate 1",
    payment_schedule=(
        PaymentTerm(
            description="Rate 1",
            due_date=date(2016, 5, 1),
            partial_amount=Decimal("200.00"),
            discount=PaymentDiscount(
                basis_date=date(2016, 4, 14),
                basis_period=Decimal(10),
                basis_period_unit="DAY",
                basis_amount=Decimal("200.00"),
                percent=Decimal("2.00"),
            ),
        ),
        PaymentTerm(
            description="Rate 2",
            due_date=date(2016, 6, 1),
            partial_amount=Decimal("147.60"),
            discount=PaymentDiscount(basis_amount=Decimal("147.60"), amount=Decimal("2.95")),
        ),
    ),
)


# REQ-004-D102
def test_writes_extended_with_its_rules() -> None:
    """KoSIT case 01.01a written as EXTENDED passes FeRD's EXTENDED XML Schema and rules."""
    invoice = replace(INVOICE, specification_id=EXTENDED)
    assert read_invoice(write_cii(invoice)).invoice == invoice


# REQ-004-D096
def test_extended_is_checked_against_factur_xs_extended_schema_too() -> None:
    with pytest.raises(InvoiceWriteError) as refusal:
        write_cii(replace(EXTENDED_TERMS, number=None))
    assert {f.rule for f in refusal.value.findings} == {"HAFL-XSD"}
    schemas = {finding.text.split(":")[0] for finding in refusal.value.findings}
    assert schemas == {"CII D16B XML Schema", "Factur-X EXTENDED XML Schema"}


# REQ-004-D104
def test_extended_is_checked_with_ferds_extended_rules() -> None:
    assert EXTENDED_TERMS.totals is not None
    totals = replace(EXTENDED_TERMS.totals, total_with_vat=Decimal("347.61"))
    with pytest.raises(InvoiceWriteError) as refusal:
        write_cii(replace(EXTENDED_TERMS, totals=totals))
    assert "BR-FXEXT-CO-16" in {finding.rule for finding in refusal.value.findings}


# REQ-004-D084, REQ-004-D103
def test_writes_every_factur_x_extended_term_and_reads_it_back() -> None:
    document = write_cii(EXTENDED_TERMS)
    result = read_invoice(document)
    assert result.invoice == EXTENDED_TERMS
    assert result.findings == ()

    def issued(day: bytes) -> bytes:
        return (
            b'<ram:FormattedIssueDateTime><qdt:DateTimeString format="102">'
            + day
            + b"</qdt:DateTimeString></ram:FormattedIssueDateTime>"
        )

    def dated(element: bytes, day: bytes) -> bytes:
        return b"<ram:%s>%s%s</udt:DateTimeString></ram:%s>" % (
            element,
            b'<udt:DateTimeString format="102">',
            day,
            element,
        )

    for expected in (
        b"<ram:BuyerOrderReferencedDocument><ram:IssuerAssignedID>PO-1</ram:IssuerAssignedID>"
        + issued(b"20160301"),
        b"<ram:SellerOrderReferencedDocument><ram:IssuerAssignedID>SO-1</ram:IssuerAssignedID>"
        + issued(b"20160302"),
        b"</ram:TelephoneUniversalCommunication><ram:FaxUniversalCommunication>"
        b"<ram:CompleteNumber>+49 1234-5679</ram:CompleteNumber></ram:FaxUniversalCommunication>",
        b"</ram:BilledQuantity><ram:DeliveryNoteReferencedDocument><ram:IssuerAssignedID>DN-1"
        b"</ram:IssuerAssignedID><ram:LineID>1</ram:LineID>" + issued(b"20160401"),
        b"<ram:SpecifiedLogisticsServiceCharge><ram:Description>Fracht</ram:Description>"
        b"<ram:AppliedAmount>10.00</ram:AppliedAmount><ram:AppliedTradeTax>"
        b"<ram:TypeCode>VAT</ram:TypeCode><ram:CategoryCode>S</ram:CategoryCode>"
        b"<ram:RateApplicablePercent>7</ram:RateApplicablePercent></ram:AppliedTradeTax>"
        b"</ram:SpecifiedLogisticsServiceCharge>",
        b"<ram:SpecifiedTradePaymentTerms><ram:Description>Rate 1</ram:Description>"
        + dated(b"DueDateDateTime", b"20160501")
        + b"<ram:PartialPaymentAmount>200.00</ram:PartialPaymentAmount>"
        b"<ram:ApplicableTradePaymentDiscountTerms>"
        + dated(b"BasisDateTime", b"20160414")
        + b'<ram:BasisPeriodMeasure unitCode="DAY">10</ram:BasisPeriodMeasure>'
        b"<ram:BasisAmount>200.00</ram:BasisAmount>"
        b"<ram:CalculationPercent>2.00</ram:CalculationPercent>"
        b"</ram:ApplicableTradePaymentDiscountTerms></ram:SpecifiedTradePaymentTerms>",
    ):
        assert expected in document


# REQ-004-D091
def test_a_schedules_descriptions_end_as_bt_20_does() -> None:
    skonto = "#SKONTO#TAGE=10#PROZENT=2.00#"
    first, second = EXTENDED_TERMS.payment_schedule
    schedule = (replace(first, description=skonto), second)
    invoice = replace(EXTENDED_TERMS, payment_terms=skonto, payment_schedule=schedule)
    document = write_cii(invoice)
    assert f"<ram:Description>{skonto}\n</ram:Description>".encode() in document
    assert read_invoice(document).invoice == invoice


# REQ-004-D087
def test_bt_9_is_the_first_payment_term_holding_one() -> None:
    first, second = EXTENDED_TERMS.payment_schedule
    schedule = (replace(first, due_date=None), second)
    invoice = replace(EXTENDED_TERMS, due_date=second.due_date, payment_schedule=schedule)
    assert read_invoice(write_cii(invoice)).invoice == invoice


# REQ-004-D086
def test_a_schedule_is_written_without_bt_9_and_bt_20_of_its_own() -> None:
    """REQ-004-PRS-F013: BT-9 and BT-20 missing are the schedule's on reading back."""
    invoice = replace(EXTENDED_TERMS, due_date=None, payment_terms=None)
    assert read_invoice(write_cii(invoice)).invoice == EXTENDED_TERMS


# REQ-004-D088
@pytest.mark.parametrize(
    ("invoice", "term"),
    [
        (replace(EXTENDED_TERMS, due_date=date(2016, 5, 2)), "BT-9"),
        (replace(EXTENDED_TERMS, payment_terms="Rate 2"), "BT-20"),
    ],
)
def test_refuses_bt_9_or_bt_20_other_than_the_schedules(invoice: Invoice, term: str) -> None:
    with pytest.raises(InvoiceWriteError, match=rf"^{term} ") as refusal:
        write_cii(invoice)
    assert refusal.value.document is None


# REQ-004-D075, REQ-004-D090
def test_the_direct_debit_mandate_is_in_the_first_payment_term() -> None:
    debit = DirectDebit(
        mandate_reference="M-1",
        creditor_id="DE98ZZZ09999999999",
        debited_account_id="DE79000000001234567890",
    )
    invoice = replace(
        EXTENDED_TERMS,
        payment_instructions=PaymentInstructions(means_code="59", direct_debit=debit),
    )
    document = write_cii(invoice)
    first = document.index(b"<ram:SpecifiedTradePaymentTerms>")
    second = document.index(b"<ram:SpecifiedTradePaymentTerms>", first + 1)
    assert document.count(b"<ram:DirectDebitMandateID>M-1</ram:DirectDebitMandateID>") == 1
    assert first < document.index(b"<ram:DirectDebitMandateID>") < second
    assert read_invoice(document).invoice == invoice


# REQ-004-D089
@pytest.mark.parametrize(
    ("schedule", "reason"),
    [
        ((PaymentTerm(description="Net 30", due_date=date(2016, 5, 1)),), "is no payment schedule"),
        ((*EXTENDED_TERMS.payment_schedule, PaymentTerm()), "without any term as its entry 3"),
        (
            (
                replace(
                    EXTENDED_TERMS.payment_schedule[0],
                    discount=PaymentDiscount(basis_period_unit="DAY", percent=Decimal("2.00")),
                ),
            ),
            "BT-X-284 needs the basis period (BT-X-283)",
        ),
        (
            (replace(EXTENDED_TERMS.payment_schedule[0], discount=PaymentDiscount()),),
            "BG-X-44 holds a discount term without any term",
        ),
    ],
    ids=["one-plain-term", "empty-term", "unit-without-period", "empty-discount-terms"],
)
def test_refuses_a_schedule_reading_wouldnt_give_back(
    schedule: tuple[PaymentTerm, ...], reason: str
) -> None:
    invoice = replace(EXTENDED_TERMS, due_date=None, payment_terms=None, payment_schedule=schedule)
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)) as refusal:
        write_cii(invoice)
    assert refusal.value.document is None


# REQ-004-D088
def test_refuses_bt_9_where_no_payment_term_holds_one() -> None:
    schedule = tuple(replace(term, due_date=None) for term in EXTENDED_TERMS.payment_schedule)
    invoice = replace(EXTENDED_TERMS, payment_schedule=schedule)
    with pytest.raises(InvoiceWriteError, match=r"^BT-9 .* no payment term .* holds one"):
        write_cii(invoice)
