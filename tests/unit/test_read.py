"""Reading CII and UBL: refusals, reading choices and exact values.

REQ-003-PRS-F001, REQ-003-PRS-F002, REQ-003-PRS-F003, REQ-003-PRS-F006, REQ-003-PRS-F008,
REQ-003-PRS-F010, REQ-003-PRS-F011, REQ-003-PRS-F012, REQ-003-PRS-F013, REQ-003-PRS-F014 and
REQ-003-PRS-F015;
REQ-001-PRS-F004, REQ-001-PRS-F005, REQ-001-PRS-NF001 and REQ-001-PRS-NF003 for reading. Most
inputs are KoSIT case 01.01a with one change.
"""

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.etree.ElementTree import Element

import pytest

from haflinger import (
    AllowanceCharge,
    Attachment,
    Contact,
    CreditTransfer,
    Delivery,
    DeliveryNote,
    DirectDebit,
    Identifier,
    InputTooLargeError,
    Invoice,
    InvoiceLine,
    InvoiceReadError,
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
    ReadResult,
    SupportingDocument,
    TaxRepresentative,
    read_invoice,
    validate,
)

ROOT = Path(__file__).resolve().parents[2]
STANDARD = ROOT / "tests/data/kosit-testsuite/instances/standard"
CII = (STANDARD / "01.01a-INVOICE_uncefact.xml").read_bytes()
UBL = (STANDARD / "01.01a-INVOICE_ubl.xml").read_bytes()
XRECHNUNG_ID = b"urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
OTHER_EDITION = b"urn:cen.eu:en16931:2026"

GRAND_TOTAL = b"<ram:GrandTotalAmount>336.9</ram:GrandTotalAmount>"
TAX_TOTAL = b'<ram:TaxTotalAmount currencyID="EUR">22.04</ram:TaxTotalAmount>'
ISSUE_DATE = b'<udt:DateTimeString format="102">20160404</udt:DateTimeString>'
PAYMENT_TERMS = b"<ram:Description>Zahlbar sofort ohne Abzug.</ram:Description>"
BUYER_REFERENCE = b"<ram:BuyerReference>04011000-12345-03</ram:BuyerReference>"
UBL_TAX_TOTAL_START = b"<cac:TaxTotal>"
UBL_TAX_AMOUNT = b'<cbc:TaxAmount currencyID="EUR">22.04</cbc:TaxAmount>'


def edit(data: bytes, old: bytes, new: bytes) -> bytes:
    """`data` with its single occurrence of `old` replaced by `new`."""
    assert data.count(old) == 1, old
    return data.replace(old, new)


def due_dates(*values: str) -> bytes:
    terms = b"".join(
        b"<ram:SpecifiedTradePaymentTerms><ram:DueDateDateTime>"
        b'<udt:DateTimeString format="102">' + value.encode() + b"</udt:DateTimeString>"
        b"</ram:DueDateDateTime></ram:SpecifiedTradePaymentTerms>"
        for value in values
    )
    return edit(
        CII,
        b"<ram:SpecifiedTradeSettlementHeaderMonetarySummation>",
        terms + b"<ram:SpecifiedTradeSettlementHeaderMonetarySummation>",
    )


def refusal(data: bytes, **kwargs: int) -> str:
    with pytest.raises(InvoiceReadError) as error:
        read_invoice(data, **kwargs)
    return str(error.value)


# REQ-003-PRS-F001: one entry point


# REQ-001-D004
def test_reads_cii_and_ubl_with_their_syntax() -> None:
    cii, ubl = read_invoice(CII), read_invoice(UBL)
    assert isinstance(cii, ReadResult)
    assert (cii.invoice.syntax, ubl.invoice.syntax) == ("cii", "ubl")
    assert cii.invoice.number == ubl.invoice.number == "123456XX"
    assert cii.findings == ubl.findings == ()


# REQ-003-D002
def test_reads_ubl_with_a_prefixed_root_and_with_a_default_namespace() -> None:
    assert b"<ubl:Invoice " in UBL
    default = UBL.replace(b"<ubl:Invoice ", b"<Invoice ").replace(b"</ubl:Invoice>", b"</Invoice>")
    default = edit(default, b'xmlns:ubl="', b'xmlns="')
    assert read_invoice(default).invoice == read_invoice(UBL).invoice


# REQ-003-PRS-F002: reading choices


# REQ-003-D006
def test_ubl_note_with_a_subject_code() -> None:
    data = edit(UBL, b"<cbc:Note>#ADU#Es gelten", b"<cbc:Note>#AAI#Es gelten")
    note = read_invoice(data).invoice.notes[0]
    assert note == Note(
        subject_code="AAI",
        text="Es gelten unsere Allgem. Geschäftsbedingungen, die Sie unter […] finden.",
    )


# REQ-003-D031
def test_ubl_note_without_a_subject_code() -> None:
    data = edit(UBL, b"<cbc:Note>#ADU#Es gelten", b"<cbc:Note>Es gelten")
    assert read_invoice(data).invoice.notes[0].subject_code is None


# REQ-003-D033
def test_cii_vat_total_without_currency_is_bt_110() -> None:
    data = edit(CII, TAX_TOTAL, b"<ram:TaxTotalAmount>22.04</ram:TaxTotalAmount>")
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert result.findings == ()


# REQ-003-D034
# REQ-002-D022
def test_cii_vat_total_in_a_third_currency_is_dropped(
    selects: Callable[[bytes, str], Element],
) -> None:
    usd = b'<ram:TaxTotalAmount currencyID="USD">25.00</ram:TaxTotalAmount>'
    data = edit(CII, TAX_TOTAL, TAX_TOTAL + usd)
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert result.invoice.totals.vat_total_in_tax_currency is None
    [finding] = result.findings
    assert (finding.rule, finding.flag) == ("HAFL-DROPPED", "warning")
    assert "BT-110" in finding.text
    assert "USD" in finding.text
    assert selects(data, finding.location).get("currencyID") == "USD"


# REQ-003-D034
def test_ubl_vat_total_in_a_third_currency_is_dropped() -> None:
    usd = b'<cac:TaxTotal><cbc:TaxAmount currencyID="USD">25.00</cbc:TaxAmount></cac:TaxTotal>'
    result = read_invoice(edit(UBL, UBL_TAX_TOTAL_START, usd + UBL_TAX_TOTAL_START))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert len(result.invoice.vat_breakdown) == 1
    [finding] = result.findings
    assert finding.rule == "HAFL-DROPPED"
    assert "USD" in finding.text


# REQ-003-D034
def test_cii_vat_total_in_a_third_currency_before_the_invoice_currencys_is_dropped() -> None:
    usd = b'<ram:TaxTotalAmount currencyID="USD">25.00</ram:TaxTotalAmount>'
    result = read_invoice(edit(CII, TAX_TOTAL, usd + TAX_TOTAL))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert [finding.text for finding in result.findings] == [
        "BT-110 or BT-111: a VAT total in USD, neither the invoice currency (EUR) nor the VAT "
        "accounting currency (none), is left out: '25.00'"
    ]


# REQ-003-D035
def test_cii_empty_vat_total_before_one_holding_a_value() -> None:
    empty = b'<ram:TaxTotalAmount currencyID="EUR"></ram:TaxTotalAmount>'
    result = read_invoice(edit(CII, TAX_TOTAL, empty + TAX_TOTAL))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert result.findings == ()


# REQ-003-D049
def test_cii_second_vat_total_in_one_currency_is_dropped() -> None:
    again = b'<ram:TaxTotalAmount currencyID="EUR">99.99</ram:TaxTotalAmount>'
    result = read_invoice(edit(CII, TAX_TOTAL, TAX_TOTAL + again))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    [finding] = result.findings
    assert finding.rule == "HAFL-DROPPED"
    assert "BT-110" in finding.text


# REQ-003-D049
def test_ubl_second_vat_total_in_one_currency_is_dropped() -> None:
    again = b'<cac:TaxTotal><cbc:TaxAmount currencyID="EUR">99.99</cbc:TaxAmount></cac:TaxTotal>'
    result = read_invoice(
        edit(UBL, b"<cac:LegalMonetaryTotal>", again + b"<cac:LegalMonetaryTotal>")
    )
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    [finding] = result.findings
    assert finding.rule == "HAFL-DROPPED"
    assert "BT-110" in finding.text


# REQ-003-D147, REQ-003-D156
def test_several_payment_terms_give_a_payment_schedule() -> None:
    """REQ-003-PRS-F015: BT-9 and BT-20 the first's; the schedule holds every term."""
    result = read_invoice(due_dates("20181120", "20181114"))
    assert result.invoice.due_date == date(2018, 11, 20)
    assert result.invoice.payment_terms == "Zahlbar sofort ohne Abzug."
    assert result.invoice.payment_schedule == (
        PaymentTerm(description="Zahlbar sofort ohne Abzug."),
        PaymentTerm(due_date=date(2018, 11, 20)),
        PaymentTerm(due_date=date(2018, 11, 14)),
    )
    assert result.findings == ()


# REQ-003-D158
def test_a_single_payment_term_gives_no_schedule() -> None:
    assert read_invoice(CII).invoice.payment_schedule == ()


# REQ-003-D021
def test_whitespace_around_a_value_is_removed() -> None:
    data = edit(CII, b"<ram:ID>123456XX</ram:ID>", b"<ram:ID>\r\n  123456XX\t </ram:ID>")
    assert read_invoice(data).invoice.number == "123456XX"


# REQ-003-D007
def test_an_element_holding_only_whitespace_is_missing() -> None:
    data = edit(CII, BUYER_REFERENCE, b"<ram:BuyerReference> \r\n\t </ram:BuyerReference>")
    result = read_invoice(data)
    assert result.invoice.buyer_reference is None
    assert result.findings == ()


# REQ-003-D008
def test_a_number_in_exponent_notation_is_missing_with_a_finding(
    selects: Callable[[bytes, str], Element],
) -> None:
    data = edit(CII, GRAND_TOTAL, b"<ram:GrandTotalAmount>1E+2</ram:GrandTotalAmount>")
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.total_with_vat is None
    [finding] = result.findings
    assert (finding.rule, finding.flag) == ("HAFL-VALUE", "error")
    assert "BT-112" in finding.text
    assert "1E+2" in finding.text
    assert selects(data, finding.location).text == "1E+2"


# REQ-003-D008
def test_a_cii_date_in_iso_form_is_missing_with_a_finding() -> None:
    data = edit(
        CII, ISSUE_DATE, b'<udt:DateTimeString format="102">2026-10-30</udt:DateTimeString>'
    )
    result = read_invoice(data)
    assert result.invoice.issue_date is None
    [finding] = result.findings
    assert finding.rule == "HAFL-VALUE"
    assert "BT-2" in finding.text


# REQ-003-D008
@pytest.mark.parametrize(
    ("element", "text"),
    [
        (
            b'<udt:DateTimeString format="610">201604</udt:DateTimeString>',
            """BT-2 is not written as a date with format="102": '201604'; read as missing""",
        ),
        (
            b"<udt:DateTimeString>20160404</udt:DateTimeString>",
            """BT-2 is not written as a date with format="102": '20160404'; read as missing""",
        ),
        (
            b'<udt:DateTimeString format="102">20160231</udt:DateTimeString>',
            "BT-2 is not written as a date in the form YYYYMMDD: '20160231'; read as missing",
        ),
    ],
)
def test_a_cii_date_not_in_format_102_is_missing_with_a_finding(element: bytes, text: str) -> None:
    result = read_invoice(edit(CII, ISSUE_DATE, element))
    assert result.invoice.issue_date is None
    assert [(finding.rule, finding.text) for finding in result.findings] == [("HAFL-VALUE", text)]


# REQ-003-D008, REQ-003-D023
@pytest.mark.parametrize("value", [b"20160404", b"2016-04-04Z", b"2016-4-4"])
def test_a_ubl_date_not_in_iso_form_is_missing_with_a_finding(value: bytes) -> None:
    data = edit(
        UBL,
        b"<cbc:IssueDate>2016-04-04</cbc:IssueDate>",
        b"<cbc:IssueDate>" + value + b"</cbc:IssueDate>",
    )
    result = read_invoice(data)
    assert result.invoice.issue_date is None
    text = (
        f"BT-2 is not written as a date in the form YYYY-MM-DD: {value.decode()!r}; read as missing"
    )
    assert [(finding.rule, finding.text) for finding in result.findings] == [("HAFL-VALUE", text)]


# REQ-003-D005
def test_findings_come_in_document_order() -> None:
    quantity = b'<ram:BilledQuantity unitCode="XPP">1</ram:BilledQuantity>'
    data = CII.replace(quantity, b'<ram:BilledQuantity unitCode="XPP">one</ram:BilledQuantity>', 1)
    data = edit(
        data, ISSUE_DATE, b'<udt:DateTimeString format="102">2016-04-04</udt:DateTimeString>'
    )
    data = edit(data, GRAND_TOTAL, b"<ram:GrandTotalAmount>n/a</ram:GrandTotalAmount>")
    terms = ["BT-2", "BT-129", "BT-112"]
    findings = read_invoice(data).findings
    assert len(findings) == len(terms)
    for finding, term in zip(findings, terms, strict=True):
        assert term in finding.text


# REQ-003-PRS-F003: missing terms


def without(data: bytes, *patterns: bytes) -> bytes:
    """`data` without the first match of each of these patterns."""
    for pattern in patterns:
        data, count = re.subn(pattern, b"", data, count=1, flags=re.S)
        assert count == 1, pattern
    return data


# REQ-003-D226
def test_minimum_and_basic_wl_are_read_with_every_term_they_hold() -> None:
    """KoSIT case 01.01a less what each profile doesn't use, which FeRD's rules confirm."""
    full = read_invoice(CII).invoice
    assert full.seller is not None
    assert full.buyer is not None
    assert full.totals is not None
    line = rb"<ram:IncludedSupplyChainTradeLineItem>.*</ram:IncludedSupplyChainTradeLineItem>"
    basic_wl = without(
        edit(CII, XRECHNUNG_ID, b"urn:factur-x.eu:1p0:basicwl"),
        line,
        rb"<ram:DefinedTradeContact>.*?</ram:DefinedTradeContact>",
        rb"(?<=</ram:Name>)\s*<ram:Description>.*?</ram:Description>",
    )
    seller = replace(full.seller, contact=None, additional_legal_information=None)
    expected = replace(
        full, specification_id="urn:factur-x.eu:1p0:basicwl", lines=(), seller=seller
    )
    minimum = without(
        edit(basic_wl, b"1p0:basicwl", b"1p0:minimum"),
        rb"<ram:IncludedNote>.*?</ram:IncludedNote>",
        rb"<ram:TradingBusinessName>.*?</ram:TradingBusinessName>",
        rb"<ram:PostcodeCode>.*?</ram:CityName>",
        rb"<ram:URIUniversalCommunication>.*?</ram:URIUniversalCommunication>",
        rb"(?<=<ram:BuyerTradeParty>)\s*<ram:ID>.*?</ram:ID>",
        rb"(?<=\[Buyer name\]</ram:Name>)\s*<ram:PostalTradeAddress>.*?"
        rb"</ram:URIUniversalCommunication>",
        rb"<ram:SpecifiedTradeSettlementPaymentMeans>.*?</ram:SpecifiedTradePaymentTerms>",
        rb"<ram:LineTotalAmount>.*?</ram:LineTotalAmount>",
    )
    least = Invoice(
        specification_id="urn:factur-x.eu:1p0:minimum",
        business_process=full.business_process,
        number=full.number,
        issue_date=full.issue_date,
        type_code=full.type_code,
        currency_code=full.currency_code,
        buyer_reference=full.buyer_reference,
        seller=Party(
            name=full.seller.name,
            legal_registration_id=full.seller.legal_registration_id,
            vat_id=full.seller.vat_id,
            country_code=full.seller.country_code,
        ),
        buyer=Party(name=full.buyer.name),
        totals=replace(full.totals, line_net_total=None),
    )
    for data, invoice in ((basic_wl, expected), (minimum, least)):
        result = read_invoice(data)
        assert result.invoice == invoice
        assert result.findings == ()
        assert [f for f in validate(data) if f.flag in ("fatal", "error")] == []


# REQ-003-D164
def test_an_invoice_without_lines_reads_without_findings_and_fails_br_16() -> None:
    """Reading leaves the missing lines missing; the official rules report them."""
    start = CII.index(b"<ram:IncludedSupplyChainTradeLineItem>")
    end = CII.rindex(b"</ram:IncludedSupplyChainTradeLineItem>") + len(
        b"</ram:IncludedSupplyChainTradeLineItem>"
    )
    data = CII[:start] + CII[end:]
    result = read_invoice(data)
    assert result.invoice.lines == ()
    assert result.invoice.number == "123456XX"
    assert result.findings == ()
    assert ("BR-16", "fatal") in {(finding.rule, finding.flag) for finding in validate(data)}


# REQ-003-D165
def test_an_invoice_without_parties_and_totals_reads_without_findings() -> None:
    start = CII.index(b"<ram:ApplicableHeaderTradeAgreement>")
    end = CII.index(b"</ram:ApplicableHeaderTradeAgreement>") + len(
        b"</ram:ApplicableHeaderTradeAgreement>"
    )
    data = CII[:start] + CII[end:]
    start = data.index(b"<ram:SpecifiedTradeSettlementHeaderMonetarySummation>")
    end = data.index(b"</ram:SpecifiedTradeSettlementHeaderMonetarySummation>") + len(
        b"</ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
    )
    result = read_invoice(data[:start] + data[end:])
    assert (result.invoice.seller, result.invoice.buyer, result.invoice.totals) == (
        None,
        None,
        None,
    )
    assert result.findings == ()


# REQ-003-PRS-F006: refusals


# REQ-003-D173
def test_refuses_xml_that_is_not_well_formed() -> None:
    assert "well-formed" in refusal(CII[:-20])


# REQ-003-D173
@pytest.mark.parametrize("prefix", [b"", b"\x00" * 100, b"junk\r\n" * 100])
def test_detects_a_pdf_within_the_first_1024_bytes(prefix: bytes) -> None:
    """Read as a PDF, not as XML; this one is broken (the extra's absence: test_pdf)."""
    assert "isn't a readable PDF" in refusal(prefix + b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n1 0 obj\n")


DECLARATION = b'<?xml version="1.0" encoding="UTF-8"?>'


# REQ-003-D174
# REQ-001-D078
@pytest.mark.parametrize(
    "doctype",
    [
        b"<!DOCTYPE rsm:CrossIndustryInvoice [<!ELEMENT rsm:CrossIndustryInvoice ANY>]>",
        b'<!DOCTYPE rsm:CrossIndustryInvoice [<!ENTITY seller "Example GmbH">]>',
        b'<!DOCTYPE rsm:CrossIndustryInvoice [<!ENTITY seller SYSTEM "file:///etc/passwd">]>',
    ],
    ids=["internal DTD", "entity", "external entity"],
)
def test_refuses_dtds_and_entities(doctype: bytes) -> None:
    data = edit(CII, DECLARATION, DECLARATION + doctype)
    data = (
        edit(data, b"<ram:Name>[Seller name]</ram:Name>", b"<ram:Name>&seller;</ram:Name>")
        if b"ENTITY" in doctype
        else data
    )
    reason = refusal(data)
    assert "DTD" in reason or "entit" in reason


# REQ-003-D174
# REQ-001-D078
def test_refuses_an_entity_expansion() -> None:
    bomb = (
        b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaaaaaaaa">'
        b'<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><x>&b;</x>'
    )
    reason = refusal(bomb)
    assert "DTD" in reason or "entit" in reason


# REQ-003-D175
@pytest.mark.parametrize(
    ("data", "name"),
    [
        (
            b'<rsm:CrossIndustryDocument xmlns:rsm="urn:ferd:CrossIndustryDocument:invoice:1p0"/>',
            "ZUGFeRD 1.0",
        ),
        (
            b'<p:FatturaElettronica versione="FPR12"'
            b' xmlns:p="http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2"/>',
            "FatturaPA",
        ),
    ],
)
def test_refuses_formats_it_does_not_read_by_name(data: bytes, name: str) -> None:
    assert name in refusal(data)


# REQ-003-D175
@pytest.mark.parametrize(
    "data",
    [
        b"<Invoice/>",
        b'<Invoice xmlns="urn:example:other"/>',
        b'<Order xmlns="urn:oasis:names:specification:ubl:schema:xsd:Order-2"/>',
    ],
)
def test_refuses_other_root_elements(data: bytes) -> None:
    assert "root element" in refusal(data)


# REQ-003-D176
# REQ-002-D071
@pytest.mark.parametrize("data", [CII, UBL], ids=["cii", "ubl"])
def test_refuses_another_edition(data: bytes) -> None:
    assert "2026" in refusal(edit(data, XRECHNUNG_ID, OTHER_EDITION))


# REQ-003-D176
# REQ-002-D073, REQ-002-D074, REQ-002-D075, REQ-002-D076
@pytest.mark.parametrize(
    ("data", "written"),
    [
        (
            CII,
            XRECHNUNG_ID + b"</ram:ID></ram:GuidelineSpecifiedDocumentContextParameter>"
            b"<ram:GuidelineSpecifiedDocumentContextParameter><ram:ID>" + OTHER_EDITION,
        ),
        (UBL, XRECHNUNG_ID + b"</cbc:CustomizationID><cbc:CustomizationID>" + OTHER_EDITION),
        (CII, OTHER_EDITION + b"<ram:X/>"),
        (UBL, OTHER_EDITION + b"<cbc:X/>"),
        (CII, b"urn:cen.eu:en16931:<ram:X>2026</ram:X>"),
        (UBL, b"urn:cen.eu:en16931:<cbc:X>2026</cbc:X>"),
        (CII, XRECHNUNG_ID + b"<!--x-->" + OTHER_EDITION),
        (UBL, XRECHNUNG_ID + b"<!--x-->" + OTHER_EDITION),
    ],
    ids=[
        "cii-second",
        "ubl-second",
        "cii-before-an-element",
        "ubl-before-an-element",
        "cii-within-an-element",
        "ubl-within-an-element",
        "cii-after-a-comment",
        "ubl-after-a-comment",
    ],
)
def test_refuses_another_edition_in_any_bt_24_anywhere(data: bytes, written: bytes) -> None:
    """REQ-002-PRS-F009: also where reading leaves the BT-24 out, a second one dropped, one that
    holds an element malformed, and after another identifier, which a comment splits off."""
    reason = refusal(edit(data, XRECHNUNG_ID, written))
    assert "the invoice follows EN 16931-1:2026 (BT-24 'urn:cen.eu:en16931:" in reason


# REQ-002-D078
def test_a_refusal_for_another_edition_quotes_bt_24_shortened() -> None:
    """REQ-002-PRS-F009: BT-24's whole text can be megabytes long."""
    reason = refusal(edit(CII, XRECHNUNG_ID, OTHER_EDITION + b"<ram:X/>" + b"a" * 2_000_000))
    assert "EN 16931-1:2026 (BT-24 'urn:cen.eu:en16931:2026" in reason
    assert len(reason) < 1000


# REQ-002-D079
def test_reads_an_invoice_that_names_no_edition_as_2017() -> None:
    result = read_invoice(edit(CII, XRECHNUNG_ID, b"urn:example:other"))
    assert result.invoice.specification_id == "urn:example:other"
    assert result.invoice.edition is None


# REQ-003-D178
# REQ-001-D091
def test_refuses_input_larger_than_max_size() -> None:
    reason = refusal(CII, max_size=len(CII) - 1)
    assert f"{len(CII) - 1:,}" in reason
    with pytest.raises(InputTooLargeError):
        read_invoice(CII, max_size=len(CII) - 1)


# REQ-001-D092
def test_reads_input_as_large_as_max_size() -> None:
    assert read_invoice(CII, max_size=len(CII)).invoice.number == "123456XX"


# REQ-001-D094
def test_default_max_size_is_100_mib() -> None:
    reason = refusal(b" " * (100 * 1024 * 1024 + 1))
    assert "104,857,600" in reason


# REQ-003-D181
@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\x00",
        b"\xff\xfe<\x00",
        b'<?xml version="1.0" encoding="no-such-encoding"?><x/>',
        b"<x>\xff</x>",
        bytes(range(256)),
    ],
)
def test_refuses_odd_input_with_invoice_read_error_only(data: bytes) -> None:
    refusal(data)


# REQ-003-PRS-F008: reading doesn't validate


# REQ-003-D208
def test_a_wrong_total_reads_as_written_without_findings() -> None:
    data = edit(CII, GRAND_TOTAL, b"<ram:GrandTotalAmount>336.91</ram:GrandTotalAmount>")
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.total_with_vat == Decimal("336.91")
    assert result.findings == ()


# REQ-001-PRS-F004: exact values


# REQ-001-D016
def test_an_amount_keeps_the_digits_as_written() -> None:
    data = edit(CII, GRAND_TOTAL, b"<ram:GrandTotalAmount>336.9000</ram:GrandTotalAmount>")
    totals = read_invoice(data).invoice.totals
    assert totals is not None
    assert str(totals.total_with_vat) == "336.9000"


# REQ-001-D019
@pytest.mark.parametrize("value", ["+336.9", "336.", ".9", "-0.00"])
def test_numbers_in_xs_decimal_form_are_taken(value: str) -> None:
    data = edit(CII, GRAND_TOTAL, f"<ram:GrandTotalAmount>{value}</ram:GrandTotalAmount>".encode())
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.total_with_vat == Decimal(value)
    assert result.findings == ()


# REQ-001-D018
@pytest.mark.parametrize("value", ["1_000", "1E+2", "١٢", "1 000", "1,5", "NaN", "Infinity", "--1"])
def test_numbers_not_in_xs_decimal_form_are_not_taken(value: str) -> None:
    data = edit(CII, GRAND_TOTAL, f"<ram:GrandTotalAmount>{value}</ram:GrandTotalAmount>".encode())
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.total_with_vat is None
    assert [finding.rule for finding in result.findings] == ["HAFL-VALUE"]


# REQ-001-PRS-F005: findings name their business term


# REQ-001-D021
def test_a_malformed_due_date_names_bt_9() -> None:
    [finding] = read_invoice(due_dates("2018-11-20")).findings
    assert finding.rule == "HAFL-VALUE"
    assert "BT-9" in finding.text


# REQ-003-PRS-F002: the choices the review of 2026-10-31 found open

CII_02 = (STANDARD / "02.01a-INVOICE_uncefact.xml").read_bytes()
UBL_02 = (STANDARD / "02.01a-INVOICE_ubl.xml").read_bytes()
SELLER = b"<ram:SellerTradeParty>"
SUMMATION = b"<ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
UBL_SUPPLIER = b"<cac:AccountingSupplierParty>"


# REQ-003-D045
def test_cii_vat_totals_in_one_currency_when_bt_6_equals_bt_5() -> None:
    data = edit(CII_02, b"<ram:TaxCurrencyCode>GBP<", b"<ram:TaxCurrencyCode>EUR<")
    data = edit(
        data,
        b'<ram:TaxTotalAmount currencyID="GBP">2048.44<',
        b'<ram:TaxTotalAmount currencyID="EUR">2048.45<',
    )
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("2048.44")
    assert result.invoice.totals.vat_total_in_tax_currency == Decimal("2048.45")
    assert result.findings == ()


# REQ-003-D045
def test_ubl_vat_totals_in_one_currency_when_bt_6_equals_bt_5() -> None:
    data = edit(UBL_02, b"<cbc:TaxCurrencyCode>GBP<", b"<cbc:TaxCurrencyCode>EUR<")
    data = edit(
        data,
        b'<cbc:TaxAmount currencyID="GBP">2048.44<',
        b'<cbc:TaxAmount currencyID="EUR">2048.45<',
    )
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("2048.44")
    assert result.invoice.totals.vat_total_in_tax_currency == Decimal("2048.45")
    assert len(result.invoice.vat_breakdown) == 2
    assert result.findings == ()


# REQ-003-D029
def test_a_group_is_read_from_the_first_element_holding_a_value() -> None:
    cii = read_invoice(
        edit(CII, SELLER, b"<ram:SellerTradeParty> </ram:SellerTradeParty>" + SELLER)
    )
    empty_ubl = UBL_SUPPLIER + b"<cac:Party/></cac:AccountingSupplierParty>"
    ubl = read_invoice(edit(UBL, UBL_SUPPLIER, empty_ubl + UBL_SUPPLIER))
    for result in (cii, ubl):
        assert result.invoice.seller is not None
        assert result.invoice.seller.name == "[Seller name]"
        assert result.findings == ()


# REQ-003-D029
def test_a_second_group_holding_values_is_dropped_with_a_finding(
    xpath: Callable[[str], str],
) -> None:
    second = b"<ram:SellerTradeParty><ram:Name>Example GmbH</ram:Name></ram:SellerTradeParty>"
    data = edit(CII, b"<ram:BuyerTradeParty>", second + b"<ram:BuyerTradeParty>")
    data = edit(
        data,
        SUMMATION,
        SUMMATION + b"<ram:GrandTotalAmount>1</ram:GrandTotalAmount>"
        b"</ram:SpecifiedTradeSettlementHeaderMonetarySummation>" + SUMMATION,
    )
    result = read_invoice(data)
    assert result.invoice.seller is not None
    assert result.invoice.seller.name == "[Seller name]"
    assert result.invoice.totals is not None
    assert result.invoice.totals.total_with_vat == Decimal(1)
    assert [(f.rule, f.text.split()[0], f.location.rsplit("/", 1)[1]) for f in result.findings] == [
        ("HAFL-DROPPED", "BG-4", xpath("ram:SellerTradeParty[2]")),
        ("HAFL-DROPPED", "BG-22", xpath("ram:SpecifiedTradeSettlementHeaderMonetarySummation[2]")),
    ]


# REQ-003-D050
def test_ubl_breakdown_without_a_vat_total() -> None:
    # The total's TaxAmount comes first; its subtotal repeats it.
    data = UBL.replace(UBL_TAX_AMOUNT, b'<cbc:TaxAmount currencyID="EUR"> </cbc:TaxAmount>', 1)
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total is None
    assert [vat.category_code for vat in result.invoice.vat_breakdown] == ["S"]
    assert result.findings == ()


# REQ-003-D044
def test_ubl_breakdown_of_another_tax_total_is_dropped_with_a_finding(
    xpath: Callable[[str], str],
) -> None:
    other = (
        b'<cac:TaxTotal><cbc:TaxAmount currencyID="GBP">1</cbc:TaxAmount><cac:TaxSubtotal>'
        b'<cbc:TaxableAmount currencyID="GBP">1</cbc:TaxableAmount>'
        b'<cbc:TaxAmount currencyID="GBP">1</cbc:TaxAmount>'
        b"<cac:TaxCategory><cbc:ID>S</cbc:ID></cac:TaxCategory>"
        b"</cac:TaxSubtotal></cac:TaxTotal>"
    )
    result = read_invoice(edit(UBL, b"</cac:TaxTotal>", b"</cac:TaxTotal>" + other))
    assert len(result.invoice.vat_breakdown) == 1
    assert [(f.rule, f.text.split()[0], f.location.rsplit("/", 1)[1]) for f in result.findings] == [
        ("HAFL-DROPPED", "BT-110", xpath("cbc:TaxAmount")),
        ("HAFL-DROPPED", "BG-23", xpath("cac:TaxSubtotal")),
    ]


# REQ-003-D062
def test_a_location_indexes_the_step_that_repeats(
    xpath: Callable[[str], str], selects: Callable[[bytes, str], Element]
) -> None:
    registration = (
        b'<ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">DE 987654321</ram:ID>'
        b"</ram:SpecifiedTaxRegistration>"
    )
    data = edit(
        CII,
        b"</ram:SpecifiedTaxRegistration>\r\n            </ram:SellerTradeParty>",
        b"</ram:SpecifiedTaxRegistration>" + registration + b"</ram:SellerTradeParty>",
    )
    [finding] = read_invoice(data).findings
    assert finding.location.endswith(
        xpath("ram:SellerTradeParty/ram:SpecifiedTaxRegistration[2]/ram:ID")
    )
    assert selects(data, finding.location).text == "DE 987654321"


# REQ-003-D180
def test_pdf_header_in_xml_text_is_not_a_pdf() -> None:
    data = edit(
        CII, b"<rsm:ExchangedDocumentContext>", b"<!-- %PDF-1.7 --><rsm:ExchangedDocumentContext>"
    )
    assert read_invoice(data).invoice.number == "123456XX"


# The second review of 2026-11-01

CII_LINE_TAX = (
    b"<ram:ApplicableTradeTax>\r\n                    <ram:TypeCode>VAT</ram:TypeCode>\r\n"
    b"                    <ram:CategoryCode>S</ram:CategoryCode>"
)
UBL_SELLER_ENTITY = b"<cac:PartyLegalEntity>\r\n                <cbc:RegistrationName>[Seller name]"


# REQ-003-D062
def test_a_lines_vat_information_comes_from_one_element() -> None:
    """REQ-003-PRS-F002: a second BG-30 doesn't lend its rate to the first."""
    exempt = (
        b"<ram:ApplicableTradeTax><ram:TypeCode>VAT</ram:TypeCode>"
        b"<ram:CategoryCode>E</ram:CategoryCode></ram:ApplicableTradeTax>"
    )
    data = CII.replace(CII_LINE_TAX, exempt + CII_LINE_TAX, 1)
    result = read_invoice(data)
    line = result.invoice.lines[0]
    assert (line.vat_category_code, line.vat_rate) == ("E", None)
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-DROPPED", "BG-30")]


# REQ-003-D062
def test_a_second_bg_30_is_left_out_alike_in_cii_and_ubl() -> None:
    """REQ-003-PRS-F002: both readers keep the first group the model holds once."""
    cii_exempt = (
        b"<ram:ApplicableTradeTax><ram:TypeCode>VAT</ram:TypeCode>"
        b"<ram:CategoryCode>E</ram:CategoryCode></ram:ApplicableTradeTax>"
    )
    ubl_exempt = (
        b"<cac:ClassifiedTaxCategory><cbc:ID>E</cbc:ID>"
        b"<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:ClassifiedTaxCategory>"
    )
    cii = read_invoice(CII.replace(CII_LINE_TAX, cii_exempt + CII_LINE_TAX, 1))
    ubl_tax = b"<cac:ClassifiedTaxCategory>"
    ubl = read_invoice(UBL.replace(ubl_tax, ubl_exempt + ubl_tax, 1))
    assert cii.invoice.lines[0].vat_category_code == ubl.invoice.lines[0].vat_category_code == "E"
    assert [f.text for f in cii.findings] == [f.text for f in ubl.findings]
    assert [f.text for f in cii.findings] == ["BG-30 appears more than once; this one is left out"]


# REQ-003-D062, REQ-003-D076
def test_a_partys_legal_entity_comes_from_one_element() -> None:
    other = (
        b"<cac:PartyLegalEntity><cbc:RegistrationName>Other AG</cbc:RegistrationName>"
        b"<cbc:CompanyID>HRB 1</cbc:CompanyID></cac:PartyLegalEntity>"
    )
    first = (
        b"<cac:PartyLegalEntity><cbc:RegistrationName>Example GmbH</cbc:RegistrationName>"
        b"</cac:PartyLegalEntity>"
    )
    result = read_invoice(edit(UBL, UBL_SELLER_ENTITY, first + other + UBL_SELLER_ENTITY))
    assert result.invoice.seller is not None
    assert (result.invoice.seller.name, result.invoice.seller.legal_registration_id) == (
        "Example GmbH",
        None,
    )
    assert result.invoice.seller.additional_legal_information is None
    assert {f.rule for f in result.findings} == {"HAFL-DROPPED"}


def without_document_totals(data: bytes) -> bytes:
    start, end = data.index(b"<cac:LegalMonetaryTotal>"), data.index(b"</cac:LegalMonetaryTotal>")
    return data[:start] + data[end + len(b"</cac:LegalMonetaryTotal>") :]


# REQ-003-D041
def test_ubl_vat_totals_without_document_totals() -> None:
    result = read_invoice(without_document_totals(UBL))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert result.findings == ()


# REQ-003-D041
def test_ubl_vat_totals_in_two_currencies_without_document_totals() -> None:
    data = edit(
        UBL_02,
        b'<cbc:TaxAmount currencyID="GBP">2048.44<',
        b'<cbc:TaxAmount currencyID="GBP">1750.00<',
    )
    result = read_invoice(without_document_totals(data))
    assert result.invoice.totals is not None
    totals = result.invoice.totals
    assert (totals.vat_total, totals.vat_total_in_tax_currency) == (
        Decimal("2048.44"),
        Decimal("1750.00"),
    )
    assert result.findings == ()


# REQ-003-D041
def test_ubl_breakdown_without_a_vat_total_after_the_tax_currencys() -> None:
    """The VAT accounting currency's total comes first, and the invoice currency's holds no
    value: the one holding subtotals still gives the VAT breakdown."""
    gbp = re.compile(
        rb'\s*<cac:TaxTotal>\s*<cbc:TaxAmount currencyID="GBP">2048.44</cbc:TaxAmount>\s*'
        rb"</cac:TaxTotal>"
    )
    found = gbp.search(UBL_02)
    assert found is not None
    data = UBL_02[: found.start()] + UBL_02[found.end() :]
    data = edit(data, UBL_TAX_TOTAL_START, found.group().strip() + UBL_TAX_TOTAL_START)
    data, count = re.subn(
        rb'<cbc:TaxAmount currencyID="EUR">2048.44</cbc:TaxAmount>(\s*<cac:TaxSubtotal>)',
        rb'<cbc:TaxAmount currencyID="EUR"> </cbc:TaxAmount>\1',
        data,
    )
    assert count == 1
    result = read_invoice(without_document_totals(data))
    assert result.invoice.totals is not None
    totals = result.invoice.totals
    assert (totals.vat_total, totals.vat_total_in_tax_currency) == (None, Decimal("2048.44"))
    assert [vat.category_code for vat in result.invoice.vat_breakdown] == ["S", "E"]
    assert result.findings == ()


# REQ-003-D019
@pytest.mark.parametrize(
    ("data", "old", "new"),
    [
        (
            CII,
            b'<ram:BilledQuantity unitCode="XPP">1</ram:BilledQuantity>',
            b'<ram:BilledQuantity unitCode="XPP"></ram:BilledQuantity>',
        ),
        (
            UBL,
            b'<cbc:InvoicedQuantity unitCode="XPP">1</cbc:InvoicedQuantity>',
            b'<cbc:InvoicedQuantity unitCode="XPP"></cbc:InvoicedQuantity>',
        ),
    ],
    ids=["cii", "ubl"],
)
def test_the_unit_of_an_empty_quantity_is_read(data: bytes, old: bytes, new: bytes) -> None:
    line = read_invoice(data.replace(old, new, 1)).invoice.lines[0]
    assert (line.quantity, line.unit_code) == (None, "XPP")


def test_a_value_holding_elements_is_malformed() -> None:
    data = edit(CII, b"<ram:ID>123456XX</ram:ID>", b"<ram:ID>123<b/>456XX</ram:ID>")
    result = read_invoice(data)
    assert result.invoice.number is None
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-VALUE", "BT-1")]


# REQ-002-D077
@pytest.mark.parametrize("data", [CII, UBL], ids=["cii", "ubl"])
def test_any_year_after_the_prefix_is_an_edition(data: bytes) -> None:
    reason = refusal(data.replace(XRECHNUNG_ID, b"urn:cen.eu:en16931:2026-01#compliant#x", 1))
    assert "2026" in reason


# REQ-003-D033
def test_a_vat_total_without_currency_is_bt_110_also_without_bt_5() -> None:
    data = edit(CII, b"<ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>", b"")
    data = edit(data, TAX_TOTAL, b"<ram:TaxTotalAmount>22.04</ram:TaxTotalAmount>")
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert result.findings == ()


# REQ-003-D032
@pytest.mark.parametrize("syntax", ["cii", "ubl"])
def test_vat_totals_in_two_currencies_keep_their_values(syntax: str) -> None:
    """The official files give both totals the same number; here they differ."""
    if syntax == "cii":
        old, new = b'currencyID="GBP">2048.44<', b'currencyID="GBP">1702.13<'
        data = edit(CII_02, old, new)
    else:
        data = edit(
            UBL_02,
            b'<cbc:TaxAmount currencyID="GBP">2048.44<',
            b'<cbc:TaxAmount currencyID="GBP">1702.13<',
        )
    totals = read_invoice(data).invoice.totals
    assert totals is not None
    assert (totals.vat_total, totals.vat_total_in_tax_currency) == (
        Decimal("2048.44"),
        Decimal("1702.13"),
    )


# REQ-001-D016
def test_ubl_keeps_the_digits_as_written() -> None:
    data = edit(
        UBL,
        b'<cbc:TaxInclusiveAmount currencyID="EUR">336.9<',
        b'<cbc:TaxInclusiveAmount currencyID="EUR">336.900<',
    )
    totals = read_invoice(data).invoice.totals
    assert totals is not None
    assert str(totals.total_with_vat) == "336.900"


# REQ-003-D029
def test_ubl_repeated_groups_are_dropped_with_findings_in_document_order() -> None:
    totals = (
        b'<cac:LegalMonetaryTotal><cbc:PayableAmount currencyID="EUR">1</cbc:PayableAmount>'
        b"</cac:LegalMonetaryTotal>"
    )
    buyer = (
        b"<cac:AccountingCustomerParty><cac:Party><cac:PartyLegalEntity>"
        b"<cbc:RegistrationName>Other AG</cbc:RegistrationName>"
        b"</cac:PartyLegalEntity></cac:Party></cac:AccountingCustomerParty>"
    )
    data = edit(UBL, b"<cac:LegalMonetaryTotal>", totals + b"<cac:LegalMonetaryTotal>")
    data = edit(data, b"<cac:AccountingCustomerParty>", buyer + b"<cac:AccountingCustomerParty>")
    result = read_invoice(data)
    assert result.invoice.buyer is not None
    assert result.invoice.buyer.name == "Other AG"
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [
        ("HAFL-DROPPED", "BG-7"),
        ("HAFL-DROPPED", "BG-22"),
    ]


def test_a_ubl_credit_notes_due_date() -> None:
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    data = edit(
        note,
        b"<cac:PaymentMeans>",
        b"<cac:PaymentMeans><cbc:PaymentDueDate>2019-10-23</cbc:PaymentDueDate>",
    )
    assert read_invoice(data).invoice.due_date == date(2019, 10, 23)


# The third review of 2026-11-01

CII_HEADER_TAX = b"<ram:ApplicableHeaderTradeSettlement>"
OTHER_TAX = (
    b"<ram:ApplicableTradeTax><ram:CalculatedAmount>1.04</ram:CalculatedAmount>"
    b"<ram:TypeCode>AAA</ram:TypeCode><ram:CategoryCode>S</ram:CategoryCode>"
    b"<ram:RateApplicablePercent>2.00</ram:RateApplicablePercent></ram:ApplicableTradeTax>"
)


# REQ-003-D009
def test_a_tax_other_than_vat_gives_no_lines_vat_information() -> None:
    """REQ-003-PRS-F002: Factur-X EXTENDED allows other taxes beside VAT."""
    result = read_invoice(CII.replace(CII_LINE_TAX, OTHER_TAX + CII_LINE_TAX, 1))
    line = result.invoice.lines[0]
    assert (line.vat_category_code, line.vat_rate) == ("S", Decimal(7))
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-DROPPED", "BG-30")]


# REQ-003-D024
def test_a_tax_other_than_vat_gives_no_vat_breakdown() -> None:
    settlement = CII.index(CII_HEADER_TAX) + len(CII_HEADER_TAX)
    tax = CII.index(b"<ram:ApplicableTradeTax>", settlement)
    result = read_invoice(CII[:tax] + OTHER_TAX + CII[tax:])
    assert [(vat.category_code, vat.rate) for vat in result.invoice.vat_breakdown] == [
        ("S", Decimal(7))
    ]
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-DROPPED", "BG-23")]


# A UBL invoice's taxes other than VAT, which CEN's rules reject (REQ-003-PRS-F002).
UBL_SUBTOTAL = UBL[
    UBL.index(b"<cac:TaxSubtotal>") : UBL.index(b"</cac:TaxSubtotal>") + len(b"</cac:TaxSubtotal>")
]
UBL_LINE_TAX = UBL[
    UBL.index(b"<cac:ClassifiedTaxCategory>") : UBL.index(b"</cac:ClassifiedTaxCategory>")
    + len(b"</cac:ClassifiedTaxCategory>")
]
GST_CATEGORY = (
    b"<cbc:ID>S</cbc:ID><cbc:Percent>10</cbc:Percent>"
    b"<cac:TaxScheme><cbc:ID>GST</cbc:ID></cac:TaxScheme>"
)
GST_SUBTOTAL = (
    b'<cac:TaxSubtotal><cbc:TaxableAmount currencyID="EUR">314.86</cbc:TaxableAmount>'
    b'<cbc:TaxAmount currencyID="EUR">31.49</cbc:TaxAmount>'
    b"<cac:TaxCategory>" + GST_CATEGORY + b"</cac:TaxCategory></cac:TaxSubtotal>"
)
GST_LINE_TAX = b"<cac:ClassifiedTaxCategory>" + GST_CATEGORY + b"</cac:ClassifiedTaxCategory>"
GST_TAX_TOTAL = (
    b'<cac:TaxTotal><cbc:TaxAmount currencyID="EUR">31.49</cbc:TaxAmount>'
    + GST_SUBTOTAL
    + b"</cac:TaxTotal>"
)


MIXED_TAX_AMOUNT = b'<cbc:TaxAmount currencyID="EUR">53.53</cbc:TaxAmount>'
MAY_INCLUDE = "; BT-110, its cac:TaxTotal's cbc:TaxAmount, may include it"


# REQ-003-D012
@pytest.mark.parametrize(
    ("subtotals", "position"),
    [(UBL_SUBTOTAL + GST_SUBTOTAL, 2), (GST_SUBTOTAL + UBL_SUBTOTAL, 1)],
    ids=["after", "before"],
)
def test_a_ubl_vat_breakdown_entry_of_another_tax_is_left_out(
    subtotals: bytes, position: int, xpath: Callable[[str], str]
) -> None:
    """The `cac:TaxTotal`'s amount, which includes the other tax, is BT-110 as it is."""
    # The total's TaxAmount comes first; its subtotal repeats it.
    data = edit(UBL, UBL_SUBTOTAL, subtotals).replace(UBL_TAX_AMOUNT, MIXED_TAX_AMOUNT, 1)
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("53.53")
    assert [(vat.category_code, vat.rate) for vat in result.invoice.vat_breakdown] == [
        ("S", Decimal(7))
    ]
    assert [(f.rule, f.text, f.location) for f in result.findings] == [
        (
            "HAFL-DROPPED",
            f"BG-23 of a tax other than VAT (GST) is left out{MAY_INCLUDE}",
            xpath(f"/ubl:Invoice/cac:TaxTotal/cac:TaxSubtotal[{position}]"),
        )
    ]


# REQ-003-D012
@pytest.mark.parametrize(
    ("categories", "expected"),
    [(GST_LINE_TAX + UBL_LINE_TAX, ("S", Decimal(7))), (GST_LINE_TAX, (None, None))],
    ids=["before-vat", "alone"],
)
def test_a_ubl_lines_vat_category_of_another_tax_is_left_out(
    categories: bytes, expected: tuple[str | None, Decimal | None]
) -> None:
    result = read_invoice(UBL.replace(UBL_LINE_TAX, categories, 1))
    line = result.invoice.lines[0]
    assert (line.vat_category_code, line.vat_rate) == expected
    assert [(f.rule, f.text) for f in result.findings] == [
        ("HAFL-DROPPED", "BG-30 of a tax other than VAT (GST) is left out")
    ]


# REQ-003-D013
@pytest.mark.parametrize(
    ("old", "new", "position"),
    [
        (UBL_TAX_TOTAL_START, GST_TAX_TOTAL + UBL_TAX_TOTAL_START, 1),
        (b"</cac:TaxTotal>", b"</cac:TaxTotal>" + GST_TAX_TOTAL, 2),
    ],
    ids=["before", "after"],
)
def test_a_ubl_tax_total_of_another_tax_gives_no_vat_total(
    old: bytes, new: bytes, position: int, xpath: Callable[[str], str]
) -> None:
    """The `cac:TaxTotal` of VAT gives BT-110 and the VAT breakdown, wherever the other is."""
    result = read_invoice(edit(UBL, old, new))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert [(vat.category_code, vat.rate) for vat in result.invoice.vat_breakdown] == [
        ("S", Decimal(7))
    ]
    assert [(f.rule, f.text, f.location) for f in result.findings] == [
        (
            "HAFL-DROPPED",
            "cac:TaxTotal of a tax other than VAT (GST) is left out",
            xpath(f"/ubl:Invoice/cac:TaxTotal[{position}]"),
        )
    ]


# REQ-003-D013
def test_a_ubl_tax_total_of_another_tax_alone_gives_none() -> None:
    result = read_invoice(edit(UBL, UBL_SUBTOTAL, GST_SUBTOTAL))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total is None
    assert result.invoice.vat_breakdown == ()
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [
        ("HAFL-DROPPED", "cac:TaxTotal")
    ]


LINE_START = b"<ram:IncludedSupplyChainTradeLineItem>"
LINE_END = b"</ram:IncludedSupplyChainTradeLineItem>"
FIRST_LINE_ID = b"<ram:LineID>Zeitschrift [...]</ram:LineID>"
EXTENDED_ID = b"urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended"


def with_sub_lines(data: bytes) -> bytes:
    """`data` whose first line is a `DETAIL` line of a `GROUP` line before it, followed by lines
    of the subtypes `INFORMATION`, empty and ` DETAIL `."""
    start = data.index(LINE_START)
    end = data.index(LINE_END, start) + len(LINE_END)
    line = data[start:end]

    def subtype(line_id: bytes, value: bytes) -> bytes:
        code = b"<ram:LineStatusReasonCode>" + value + b"</ram:LineStatusReasonCode>"
        return edit(line, FIRST_LINE_ID, b"<ram:LineID>" + line_id + b"</ram:LineID>" + code)

    detail = edit(
        line,
        FIRST_LINE_ID,
        FIRST_LINE_ID
        + b"<ram:ParentLineID>G</ram:ParentLineID>"
        + b"<ram:LineStatusReasonCode>DETAIL</ram:LineStatusReasonCode>",
    )
    others = subtype(b"I", b"INFORMATION") + subtype(b"E", b"") + subtype(b"S", b" DETAIL ")
    return data[:start] + subtype(b"G", b"GROUP") + detail + others + data[end:]


def with_logistics_charge(data: bytes, *, tax: bytes = b"") -> bytes:
    charge = (
        b"<ram:SpecifiedLogisticsServiceCharge><ram:Description>Fracht</ram:Description>"
        b"<ram:AppliedAmount>5.00</ram:AppliedAmount>"
        + tax
        + b"</ram:SpecifiedLogisticsServiceCharge>"
    )
    return edit(data, SUMMATION, charge + SUMMATION)


# REQ-003-D151, REQ-003-D153
def test_an_extended_line_that_isn_t_detail_is_left_out() -> None:
    """REQ-003-PRS-F015: FeRD's EXTENDED rules count only lines without a subtype or of the
    subtype `DETAIL`, compared as written, in the totals."""
    extended = edit(CII, XRECHNUNG_ID, EXTENDED_ID)
    result = read_invoice(with_sub_lines(extended))
    assert result.invoice.lines == read_invoice(extended).invoice.lines
    assert [(f.rule, f.terms) for f in result.findings] == [("HAFL-DROPPED", ("BG-25",))] * 4
    texts = [f.text for f in result.findings]
    for text, line_id, value in zip(
        texts, ("G", "I", "E", "S"), ("GROUP", "INFORMATION", "", " DETAIL "), strict=True
    ):
        assert f"BT-126 {line_id!r}" in text
        assert f"subtype {value!r}" in text


# REQ-003-D151, REQ-003-D154
def test_an_extended_logistics_service_charge_is_read() -> None:
    """REQ-003-PRS-F015: EXTENDED counts it in the totals and the VAT breakdown."""
    extended = edit(CII, XRECHNUNG_ID, EXTENDED_ID)
    tax = (
        b"<ram:AppliedTradeTax><ram:TypeCode>VAT</ram:TypeCode>"
        b"<ram:CategoryCode>S</ram:CategoryCode>"
        b"<ram:RateApplicablePercent>19.00</ram:RateApplicablePercent></ram:AppliedTradeTax>"
    )
    other = tax.replace(b">VAT<", b">AAA<")
    result = read_invoice(with_logistics_charge(extended, tax=other + tax))
    assert result.invoice == replace(
        read_invoice(extended).invoice,
        logistics_charges=(
            LogisticsCharge(
                description="Fracht",
                amount=Decimal("5.00"),
                vat_category_code="S",
                vat_rate=Decimal("19.00"),
            ),
        ),
    )
    assert [(f.rule, f.terms) for f in result.findings] == [("HAFL-DROPPED", ("BT-X-273-00",))]


# REQ-003-D155
def test_a_padded_bt_24_of_extended_is_read_as_extended() -> None:
    """REQ-003-PRS-F015: the profile is the one of the BT-24 read; validation, which takes BT-24
    as written, reports it."""
    extended = edit(CII, XRECHNUNG_ID, EXTENDED_ID)
    data = with_logistics_charge(with_sub_lines(extended))
    padded = edit(data, EXTENDED_ID, b" " + EXTENDED_ID + b" ")
    assert read_invoice(padded) == read_invoice(data)
    assert len(read_invoice(padded).invoice.logistics_charges) == 1
    assert "HAFL-PROFILE" in {finding.rule for finding in validate(padded)}
    assert "HAFL-PROFILE" not in {finding.rule for finding in validate(data)}


# REQ-003-D152
def test_sub_lines_and_logistics_charges_of_another_profile_are_read_as_before() -> None:
    """REQ-003-PRS-F015: CEN's rules count every line and no logistics service charge."""
    result = read_invoice(with_logistics_charge(with_sub_lines(CII)))
    assert len(result.invoice.lines) == len(read_invoice(CII).invoice.lines) + 4
    assert result.invoice.logistics_charges == ()
    assert result.findings == ()


# REQ-003-D040
def test_a_ubl_tax_total_holding_subtotals_gives_bt_110_before_one_holding_none(
    xpath: Callable[[str], str],
) -> None:
    """The VAT breakdown is BT-110's (PEPPOL-EN16931-R053), so a total without subtotals before
    it doesn't take BT-110 and leave the breakdown out."""
    without = b'<cac:TaxTotal><cbc:TaxAmount currencyID="EUR">31.49</cbc:TaxAmount></cac:TaxTotal>'
    result = read_invoice(edit(UBL, UBL_TAX_TOTAL_START, without + UBL_TAX_TOTAL_START))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert [(vat.category_code, vat.rate) for vat in result.invoice.vat_breakdown] == [
        ("S", Decimal(7))
    ]
    assert [(f.rule, f.text, f.location) for f in result.findings] == [
        (
            "HAFL-DROPPED",
            "BT-110 appears more than once; this one is left out: '31.49'",
            xpath("/ubl:Invoice/cac:TaxTotal[1]/cbc:TaxAmount"),
        )
    ]


# REQ-003-D014
@pytest.mark.parametrize(
    ("data", "old", "new", "term"),
    [
        (
            CII,
            TAX_TOTAL,
            b'<ram:TaxTotalAmount currencyID="EUR">1<b/>22.04</ram:TaxTotalAmount>',
            "BT-110",
        ),
        (
            UBL,
            UBL_TAX_AMOUNT,
            b'<cbc:TaxAmount currencyID="EUR">1<b/>22.04</cbc:TaxAmount>',
            "BT-110",
        ),
        (
            CII,
            b'<ram:ID schemeID="VA">DE 123456789</ram:ID>',
            b'<ram:ID schemeID="VA">DE<b/> 123456789</ram:ID>',
            "BT-31",
        ),
        (
            UBL,
            b"<cbc:CompanyID>DE 123456789</cbc:CompanyID>",
            b"<cbc:CompanyID>DE<b/> 123456789</cbc:CompanyID>",
            "BT-31",
        ),
        (UBL, b"<cbc:Note>#ADU#Es gelten", b"<cbc:Note>#ADU#Es <b/>gelten", "BT-22"),
    ],
    ids=["cii-bt-110", "ubl-bt-110", "cii-bt-31", "ubl-bt-31", "ubl-note"],
)
def test_every_value_holding_elements_is_malformed(
    data: bytes, old: bytes, new: bytes, term: str
) -> None:
    assert old in data
    result = read_invoice(data.replace(old, new, 1))
    invoice = result.invoice
    assert invoice.totals is not None
    assert invoice.seller is not None
    value = {
        "BT-110": invoice.totals.vat_total,
        "BT-31": invoice.seller.vat_id,
        "BT-22": next((n for n in invoice.notes if n.subject_code == "ADU"), None),
    }[term]
    assert value is None
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-VALUE", term)]


# REQ-002-D022
@pytest.mark.parametrize(
    ("syntax", "name"),
    [("uncefact", b"ram:Name"), ("ubl", b"cbc:Name")],
    ids=["cii", "ubl"],
)
def test_a_value_after_an_element_is_malformed(
    syntax: str, name: bytes, selects: Callable[[bytes, str], Element]
) -> None:
    """BG-10 holding its name only after an element is a malformed value, not an empty group
    (REQ-003-PRS-F002)."""
    payee = b"VSB - Verlagsservice Braunschweig GmbH"
    data = (STANDARD / f"01.02a-INVOICE_{syntax}.xml").read_bytes()
    data = edit(
        data, b"<%s>%s</%s>" % (name, payee, name), b"<%s><b/>%s</%s>" % (name, payee, name)
    )
    result = read_invoice(data)
    assert result.invoice.payee is None
    [finding] = result.findings
    assert (finding.rule, finding.text.split()[0]) == ("HAFL-VALUE", "BT-59")
    assert selects(data, finding.location).tag.endswith("}Name")


# REQ-003-D051
def test_ubl_reads_the_first_tax_amount_holding_a_value() -> None:
    empty = b'<cbc:TaxAmount currencyID="EUR"/>'
    result = read_invoice(UBL.replace(UBL_TAX_AMOUNT, empty + UBL_TAX_AMOUNT, 1))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert result.findings == ()


# REQ-003-D051
def test_ubl_reads_the_tax_amount_its_tax_total_was_chosen_by(
    selects: Callable[[bytes, str], Element],
) -> None:
    """A first `cbc:TaxAmount` holding an element is missing with its finding; BT-110 is the
    well-formed one after it, by which its `cac:TaxTotal` was chosen (REQ-003-PRS-F010)."""
    malformed = b'<cbc:TaxAmount currencyID="EUR">99.99<cbc:Note>x</cbc:Note></cbc:TaxAmount>'
    data = UBL.replace(UBL_TAX_AMOUNT, malformed + UBL_TAX_AMOUNT, 1)
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    [finding] = result.findings
    assert finding.rule == "HAFL-VALUE"
    assert selects(data, finding.location).text == "99.99"


# REQ-003-D051
def test_ubl_drops_a_second_tax_amount_of_one_tax_total(
    selects: Callable[[bytes, str], Element],
) -> None:
    second = b'<cbc:TaxAmount currencyID="EUR">99.99</cbc:TaxAmount>'
    data = UBL.replace(UBL_TAX_AMOUNT, UBL_TAX_AMOUNT + second, 1)
    result = read_invoice(data)
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    [finding] = result.findings
    assert finding.rule == "HAFL-DROPPED"
    assert selects(data, finding.location).text == "99.99"


@pytest.mark.parametrize(
    ("old", "new", "vat_id", "findings"),
    [
        (
            b"<cbc:CompanyID>DE 123456789</cbc:CompanyID>",
            b"<cbc:CompanyID/><cbc:CompanyID>DE 123456789</cbc:CompanyID>",
            "DE 123456789",
            [],
        ),
        (
            b"<cbc:CompanyID>DE 123456789</cbc:CompanyID>",
            b"<cbc:CompanyID>DE 123456789</cbc:CompanyID><cbc:CompanyID>DE 1</cbc:CompanyID>",
            "DE 123456789",
            [("HAFL-DROPPED", "BT-31")],
        ),
        (
            b"<cac:TaxScheme>\r\n                    <cbc:ID>VAT</cbc:ID>",
            b"<cac:TaxScheme><cbc:ID/><cbc:ID>VAT</cbc:ID>",
            "DE 123456789",
            [],
        ),
    ],
    ids=["empty-first", "second-value", "empty-scheme-first"],
)
def test_ubl_vat_identifier_from_the_first_value(
    old: bytes, new: bytes, vat_id: str, findings: list[tuple[str, str]]
) -> None:
    result = read_invoice(UBL.replace(old, new, 1))
    assert result.invoice.seller is not None
    assert result.invoice.seller.vat_id == vat_id
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == findings


# REQ-003-D016
@pytest.mark.parametrize(
    ("data", "old", "new"),
    [
        (
            CII,
            b"<ram:IncludedSupplyChainTradeLineItem>",
            b"<ram:IncludedSupplyChainTradeLineItem/><ram:IncludedSupplyChainTradeLineItem>",
        ),
        (UBL, b"<cac:InvoiceLine>", b"<cac:InvoiceLine> </cac:InvoiceLine><cac:InvoiceLine>"),
    ],
    ids=["cii", "ubl"],
)
def test_an_empty_invoice_line_is_missing(data: bytes, old: bytes, new: bytes) -> None:
    result = read_invoice(data.replace(old, new, 1))
    assert len(result.invoice.lines) == len(read_invoice(data).invoice.lines)
    assert result.findings == ()


# REQ-003-D022
def test_an_empty_vat_breakdown_is_missing() -> None:
    settlement = CII.index(CII_HEADER_TAX) + len(CII_HEADER_TAX)
    tax = CII.index(b"<ram:ApplicableTradeTax>", settlement)
    result = read_invoice(CII[:tax] + b"<ram:ApplicableTradeTax/>" + CII[tax:])
    assert len(result.invoice.vat_breakdown) == 1
    assert result.findings == ()


# REQ-003-D062
@pytest.mark.parametrize(
    ("data", "old", "new", "term"),
    [
        (
            CII,
            b"</ram:PostalTradeAddress>",
            b"</ram:PostalTradeAddress><ram:PostalTradeAddress><ram:CountryID>FR</ram:CountryID>"
            b"</ram:PostalTradeAddress>",
            "BG-5",
        ),
        (
            CII,
            b"</ram:SpecifiedLegalOrganization>",
            b"</ram:SpecifiedLegalOrganization><ram:SpecifiedLegalOrganization><ram:ID>HRB 1"
            b"</ram:ID></ram:SpecifiedLegalOrganization>",
            "BT-30,",
        ),
        (
            UBL,
            b"</cac:PostalAddress>",
            b"</cac:PostalAddress><cac:PostalAddress><cac:Country><cbc:IdentificationCode>FR"
            b"</cbc:IdentificationCode></cac:Country></cac:PostalAddress>",
            "BG-5",
        ),
        (
            UBL,
            b"</cac:Item>",
            b"</cac:Item><cac:Item><cbc:Name>Other item</cbc:Name></cac:Item>",
            "BG-31",
        ),
        (
            CII,
            b"</ram:SpecifiedTradeProduct>",
            b"</ram:SpecifiedTradeProduct><ram:SpecifiedTradeProduct><ram:Name>Other item"
            b"</ram:Name></ram:SpecifiedTradeProduct>",
            "BG-31",
        ),
        (
            CII,
            b"</ram:SpecifiedLineTradeAgreement>",
            b"</ram:SpecifiedLineTradeAgreement><ram:SpecifiedLineTradeAgreement>"
            b"<ram:GrossPriceProductTradePrice><ram:ChargeAmount>999.00</ram:ChargeAmount>"
            b"</ram:GrossPriceProductTradePrice></ram:SpecifiedLineTradeAgreement>",
            "BG-29",
        ),
        (
            UBL,
            b"</cac:Price>",
            b'</cac:Price><cac:Price><cbc:PriceAmount currencyID="EUR">1.00</cbc:PriceAmount>'
            b"</cac:Price>",
            "BG-29",
        ),
        (
            UBL,
            b"</cac:ClassifiedTaxCategory>",
            b"</cac:ClassifiedTaxCategory><cac:ClassifiedTaxCategory><cbc:ID>E</cbc:ID>"
            b"</cac:ClassifiedTaxCategory>",
            "BG-30",
        ),
        (
            UBL,
            b"</cac:PartyTaxScheme>",
            b"</cac:PartyTaxScheme><cac:PartyTaxScheme><cbc:CompanyID>DE 1</cbc:CompanyID>"
            b"<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>",
            "BT-31",
        ),
    ],
    ids=[
        "cii-address",
        "cii-organization",
        "ubl-address",
        "ubl-item",
        "cii-item",
        "cii-price",
        "ubl-price",
        "ubl-bg-30",
        "ubl-bt-31",
    ],
)
def test_each_group_is_read_from_one_element(
    data: bytes, old: bytes, new: bytes, term: str
) -> None:
    """REQ-003-PRS-F002: the first element is read, a second one dropped naming its term."""
    result = read_invoice(data.replace(old, new, 1))
    assert result.invoice == read_invoice(data).invoice
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-DROPPED", term)]


# REQ-003-D062
def test_a_buyers_address_finding_names_bg_8() -> None:
    buyer = CII.index(b"<ram:BuyerTradeParty>")
    end = CII.index(b"</ram:PostalTradeAddress>", buyer) + len(b"</ram:PostalTradeAddress>")
    second = b"<ram:PostalTradeAddress><ram:CountryID>FR</ram:CountryID></ram:PostalTradeAddress>"
    result = read_invoice(CII[:end] + second + CII[end:])
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-DROPPED", "BG-8")]


# REQ-003-D043, REQ-003-D044
def test_ubl_breakdown_comes_from_the_total_in_the_invoice_currency() -> None:
    """The total in the VAT accounting currency comes first and holds subtotals of its own."""
    data = edit(
        UBL,
        b"<cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>",
        b"<cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>"
        b"<cbc:TaxCurrencyCode>GBP</cbc:TaxCurrencyCode>",
    )
    gbp = (
        b'<cac:TaxTotal><cbc:TaxAmount currencyID="GBP">19.10</cbc:TaxAmount><cac:TaxSubtotal>'
        b'<cbc:TaxableAmount currencyID="GBP">272.80</cbc:TaxableAmount>'
        b'<cbc:TaxAmount currencyID="GBP">19.10</cbc:TaxAmount>'
        b"<cac:TaxCategory><cbc:ID>Z</cbc:ID></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal>"
    )
    result = read_invoice(data.replace(UBL_TAX_TOTAL_START, gbp + UBL_TAX_TOTAL_START, 1))
    assert result.invoice.totals is not None
    assert result.invoice.totals.vat_total == Decimal("22.04")
    assert result.invoice.totals.vat_total_in_tax_currency == Decimal("19.10")
    assert [vat.category_code for vat in result.invoice.vat_breakdown] == ["S"]
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-DROPPED", "BG-23")]


# REQ-003-D015
def test_a_ubl_note_over_several_lines_keeps_its_subject_code() -> None:
    data = edit(UBL, b"<cbc:Note>#ADU#Es gelten", b"<cbc:Note>#ADU#Zeile eins\nEs gelten")
    note = read_invoice(data).invoice.notes[0]
    assert note.subject_code == "ADU"
    assert note.text is not None
    assert note.text.startswith("Zeile eins\nEs gelten")


# REQ-003-D007
def test_whitespace_other_than_xml_whitespace_is_kept() -> None:
    data = edit(
        CII, b"<ram:ID>123456XX</ram:ID>", "<ram:ID>\N{NO-BREAK SPACE}123456XX</ram:ID>".encode()
    )
    assert read_invoice(data).invoice.number == "\N{NO-BREAK SPACE}123456XX"


# REQ-003-D008
# REQ-001-D020
def test_a_number_keeps_its_value_and_decimal_places_not_its_notation() -> None:
    """REQ-001-URS-NF001: the exception for the notation of numbers."""
    data = edit(CII, GRAND_TOTAL, b"<ram:GrandTotalAmount>+0336.90</ram:GrandTotalAmount>")
    totals = read_invoice(data).invoice.totals
    assert totals is not None
    assert str(totals.total_with_vat) == "336.90"


# REQ-003-D172
@pytest.mark.parametrize(
    "data",
    ["text", memoryview(CII), bytearray(CII), None],
    ids=["str", "memoryview", "bytearray", "none"],
)
def test_refuses_input_that_is_not_bytes(data: object) -> None:
    with pytest.raises(InvoiceReadError, match=f"not bytes but {type(data).__name__}"):
        read_invoice(data)  # pyright: ignore[reportArgumentType]


# REQ-003-D173
def test_refuses_a_byte_order_mark_that_contradicts_the_declaration() -> None:
    declaration = b'<?xml version="1.0" encoding="UTF-8"?>'
    data = b"\xef\xbb\xbf" + edit(CII, declaration, b'<?xml version="1.0" encoding="ISO-8859-1"?>')
    assert "byte order mark" in refusal(data)


@pytest.mark.parametrize(
    "declaration",
    [
        b'<?xml version="1.0" encoding="UTF-8"?>',
        b'<?xml version="1.0"?>',
    ],
)
def test_reads_a_byte_order_mark_that_agrees_with_the_declaration(declaration: bytes) -> None:
    data = b"\xef\xbb\xbf" + edit(CII, b'<?xml version="1.0" encoding="UTF-8"?>', declaration)
    assert read_invoice(data).invoice.number == "123456XX"


# REQ-003-D183
def test_refuses_an_encoding_python_doesnt_know() -> None:
    data = edit(CII, DECLARATION, b'<?xml version="1.0" encoding="no-such-encoding"?>')
    assert "no-such-encoding" in refusal(data)


def encoded(name: str, codec: str) -> bytes:
    """Case 01.01a in the encoding `codec`, declared as `name`."""
    text = edit(CII, DECLARATION, f'<?xml version="1.0" encoding="{name}"?>'.encode()).decode()
    return text.encode(codec)


# REQ-003-D184
# REQ-002-D088
@pytest.mark.parametrize("mark", ["", "\ufeff"], ids=["without-bom", "with-bom"])
@pytest.mark.parametrize("codec", ["utf-16-le", "utf-16-be"])
def test_reads_utf_16_by_its_first_bytes(codec: str, mark: str) -> None:
    data = mark.encode(codec) + encoded("UTF-16", codec)
    assert read_invoice(data) == read_invoice(CII)
    assert validate(data) == validate(CII)


# REQ-003-D184
@pytest.mark.parametrize(
    ("name", "codec"), [("utf16", "utf-16"), ("UTF-32", "utf-32")], ids=["another-name", "utf-32"]
)
def test_refuses_utf_16_under_another_name_and_utf_32(name: str, codec: str) -> None:
    refusal(encoded(name, codec))


# REQ-003-D179
# REQ-002-D087
@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"], ids=["without-bom", "with-bom"])
@pytest.mark.parametrize("name", [b"UTF8", b"utf_8"])
def test_reads_utf_8_declared_by_another_name(name: bytes, bom: bytes) -> None:
    """REQ-003-PRS-F006: expat reads an encoding it doesn't know by name one byte a character,
    which misreads UTF-8; Python's codecs, and KoSIT's validator, read `UTF8` as UTF-8."""
    utf_8 = edit(CII, b"[Seller name]", "Exämple GmbH".encode())
    declaration = b'<?xml version="1.0" encoding="%s"?>' % name
    data = bom + edit(utf_8, b'<?xml version="1.0" encoding="UTF-8"?>', declaration)
    assert read_invoice(data) == read_invoice(utf_8)
    assert validate(data) == validate(utf_8)


# REQ-003-PRS-F010: the VAT point date and its code

CII_HEADER = b"<ram:ApplicableHeaderTradeSettlement>"
CII_HEADER_RATE = b"<ram:RateApplicablePercent>"
CII_HEADER_TAX_END = b"</ram:ApplicableTradeTax>"
UBL_CURRENCY = b"<cbc:DocumentCurrencyCode>"
TECHNICAL = ROOT / "tests/data/kosit-testsuite/instances/technical-cases/cius"


def cii_tax_point(first: bytes, second: bytes | None = None) -> bytes:
    """01.01a with `first` in its VAT breakdown's ram:ApplicableTradeTax before the rate and,
    where `second` isn't None, a second VAT breakdown with `second` there."""
    head, header, settlement = CII.partition(CII_HEADER)
    assert settlement.count(CII_HEADER_RATE) == settlement.count(CII_HEADER_TAX_END) == 1
    settlement = settlement.replace(CII_HEADER_RATE, first + CII_HEADER_RATE)
    if second is not None:
        settlement = settlement.replace(
            CII_HEADER_TAX_END,
            CII_HEADER_TAX_END
            + b'<ram:ApplicableTradeTax><ram:CalculatedAmount currencyID="EUR">0.00'
            b"</ram:CalculatedAmount><ram:TypeCode>VAT</ram:TypeCode>"
            b"<ram:BasisAmount>0.00</ram:BasisAmount><ram:CategoryCode>Z</ram:CategoryCode>"
            + second
            + b"<ram:RateApplicablePercent>0</ram:RateApplicablePercent></ram:ApplicableTradeTax>",
        )
    return head + header + settlement


def cii_tax_point_date(value: bytes) -> bytes:
    return (
        b'<ram:TaxPointDate><udt:DateString format="102">'
        + value
        + b"</udt:DateString></ram:TaxPointDate>"
    )


def cii_due_date_code(code: bytes) -> bytes:
    return b"<ram:DueDateTypeCode>" + code + b"</ram:DueDateTypeCode>"


def ubl_tax_point_code(*codes: bytes) -> bytes:
    """01.01a with a cac:InvoicePeriod holding only each of these BT-8."""
    periods = b"".join(
        b"<cac:InvoicePeriod><cbc:DescriptionCode>"
        + code
        + b"</cbc:DescriptionCode></cac:InvoicePeriod>"
        for code in codes
    )
    return edit(UBL, UBL_SUPPLIER, periods + UBL_SUPPLIER)


# REQ-003-D036
def test_a_vat_point_date() -> None:
    cii = cii_tax_point(cii_tax_point_date(b"20160401"))
    ubl = edit(UBL, UBL_CURRENCY, b"<cbc:TaxPointDate>2016-04-01</cbc:TaxPointDate>" + UBL_CURRENCY)
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    note = edit(
        note, UBL_CURRENCY, b"<cbc:TaxPointDate>2016-04-01</cbc:TaxPointDate>" + UBL_CURRENCY
    )
    for data in (cii, ubl, note):
        result = read_invoice(data)
        assert result.invoice.vat_point_date == date(2016, 4, 1)
        assert result.invoice.vat_point_date_code is None
        assert result.findings == ()


# REQ-003-D036
def test_a_cii_vat_point_date_in_the_second_vat_breakdown_and_a_second_one() -> None:
    """CII-SR-461 allows one, in any of the VAT breakdown's ram:ApplicableTradeTax."""
    result = read_invoice(cii_tax_point(b"", cii_tax_point_date(b"20160401")))
    assert result.invoice.vat_point_date == date(2016, 4, 1)
    assert result.findings == ()
    result = read_invoice(
        cii_tax_point(cii_tax_point_date(b"20160401"), cii_tax_point_date(b"20160402"))
    )
    assert result.invoice.vat_point_date == date(2016, 4, 1)
    assert dropped(result) == ["BT-7"]


# REQ-003-D036
@pytest.mark.parametrize(
    "tax_point",
    [cii_tax_point_date(b"2016-04-01"), cii_tax_point_date(b"20160401").replace(b"102", b"203")],
    ids=["another-form", "another-format"],
)
def test_a_cii_vat_point_date_not_written_as_yyyymmdd_is_missing(tax_point: bytes) -> None:
    result = read_invoice(cii_tax_point(tax_point))
    assert result.invoice.vat_point_date is None
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-VALUE", "BT-7")]


# REQ-003-D037
@pytest.mark.parametrize(
    ("cii", "expected"),
    [(b"5", "3"), (b"29", "35"), (b"72", "432"), (b"35", "35"), (b"ZZ", "ZZ")],
    ids=["date-of-invoice", "date-of-delivery", "paid-to-date", "en-16931s-code", "another-code"],
)
def test_a_cii_vat_point_date_code_is_en_16931s(cii: bytes, expected: str) -> None:
    """CII's codes of UNTDID 2475 read as EN 16931's of UNTDID 2005, and EN 16931's, which CEN's
    rules reject in CII, as they are; another code as it is (REQ-001-URS-NF001)."""
    result = read_invoice(cii_tax_point(cii_due_date_code(cii)))
    assert result.invoice.vat_point_date_code == expected
    assert result.invoice.vat_point_date is None
    assert result.findings == ()


# REQ-003-D039
@pytest.mark.parametrize("code", ["3", "35", "432"])
def test_a_ubl_vat_point_date_code(code: str) -> None:
    """In a cac:InvoicePeriod holding no date, which isn't the invoicing period."""
    result = read_invoice(ubl_tax_point_code(code.encode()))
    assert result.invoice.vat_point_date_code == code
    assert result.invoice.invoicing_period is None
    assert result.findings == ()


# REQ-003-D037
def test_a_vat_point_date_code_in_both_files_of_kosits_technical_case_01_02() -> None:
    cii = read_invoice((TECHNICAL / "01.02_comprehensive_test_uncefact.xml").read_bytes())
    ubl = read_invoice((TECHNICAL / "01.02_comprehensive_test_ubl.xml").read_bytes())
    assert cii.invoice.vat_point_date_code == ubl.invoice.vat_point_date_code == "3"


# REQ-003-D038
def test_a_cii_vat_point_date_code_repeated_with_the_same_code_and_with_another() -> None:
    """CII-SR-462 allows the same code in each ram:ApplicableTradeTax; another is left out."""
    result = read_invoice(cii_tax_point(cii_due_date_code(b"29"), cii_due_date_code(b"29")))
    assert result.invoice.vat_point_date_code == "35"
    assert result.findings == ()
    result = read_invoice(cii_tax_point(cii_due_date_code(b"29"), cii_due_date_code(b"5")))
    assert result.invoice.vat_point_date_code == "35"
    assert dropped(result) == ["BT-8"]


# REQ-003-D039
def test_a_second_ubl_vat_point_date_code_is_dropped() -> None:
    result = read_invoice(ubl_tax_point_code(b"35", b"3"))
    assert result.invoice.vat_point_date_code == "35"
    assert dropped(result) == ["BT-8"]


# REQ-003-D046
def test_both_are_read_beside_each_other() -> None:
    """BR-CO-03 reports an invoice with both; reading reads what it says."""
    result = read_invoice(cii_tax_point(cii_tax_point_date(b"20160401") + cii_due_date_code(b"5")))
    assert (result.invoice.vat_point_date, result.invoice.vat_point_date_code) == (
        date(2016, 4, 1),
        "3",
    )
    assert result.findings == ()


# REQ-003-PRS-F011: the parties' addresses, contacts and identifiers

UBL_SELLER_ENDPOINT = b'<cbc:EndpointID schemeID="EM">seller@email.de</cbc:EndpointID>'
UBL_BUYER_ENDPOINT = b'<cbc:EndpointID schemeID="EM">buyer@info.de</cbc:EndpointID>'
CII_SELLER_VAT_ID = b'<ram:ID schemeID="VA">DE 123456789</ram:ID>'
CII_BUYER_ADDRESS = b"<ram:LineOne>[Buyer address line 1]</ram:LineOne>"
CII_PERSON = b"<ram:PersonName>nicht vorhanden</ram:PersonName>"
FC = b"201/113/40209"


def dropped(result: ReadResult) -> list[str]:
    """The term or group each `HAFL-DROPPED` finding names, in document order."""
    return [f.text.split()[0] for f in result.findings if f.rule == "HAFL-DROPPED"]


# REQ-003-D063
def test_seller_identifiers_with_and_without_scheme() -> None:
    cii = edit(
        CII,
        SELLER,
        SELLER + b"<ram:ID>A1</ram:ID><ram:ID>B2</ram:ID>"
        b'<ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>',
    )
    ubl = edit(
        UBL,
        UBL_SELLER_ENDPOINT,
        UBL_SELLER_ENDPOINT
        + b"<cac:PartyIdentification><cbc:ID>A1</cbc:ID></cac:PartyIdentification>"
        b'<cac:PartyIdentification><cbc:ID schemeID="SEPA">DE98ZZZ09999999999</cbc:ID>'
        b"</cac:PartyIdentification>"
        b"<cac:PartyIdentification><cbc:ID>B2</cbc:ID></cac:PartyIdentification>"
        b'<cac:PartyIdentification><cbc:ID schemeID="0088">4000001000005</cbc:ID>'
        b"</cac:PartyIdentification>",
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.seller is not None
        assert result.invoice.seller.identifiers == (
            Identifier(value="A1"),
            Identifier(value="B2"),
            Identifier(value="4000001000005", scheme="0088"),
        )
        # The UBL SEPA identifier is no BT-29, and without a mandate no BT-90 either.
        assert dropped(result) == ([] if data is cii else ["BT-90"])


# REQ-003-D074
def test_seller_tax_registration_identifier() -> None:
    cii = edit(
        CII,
        CII_SELLER_VAT_ID,
        CII_SELLER_VAT_ID
        + b'</ram:SpecifiedTaxRegistration><ram:SpecifiedTaxRegistration><ram:ID schemeID="FC">'
        + FC
        + b"</ram:ID>",
    )
    ubl = edit(
        UBL,
        b"</cac:PartyTaxScheme>",
        b"</cac:PartyTaxScheme><cac:PartyTaxScheme><cbc:CompanyID>"
        + FC
        + b"</cbc:CompanyID><cac:TaxScheme><cbc:ID>FC</cbc:ID></cac:TaxScheme>"
        b"</cac:PartyTaxScheme>",
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.seller is not None
        assert (result.invoice.seller.vat_id, result.invoice.seller.tax_registration_id) == (
            "DE 123456789",
            FC.decode(),
        )
        assert result.findings == ()


CII_SELLER_REGISTRATION = (
    b"<ram:SpecifiedTaxRegistration>\r\n                    "
    + CII_SELLER_VAT_ID
    + b"\r\n                </ram:SpecifiedTaxRegistration>"
)
CII_WITHOUT_SELLER_VAT_ID = edit(CII, CII_SELLER_REGISTRATION, b"")


def cii_registrations(party: str, *schemes: bytes | None) -> bytes:
    """01.01a with a tax registration for each of `schemes` (None: without schemeID) at the end of
    the seller, beside its `VA` one or, `seller alone`, instead of it, or of the buyer, each
    holding `DE 9` and its position."""
    registrations = b"".join(
        b"<ram:SpecifiedTaxRegistration><ram:ID"
        + (b"" if scheme is None else b' schemeID="' + scheme + b'"')
        + b">DE 9%d</ram:ID></ram:SpecifiedTaxRegistration>" % n
        for n, scheme in enumerate(schemes, 1)
    )
    end = b"</ram:BuyerTradeParty>" if party == "buyer" else b"</ram:SellerTradeParty>"
    base = CII_WITHOUT_SELLER_VAT_ID if party == "seller alone" else CII
    return edit(base, end, registrations + end)


NOT_VA_OR_FC = "neither VA nor FC,"


# `seller alone` with `VAT` is FeRD's ZUGFeRD 2.0 sample; the rules then report `BR-S-02`.
# REQ-003-D060, REQ-003-D069
@pytest.mark.parametrize(
    ("party", "schemes", "vat_id", "left_out"),
    [
        ("seller", (b"VAT",), "DE 123456789", [(1, f"with schemeID 'VAT', {NOT_VA_OR_FC}")]),
        (
            "seller",
            (None, b"XY"),
            "DE 123456789",
            [(1, "without schemeID"), (2, f"with schemeID 'XY', {NOT_VA_OR_FC}")],
        ),
        ("seller alone", (b"VAT",), None, [(1, f"with schemeID 'VAT', {NOT_VA_OR_FC}")]),
        (
            "seller alone",
            (None, b"XY"),
            None,
            [(1, "without schemeID"), (2, f"with schemeID 'XY', {NOT_VA_OR_FC}")],
        ),
        ("buyer", (b"VAT",), None, [(1, "with schemeID 'VAT', not VA,")]),
        ("buyer", (b"VAT", b"VA"), "DE 92", [(1, "with schemeID 'VAT', not VA,")]),
        ("buyer", (b"XY", b"VA"), "DE 92", [(1, "with schemeID 'XY', not VA,")]),
        ("buyer", (None, b"VA"), "DE 92", [(1, "without schemeID")]),
        ("buyer", (b"XY",), None, [(1, "with schemeID 'XY', not VA,")]),
        ("buyer", (None, b"FC"), None, [(1, "without schemeID")]),
    ],
)
def test_a_cii_tax_registration_of_another_scheme_is_left_out_with_a_finding(
    party: str,
    schemes: tuple[bytes | None, ...],
    vat_id: str | None,
    left_out: list[tuple[int, str]],
    selects: Callable[[bytes, str], Element],
) -> None:
    """The official rules count only `VA` and `FC`, so neither does reading; `VAT` is a tax type
    code some producers write for `VA` (REQ-003-PRS-F011). EN 16931 has no buyer's `FC`."""
    data = cii_registrations(party, *schemes)
    result = read_invoice(data)
    read = result.invoice.buyer if party == "buyer" else result.invoice.seller
    assert read is not None
    assert read.vat_id == vat_id
    terms = "BT-48" if party == "buyer" else "BT-31 or BT-32"
    assert [(f.rule, f.text) for f in result.findings] == [
        ("HAFL-DROPPED", f"{terms} in a ram:SpecifiedTaxRegistration {why} is left out: 'DE 9{n}'")
        for n, why in left_out
    ]
    for finding, (n, _) in zip(result.findings, left_out, strict=True):
        assert selects(data, finding.location).text == f"DE 9{n}"


# REQ-003-D060
def test_a_left_out_tax_registration_is_quoted_with_its_elements_text_and_shortened() -> None:
    """Without a `HAFL-VALUE` finding for BT-31, which is read; a long value by its start and its
    end."""
    long = b"DE" + b"9" * 1000
    end = b"</ram:SellerTradeParty>"
    data = edit(
        CII,
        end,
        b'<ram:SpecifiedTaxRegistration><ram:ID schemeID="XY">DE<x>1</x></ram:ID>'
        b'</ram:SpecifiedTaxRegistration><ram:SpecifiedTaxRegistration><ram:ID schemeID="XY">'
        + long
        + b"</ram:ID></ram:SpecifiedTaxRegistration>"
        + end,
    )
    result = read_invoice(data)
    assert result.invoice.seller is not None
    assert result.invoice.seller.vat_id == "DE 123456789"
    first, second = result.findings
    assert (first.rule, first.text) == (
        "HAFL-DROPPED",
        f"BT-31 or BT-32 in a ram:SpecifiedTaxRegistration with schemeID 'XY', {NOT_VA_OR_FC}"
        " is left out: 'DE1'",
    )
    assert second.rule == "HAFL-DROPPED"
    assert len(second.text) < 400
    assert second.text.endswith("999'")


# REQ-003-D010, REQ-003-D070
@pytest.mark.parametrize(
    ("party", "kind", "read"),
    [
        ("seller", b"vat", ("DE 9", None)),
        ("buyer", b"vat", ("DE 9", None)),
        ("buyer", b"FC", (None, None)),
    ],
)
def test_a_ubl_party_tax_scheme_vat_in_any_case_gives_the_vat_identifier(
    party: str, kind: bytes, read: tuple[str | None, None]
) -> None:
    """As CEN's rules compare it, not BT-32; a buyer's other tax scheme is left out without a
    finding, as EN 16931 has no tax registration identifier for the buyer (REQ-003-PRS-F011)."""
    scheme = (
        b"<cac:PartyTaxScheme><cbc:CompanyID>DE 9</cbc:CompanyID><cac:TaxScheme><cbc:ID>"
        + kind
        + b"</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>"
    )
    if party == "seller":
        start, end = b"<cac:PartyTaxScheme>", b"</cac:PartyTaxScheme>"
        data = edit(UBL, UBL[UBL.index(start) : UBL.index(end) + len(end)], scheme)
    else:
        end = b"</cac:Party>\r\n    </cac:AccountingCustomerParty>"
        data = edit(UBL, end, scheme + end)
    result = read_invoice(data)
    found = getattr(result.invoice, party)
    assert (found.vat_id, found.tax_registration_id) == read
    assert result.findings == ()


# REQ-003-D061, REQ-003-D069
@pytest.mark.parametrize("party", ["seller", "buyer", "tax_representative"])
@pytest.mark.parametrize(
    "tax_scheme",
    [b"<cac:TaxScheme/>", b"<cac:TaxScheme><cbc:ID> </cbc:ID></cac:TaxScheme>", b""],
    ids=["no-id", "empty-id", "no-tax-scheme"],
)
def test_a_ubl_party_tax_scheme_without_a_scheme_id_is_left_out_with_a_finding(
    party: str, tax_scheme: bytes, selects: Callable[[bytes, str], Element]
) -> None:
    """CEN's rules count it for neither the VAT identifier nor the tax registration identifier,
    as CII's without `schemeID` (REQ-003-PRS-F011, REQ-003-URS-F006)."""
    scheme = (
        b"<cac:PartyTaxScheme><cbc:CompanyID>DE 9</cbc:CompanyID>"
        + tax_scheme
        + b"</cac:PartyTaxScheme>"
    )
    if party == "seller":
        start, end = b"<cac:PartyTaxScheme>", b"</cac:PartyTaxScheme>"
        data = edit(UBL, UBL[UBL.index(start) : UBL.index(end) + len(end)], scheme)
        terms = "BT-31 or BT-32"
    elif party == "buyer":
        end = b"</cac:Party>\r\n    </cac:AccountingCustomerParty>"
        data = edit(UBL, end, scheme + end)
        terms = "BT-48"
    else:
        representative = UBL_TAX_REPRESENTATIVE.replace(
            UBL_TAX_REPRESENTATIVE[UBL_TAX_REPRESENTATIVE.index(b"<cac:PartyTaxScheme>") :],
            scheme + b"</cac:TaxRepresentativeParty>",
        )
        data = edit(UBL, UBL_CUSTOMER_END, UBL_CUSTOMER_END + representative)
        terms = "BT-63"
    result = read_invoice(data)
    found = getattr(result.invoice, party)
    assert found.vat_id is None
    assert getattr(found, "tax_registration_id", None) is None
    assert [(f.rule, f.text) for f in result.findings] == [
        (
            "HAFL-DROPPED",
            f"{terms} in a cac:PartyTaxScheme without cac:TaxScheme/cbc:ID is left out: 'DE 9'",
        )
    ]
    assert selects(data, result.findings[0].location).text == "DE 9"


# REQ-003-D071
def test_address_lines_and_subdivision() -> None:
    cii = edit(
        CII,
        CII_BUYER_ADDRESS,
        CII_BUYER_ADDRESS
        + b"<ram:LineTwo>Hinterhaus</ram:LineTwo><ram:LineThree>3. OG</ram:LineThree>",
    )
    cii = edit(
        cii,
        b"<ram:CityName>[Buyer city]</ram:CityName>",
        b"<ram:CityName>[Buyer city]</ram:CityName>"
        b"<ram:CountrySubDivisionName>Berlin</ram:CountrySubDivisionName>",
    )
    ubl = edit(
        UBL,
        b"<cbc:CityName>[Buyer city]</cbc:CityName>",
        b"<cbc:AdditionalStreetName>Hinterhaus</cbc:AdditionalStreetName>"
        b"<cbc:CityName>[Buyer city]</cbc:CityName>"
        b"<cbc:CountrySubentity>Berlin</cbc:CountrySubentity>"
        b"<cac:AddressLine><cbc:Line>3. OG</cbc:Line></cac:AddressLine>"
        b"<cac:AddressLine><cbc:Line>Aufgang B</cbc:Line></cac:AddressLine>",
    )
    for data, findings in ((cii, []), (ubl, ["BT-163"])):
        result = read_invoice(data)
        buyer = result.invoice.buyer
        assert buyer is not None
        assert (
            buyer.address_line_1,
            buyer.address_line_2,
            buyer.address_line_3,
            buyer.city,
            buyer.post_code,
            buyer.country_subdivision,
            buyer.country_code,
        ) == (
            "[Buyer address line 1]",
            "Hinterhaus",
            "3. OG",
            "[Buyer city]",
            "12345",
            "Berlin",
            "DE",
        )
        assert dropped(result) == findings


# REQ-003-D064
def test_a_cii_contact_with_a_department_name() -> None:
    alone = read_invoice(edit(CII, CII_PERSON, b"<ram:DepartmentName>Sales</ram:DepartmentName>"))
    both = read_invoice(
        edit(CII, CII_PERSON, CII_PERSON + b"<ram:DepartmentName>Sales</ram:DepartmentName>")
    )
    assert alone.invoice.seller is not None
    assert both.invoice.seller is not None
    assert alone.invoice.seller.contact == Contact(
        point="Sales", telephone="+49 1234-5678", email="seller@email.de"
    )
    assert alone.findings == ()
    assert both.invoice.seller.contact is not None
    assert both.invoice.seller.contact.point == "nicht vorhanden"
    assert dropped(both) == ["BT-41"]


# REQ-003-D062, REQ-003-D065
def test_terms_held_once_are_read_from_the_first_and_the_rest_dropped() -> None:
    other_contact = (
        b"<ram:DefinedTradeContact><ram:PersonName>Other</ram:PersonName></ram:DefinedTradeContact>"
    )
    cii = edit(CII, b"</ram:DefinedTradeContact>", b"</ram:DefinedTradeContact>" + other_contact)
    cii = edit(
        cii,
        CII_SELLER_VAT_ID,
        CII_SELLER_VAT_ID
        + b'<ram:ID schemeID="FC">'
        + FC
        + b'</ram:ID><ram:ID schemeID="FC">999/999/99999</ram:ID>',
    )
    cii = edit(
        cii,
        b'<ram:URIID schemeID="EM">buyer@info.de</ram:URIID>',
        b'<ram:URIID schemeID="EM">buyer@info.de</ram:URIID></ram:URIUniversalCommunication>'
        b'<ram:URIUniversalCommunication><ram:URIID schemeID="0204">991-1</ram:URIID>',
    )
    cii = edit(
        cii,
        b"<ram:ID>[Buyer identifier]</ram:ID>",
        b"<ram:ID>[Buyer identifier]</ram:ID>"
        b'<ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>',
    )
    ubl = edit(
        UBL,
        b"</cac:Contact>",
        b"</cac:Contact><cac:Contact><cbc:Name>Other</cbc:Name></cac:Contact>",
    )
    ubl = edit(
        ubl,
        b"</cac:PartyTaxScheme>",
        b"</cac:PartyTaxScheme>"
        + b"".join(
            b"<cac:PartyTaxScheme><cbc:CompanyID>"
            + value
            + b"</cbc:CompanyID><cac:TaxScheme><cbc:ID>FC</cbc:ID></cac:TaxScheme>"
            b"</cac:PartyTaxScheme>"
            for value in (FC, b"999/999/99999")
        ),
    )
    ubl = edit(
        ubl,
        UBL_BUYER_ENDPOINT,
        UBL_BUYER_ENDPOINT + b'<cbc:EndpointID schemeID="0204">991-1</cbc:EndpointID>',
    )
    ubl = edit(
        ubl,
        b"<cbc:ID>[Buyer identifier]</cbc:ID>",
        b"<cbc:ID>[Buyer identifier]</cbc:ID></cac:PartyIdentification>"
        b'<cac:PartyIdentification><cbc:ID schemeID="0088">4000001000005</cbc:ID>',
    )
    for data, order in (
        (cii, ["BG-6", "BT-32", "BT-46", "BT-49"]),
        (ubl, ["BT-32", "BG-6", "BT-49", "BT-46"]),
    ):
        result = read_invoice(data)
        seller, buyer = result.invoice.seller, result.invoice.buyer
        assert seller is not None
        assert buyer is not None
        assert seller.contact is not None
        assert seller.contact.point == "nicht vorhanden"
        assert seller.tax_registration_id == FC.decode()
        assert buyer.electronic_address == Identifier(value="buyer@info.de", scheme="EM")
        # The identifier with a scheme is read before the one without (CII-SR-450).
        assert buyer.identifiers == (Identifier(value="4000001000005", scheme="0088"),)
        assert dropped(result) == order


# REQ-003-D065
def test_identifiers_take_one_order_whatever_the_syntax() -> None:
    """Those without a scheme first, as CII's XML Schema puts ram:ID before ram:GlobalID."""
    ubl = edit(
        UBL,
        UBL_SELLER_ENDPOINT,
        UBL_SELLER_ENDPOINT
        + b'<cac:PartyIdentification><cbc:ID schemeID="0088">4000001000005</cbc:ID>'
        b"</cac:PartyIdentification>"
        b"<cac:PartyIdentification><cbc:ID>A1</cbc:ID></cac:PartyIdentification>",
    )
    cii = edit(
        CII,
        SELLER,
        SELLER + b'<ram:ID>A1</ram:ID><ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>',
    )
    for data in (ubl, cii):
        result = read_invoice(data)
        assert result.invoice.seller is not None
        assert result.invoice.seller.identifiers == (
            Identifier(value="A1"),
            Identifier(value="4000001000005", scheme="0088"),
        )
        assert result.findings == ()


# REQ-003-D065
def test_a_cii_global_id_without_scheme_is_dropped() -> None:
    result = read_invoice(edit(CII, SELLER, SELLER + b"<ram:GlobalID>X1</ram:GlobalID>"))
    assert result.invoice.seller is not None
    assert result.invoice.seller.identifiers == ()
    assert dropped(result) == ["BT-29"]


# REQ-003-D066
def test_a_contact_element_holding_none_of_the_contacts_terms_is_not_the_contact() -> None:
    # A CII fax number is a term, Factur-X EXTENDED's (BT-X-107); UBL's isn't read.
    other = b"<ram:DefinedTradeContact><ram:TypeCode>LB</ram:TypeCode></ram:DefinedTradeContact>"
    cii = edit(CII, b"<ram:DefinedTradeContact>", other + b"<ram:DefinedTradeContact>")
    ubl = edit(
        UBL,
        b"<cac:Contact>",
        b"<cac:Contact><cbc:Telefax>+49 1234-5679</cbc:Telefax></cac:Contact><cac:Contact>",
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.seller is not None
        assert result.invoice.seller.contact == Contact(
            point="nicht vorhanden", telephone="+49 1234-5678", email="seller@email.de"
        )
        assert result.findings == ()


# REQ-003-PRS-F013: payment instructions

# Dummy IBANs from KoSIT's test files.
IBAN, OTHER_IBAN = "DE79000000001234567890", "DE16000000002345678901"
CII_MEANS_END = b"</ram:SpecifiedTradeSettlementPaymentMeans>"
CII_MEANS_CODE = (
    b"<ram:TypeCode>58</ram:TypeCode>\r\n                <ram:PayeePartyCreditorFinancialAccount>"
)
UBL_MEANS_END = b"</cac:PaymentMeans>"
UBL_MEANS_CODE = b"<cbc:PaymentMeansCode>58</cbc:PaymentMeansCode>"


def cii_means(code: str, account: bytes) -> bytes:
    return (
        b"<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>"
        + code.encode()
        + b"</ram:TypeCode><ram:Information>SEPA</ram:Information>"
        b"<ram:PayeePartyCreditorFinancialAccount>"
        + account
        + b"</ram:PayeePartyCreditorFinancialAccount></ram:SpecifiedTradeSettlementPaymentMeans>"
    )


def ubl_means(code: str, account: str) -> bytes:
    return (
        b'<cac:PaymentMeans><cbc:PaymentMeansCode name="SEPA">'
        + code.encode()
        + b"</cbc:PaymentMeansCode><cac:PayeeFinancialAccount><cbc:ID>"
        + account.encode()
        + b"</cbc:ID></cac:PayeeFinancialAccount></cac:PaymentMeans>"
    )


# REQ-003-D108, REQ-003-D109
def test_a_payment_means_repeated_for_another_account_is_one() -> None:
    """One with another means code is left out with what it holds, and one after it with the
    first code is read."""
    cii = edit(
        CII,
        CII_MEANS_CODE,
        CII_MEANS_CODE.replace(
            b"</ram:TypeCode>", b"</ram:TypeCode><ram:Information>SEPA</ram:Information>"
        ),
    )
    cii = edit(
        cii,
        CII_MEANS_END,
        CII_MEANS_END
        + cii_means("58", b"<ram:ProprietaryID>12345678</ram:ProprietaryID>")
        + cii_means("30", b"<ram:IBANID>" + OTHER_IBAN.encode() + b"</ram:IBANID>")
        + cii_means("58", b"<ram:ProprietaryID>87654321</ram:ProprietaryID>"),
    )
    ubl = edit(UBL, UBL_MEANS_CODE, b'<cbc:PaymentMeansCode name="SEPA">58</cbc:PaymentMeansCode>')
    ubl = edit(
        ubl,
        UBL_MEANS_END,
        UBL_MEANS_END
        + ubl_means("58", "12345678")
        + ubl_means("30", OTHER_IBAN)
        + ubl_means("58", "87654321"),
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.payment_instructions == PaymentInstructions(
            means_code="58",
            means_text="SEPA",
            credit_transfers=(
                CreditTransfer(account_id=IBAN),
                CreditTransfer(account_id="12345678"),
                CreditTransfer(account_id="87654321"),
            ),
        )
        assert dropped(result) == ["BG-16"]


# REQ-003-D057, REQ-003-D110, REQ-003-D114
def test_card_direct_debit_and_creditor_identifier() -> None:
    card_and_debtor = (
        b"<ram:ApplicableTradeSettlementFinancialCard><ram:ID>1234</ram:ID>"
        b"<ram:CardholderName>Max Muster</ram:CardholderName>"
        b"</ram:ApplicableTradeSettlementFinancialCard>"
        b"<ram:PayerPartyDebtorFinancialAccount><ram:IBANID>"
        + OTHER_IBAN.encode()
        + b"</ram:IBANID></ram:PayerPartyDebtorFinancialAccount>"
    )
    cii = edit(
        CII,
        CII_MEANS_CODE,
        CII_MEANS_CODE.replace(
            b"<ram:PayeePartyCreditorFinancialAccount>",
            card_and_debtor + b"<ram:PayeePartyCreditorFinancialAccount>",
        ),
    )
    cii = edit(
        cii,
        b"<ram:IBANID>DE79000000001234567890</ram:IBANID>",
        b"<ram:IBANID>DE79000000001234567890</ram:IBANID>"
        b"<ram:AccountName>Example GmbH</ram:AccountName>",
    )
    cii = edit(
        cii,
        CII_MEANS_END,
        b"<ram:PayeeSpecifiedCreditorFinancialInstitution><ram:BICID>EXMPDEFFXXX</ram:BICID>"
        b"</ram:PayeeSpecifiedCreditorFinancialInstitution>" + CII_MEANS_END,
    )
    cii = edit(
        cii,
        b"<ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>",
        b"<ram:CreditorReferenceID>DE98ZZZ09999999999</ram:CreditorReferenceID>"
        b"<ram:PaymentReference>R-1</ram:PaymentReference>"
        b"<ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>",
    )
    cii = edit(
        cii,
        PAYMENT_TERMS,
        PAYMENT_TERMS + b"<ram:DirectDebitMandateID>M-1</ram:DirectDebitMandateID>",
    )
    ubl = edit(
        UBL,
        UBL_MEANS_CODE,
        UBL_MEANS_CODE + b"<cbc:PaymentID>R-1</cbc:PaymentID>"
        b"<cac:CardAccount><cbc:PrimaryAccountNumberID>1234</cbc:PrimaryAccountNumberID>"
        b"<cbc:NetworkID>VISA</cbc:NetworkID><cbc:HolderName>Max Muster</cbc:HolderName>"
        b"</cac:CardAccount>",
    )
    ubl = edit(
        ubl,
        b"<cbc:ID>DE79000000001234567890</cbc:ID>",
        b"<cbc:ID>DE79000000001234567890</cbc:ID><cbc:Name>Example GmbH</cbc:Name>"
        b"<cac:FinancialInstitutionBranch><cbc:ID>EXMPDEFFXXX</cbc:ID>"
        b"</cac:FinancialInstitutionBranch>",
    )
    ubl = edit(
        ubl,
        UBL_MEANS_END,
        b"<cac:PaymentMandate><cbc:ID>M-1</cbc:ID><cac:PayerFinancialAccount><cbc:ID>"
        + OTHER_IBAN.encode()
        + b"</cbc:ID></cac:PayerFinancialAccount></cac:PaymentMandate>"
        + UBL_MEANS_END,
    )
    sepa = b'<cac:PartyIdentification><cbc:ID schemeID="SEPA">{}</cbc:ID></cac:PartyIdentification>'
    ubl = edit(
        ubl,
        UBL_SELLER_ENDPOINT,
        UBL_SELLER_ENDPOINT + sepa.replace(b"{}", b"DE98ZZZ09999999999"),
    )
    ubl = edit(
        ubl,
        b"</cac:AccountingCustomerParty>",
        b"</cac:AccountingCustomerParty><cac:PayeeParty>"
        + sepa.replace(b"{}", b"DE11ZZZ00000000001")
        + b"<cac:PartyName><cbc:Name>Example Factoring GmbH</cbc:Name></cac:PartyName>"
        b"</cac:PayeeParty>",
    )
    for data, creditor in ((cii, "DE98ZZZ09999999999"), (ubl, "DE11ZZZ00000000001")):
        result = read_invoice(data)
        assert result.invoice.payment_instructions == PaymentInstructions(
            means_code="58",
            remittance_information="R-1",
            credit_transfers=(
                CreditTransfer(
                    account_id=IBAN, account_name="Example GmbH", provider_id="EXMPDEFFXXX"
                ),
            ),
            card=PaymentCard(account_number="1234", holder_name="Max Muster"),
            direct_debit=DirectDebit(
                mandate_reference="M-1", creditor_id=creditor, debited_account_id=OTHER_IBAN
            ),
        )
        # The seller's identifier beside the payee's is a second one.
        assert dropped(result) == ([] if data is cii else ["BT-90"])


# REQ-003-D109
def test_a_cii_account_given_also_as_proprietary_id_reads_the_iban() -> None:
    result = read_invoice(
        edit(
            CII,
            b"<ram:IBANID>DE79000000001234567890</ram:IBANID>",
            b"<ram:IBANID>DE79000000001234567890</ram:IBANID>"
            b"<ram:ProprietaryID>44421800</ram:ProprietaryID>",
        )
    )
    assert result.invoice.payment_instructions is not None
    assert result.invoice.payment_instructions.credit_transfers == (
        CreditTransfer(account_id=IBAN),
    )
    assert dropped(result) == ["BT-84"]


# REQ-003-D111, REQ-003-D116
def test_an_invoice_without_payment_means() -> None:
    cii = (
        CII[: CII.index(b"<ram:SpecifiedTradeSettlementPaymentMeans>")]
        + CII[CII.index(CII_MEANS_END) + len(CII_MEANS_END) :]
    )
    ubl = (
        UBL[: UBL.index(b"<cac:PaymentMeans>")]
        + UBL[UBL.index(UBL_MEANS_END) + len(UBL_MEANS_END) :]
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.payment_instructions is None
        assert result.invoice.payment_terms == "Zahlbar sofort ohne Abzug."
        assert result.findings == ()


# REQ-003-D112
def test_a_repeated_payment_means_with_another_text_keeps_its_account() -> None:
    """Payment means differ by their code alone; another text or remittance information is
    dropped as that term."""
    cii = edit(
        CII,
        CII_MEANS_CODE,
        CII_MEANS_CODE.replace(
            b"</ram:TypeCode>", b"</ram:TypeCode><ram:Information>SEPA</ram:Information>"
        ),
    )
    other = cii_means("58", b"<ram:IBANID>" + OTHER_IBAN.encode() + b"</ram:IBANID>")
    cii = edit(cii, CII_MEANS_END, CII_MEANS_END + other.replace(b">SEPA<", b">Other<"))
    ubl = edit(UBL, UBL_MEANS_CODE, UBL_MEANS_CODE + b"<cbc:PaymentID>R-1</cbc:PaymentID>")
    ubl = edit(
        ubl,
        UBL_MEANS_END,
        UBL_MEANS_END
        + ubl_means("58", OTHER_IBAN).replace(
            b"</cbc:PaymentMeansCode>", b"</cbc:PaymentMeansCode><cbc:PaymentID>R-2</cbc:PaymentID>"
        ),
    )
    for data, findings in ((cii, ["BT-82"]), (ubl, ["BT-83"])):
        result = read_invoice(data)
        payment = result.invoice.payment_instructions
        assert payment is not None
        assert payment.credit_transfers == (
            CreditTransfer(account_id=IBAN),
            CreditTransfer(account_id=OTHER_IBAN),
        )
        assert (payment.means_text, payment.remittance_information) == (
            ("SEPA", None) if data is cii else ("SEPA", "R-1")
        )
        assert dropped(result) == findings


# REQ-003-D110, REQ-003-D115
def test_a_ubl_creditor_identifier_without_a_mandate_is_dropped() -> None:
    """Without a direct debit there is no BT-90; a scheme counts with whitespace removed."""
    for scheme in (b"SEPA", b" SEPA "):
        data = edit(
            UBL,
            UBL_SELLER_ENDPOINT,
            UBL_SELLER_ENDPOINT
            + b'<cac:PartyIdentification><cbc:ID schemeID="'
            + scheme
            + b'">DE98ZZZ09999999999</cbc:ID></cac:PartyIdentification>',
        )
        result = read_invoice(data)
        assert result.invoice.seller is not None
        assert result.invoice.seller.identifiers == ()
        assert result.invoice.payment_instructions is not None
        assert result.invoice.payment_instructions.direct_debit is None
        assert dropped(result) == ["BT-90"]


# REQ-003-D113
def test_a_cii_bic_without_an_account_is_dropped() -> None:
    data = edit(
        CII,
        CII_MEANS_END,
        CII_MEANS_END + b"<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>58</ram:TypeCode>"
        b"<ram:PayeeSpecifiedCreditorFinancialInstitution><ram:BICID>EXMPDEFFXXX</ram:BICID>"
        b"</ram:PayeeSpecifiedCreditorFinancialInstitution>"
        b"</ram:SpecifiedTradeSettlementPaymentMeans>",
    )
    result = read_invoice(data)
    assert result.invoice.payment_instructions is not None
    assert result.invoice.payment_instructions.credit_transfers == (
        CreditTransfer(account_id=IBAN),
    )
    assert dropped(result) == ["BT-86"]


# REQ-003-PRS-F012: preceding invoices, delivery and invoicing period

CII_SUMMATION_END = b"</ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
UBL_SUPPLIER_START = b"<cac:AccountingSupplierParty>"
UBL_MEANS_START = b"<cac:PaymentMeans>"


# REQ-003-D095, REQ-003-D101
def test_preceding_invoices() -> None:
    """CII D16B holds one; UBL any number, here one without its date."""
    cii = edit(
        CII,
        CII_SUMMATION_END,
        CII_SUMMATION_END
        + b"<ram:InvoiceReferencedDocument><ram:IssuerAssignedID>R-0</ram:IssuerAssignedID>"
        b'<ram:FormattedIssueDateTime><qdt:DateTimeString format="102">20160301'
        b"</qdt:DateTimeString></ram:FormattedIssueDateTime></ram:InvoiceReferencedDocument>",
    )
    ubl = edit(
        UBL,
        UBL_SUPPLIER_START,
        b"<cac:BillingReference><cac:InvoiceDocumentReference><cbc:ID>R-0</cbc:ID>"
        b"<cbc:IssueDate>2016-03-01</cbc:IssueDate></cac:InvoiceDocumentReference>"
        b"</cac:BillingReference><cac:BillingReference><cac:InvoiceDocumentReference>"
        b"<cbc:ID>R-00</cbc:ID></cac:InvoiceDocumentReference></cac:BillingReference>"
        + UBL_SUPPLIER_START,
    )
    first = PrecedingInvoice(number="R-0", issue_date=date(2016, 3, 1))
    for data, expected in ((cii, (first,)), (ubl, (first, PrecedingInvoice(number="R-00")))):
        result = read_invoice(data)
        assert result.invoice.preceding_invoices == expected
        assert result.findings == ()


# REQ-003-D095
def test_a_preceding_invoice_without_its_terms_is_left_out() -> None:
    """A reference holding only what the model doesn't read is no preceding invoice."""
    cii = edit(
        CII,
        CII_SUMMATION_END,
        CII_SUMMATION_END + b"<ram:InvoiceReferencedDocument><ram:TypeCode>380</ram:TypeCode>"
        b"</ram:InvoiceReferencedDocument>",
    )
    ubl = edit(
        UBL,
        UBL_SUPPLIER_START,
        b"<cac:BillingReference><cac:InvoiceDocumentReference><cbc:ID> </cbc:ID>"
        b"<cbc:DocumentTypeCode>380</cbc:DocumentTypeCode></cac:InvoiceDocumentReference>"
        b"</cac:BillingReference>" + UBL_SUPPLIER_START,
    )
    for data in (cii, ubl):
        assert read_invoice(data).invoice.preceding_invoices == ()


def delivered(cii_location: bytes, ubl_location: bytes) -> tuple[bytes, bytes]:
    """01.01a with delivery information and an invoicing period, in both syntaxes."""
    cii = edit(
        CII,
        b"<ram:ApplicableHeaderTradeDelivery/>",
        b"<ram:ApplicableHeaderTradeDelivery><ram:ShipToTradeParty>"
        + cii_location
        + b"<ram:Name>Example Lager</ram:Name><ram:PostalTradeAddress>"
        b"<ram:PostcodeCode>12345</ram:PostcodeCode><ram:LineOne>Lagerstr. 1</ram:LineOne>"
        b"<ram:CityName>Example City</ram:CityName><ram:CountryID>DE</ram:CountryID>"
        b"</ram:PostalTradeAddress></ram:ShipToTradeParty><ram:ActualDeliverySupplyChainEvent>"
        b'<ram:OccurrenceDateTime><udt:DateTimeString format="102">20160401</udt:DateTimeString>'
        b"</ram:OccurrenceDateTime></ram:ActualDeliverySupplyChainEvent>"
        b"</ram:ApplicableHeaderTradeDelivery>",
    )
    cii = edit(
        cii,
        b"<ram:SpecifiedTradePaymentTerms>",
        b'<ram:BillingSpecifiedPeriod><ram:StartDateTime><udt:DateTimeString format="102">'
        b"20160301</udt:DateTimeString></ram:StartDateTime><ram:EndDateTime>"
        b'<udt:DateTimeString format="102">20160331</udt:DateTimeString></ram:EndDateTime>'
        b"</ram:BillingSpecifiedPeriod><ram:SpecifiedTradePaymentTerms>",
    )
    ubl = edit(
        UBL,
        UBL_MEANS_START,
        b"<cac:InvoicePeriod><cbc:StartDate>2016-03-01</cbc:StartDate>"
        b"<cbc:EndDate>2016-03-31</cbc:EndDate></cac:InvoicePeriod><cac:Delivery>"
        b"<cbc:ActualDeliveryDate>2016-04-01</cbc:ActualDeliveryDate><cac:DeliveryLocation>"
        + ubl_location
        + b"<cac:Address><cbc:StreetName>Lagerstr. 1</cbc:StreetName>"
        b"<cbc:CityName>Example City</cbc:CityName><cbc:PostalZone>12345</cbc:PostalZone>"
        b"<cac:Country><cbc:IdentificationCode>DE</cbc:IdentificationCode></cac:Country>"
        b"</cac:Address></cac:DeliveryLocation><cac:DeliveryParty><cac:PartyName>"
        b"<cbc:Name>Example Lager</cbc:Name></cac:PartyName></cac:DeliveryParty></cac:Delivery>"
        + UBL_MEANS_START,
    )
    return cii, ubl


DELIVERY = Delivery(
    party_name="Example Lager",
    date=date(2016, 4, 1),
    address_line_1="Lagerstr. 1",
    city="Example City",
    post_code="12345",
    country_code="DE",
)


# REQ-003-D096
def test_delivery_and_invoicing_period() -> None:
    for location, cii_location, ubl_location in (
        (
            Identifier(value="4000001000005", scheme="0088"),
            b'<ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>',
            b'<cbc:ID schemeID="0088">4000001000005</cbc:ID>',
        ),
        (Identifier(value="L-1"), b"<ram:ID>L-1</ram:ID>", b"<cbc:ID>L-1</cbc:ID>"),
    ):
        for data in delivered(cii_location, ubl_location):
            result = read_invoice(data)
            assert result.invoice.delivery == replace(DELIVERY, location=location)
            assert result.invoice.invoicing_period == Period(
                start=date(2016, 3, 1), end=date(2016, 3, 31)
            )
            assert result.findings == ()


# REQ-003-D098
def test_a_second_ubl_delivery_is_dropped() -> None:
    _, ubl = delivered(b"", b"")
    ubl = edit(
        ubl,
        b"</cac:Delivery>",
        b"</cac:Delivery><cac:Delivery><cbc:ActualDeliveryDate>2016-04-02"
        b"</cbc:ActualDeliveryDate></cac:Delivery>",
    )
    result = read_invoice(ubl)
    assert result.invoice.delivery == DELIVERY
    assert dropped(result) == ["BG-13"]


# REQ-003-D097
def test_a_ubl_delivery_and_period_without_the_models_terms_dont_count() -> None:
    """A first cac:Delivery or cac:InvoicePeriod holding none of its group's terms, such as a
    cac:InvoicePeriod holding only BT-8, leaves the group to the next one."""
    _, ubl = delivered(b"", b"")
    ubl = edit(
        ubl,
        b"<cac:InvoicePeriod><cbc:StartDate>",
        b"<cac:InvoicePeriod><cbc:DescriptionCode>35</cbc:DescriptionCode></cac:InvoicePeriod>"
        b"<cac:InvoicePeriod><cbc:StartDate>",
    )
    ubl = edit(
        ubl, b"<cac:Delivery>", b"<cac:Delivery><cbc:ID>D-1</cbc:ID></cac:Delivery><cac:Delivery>"
    )
    result = read_invoice(ubl)
    assert result.invoice.delivery == DELIVERY
    assert result.invoice.invoicing_period == Period(start=date(2016, 3, 1), end=date(2016, 3, 31))
    assert result.invoice.vat_point_date_code == "35"
    assert dropped(result) == []


# An allowance's or a charge's VAT category in the tests: standard rated, 7 %.
STANDARD_RATE = AllowanceCharge(vat_category_code="S", vat_rate=Decimal(7))


CII_STANDARD_RATE = (
    b"<ram:CategoryTradeTax><ram:TypeCode>VAT</ram:TypeCode><ram:CategoryCode>S</ram:CategoryCode>"
    b"<ram:RateApplicablePercent>7</ram:RateApplicablePercent></ram:CategoryTradeTax>"
)
UBL_STANDARD_RATE = (
    b"<cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>7</cbc:Percent>"
    b"<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:TaxCategory>"
)


def cii_allowance_charge(
    indicator: bytes,
    amount: bytes,
    terms: bytes = b"",
    after: bytes = b"",
    tax: bytes = CII_STANDARD_RATE,
) -> bytes:
    """An allowance or a charge with `terms` before its amount and `after` after it, and the VAT
    category `tax`, which a line's has none of."""
    return (
        b"<ram:SpecifiedTradeAllowanceCharge><ram:ChargeIndicator><udt:Indicator>"
        + indicator
        + b"</udt:Indicator></ram:ChargeIndicator>"
        + terms
        + b"<ram:ActualAmount>"
        + amount
        + b"</ram:ActualAmount>"
        + after
        + tax
        + b"</ram:SpecifiedTradeAllowanceCharge>"
    )


def ubl_allowance_charge(
    indicator: bytes,
    amount: bytes,
    terms: bytes = b"",
    after: bytes = b"",
    tax: bytes = UBL_STANDARD_RATE,
) -> bytes:
    """An allowance or a charge with `terms` before its amount and `after` after it, and the VAT
    category `tax`, which a line's has none of."""
    return (
        b"<cac:AllowanceCharge><cbc:ChargeIndicator>"
        + indicator
        + b"</cbc:ChargeIndicator>"
        + terms
        + b'<cbc:Amount currencyID="EUR">'
        + amount
        + b"</cbc:Amount>"
        + after
        + tax
        + b"</cac:AllowanceCharge>"
    )


def with_allowances_and_charges(cii: list[bytes], ubl: list[bytes]) -> tuple[bytes, bytes]:
    """01.01a with these allowances and charges, in both syntaxes."""
    return (
        edit(
            CII,
            b"<ram:SpecifiedTradePaymentTerms>",
            b"".join(cii) + b"<ram:SpecifiedTradePaymentTerms>",
        ),
        edit(UBL, UBL_TAX_TOTAL_START, b"".join(ubl) + UBL_TAX_TOTAL_START),
    )


# REQ-003-D042
def test_allowances_and_charges() -> None:
    """Each term in its syntax's order: in CII the percentage and the base amount before the
    amount, the reason code and the reason after it; in UBL the reason code, the reason and the
    percentage before the amount, the base amount after it."""
    cii, ubl = with_allowances_and_charges(
        [
            cii_allowance_charge(
                b"false",
                b"10.00",
                b"<ram:CalculationPercent>5</ram:CalculationPercent>"
                b"<ram:BasisAmount>200.00</ram:BasisAmount>",
                b"<ram:ReasonCode>95</ram:ReasonCode><ram:Reason>Rabatt</ram:Reason>",
            ),
            cii_allowance_charge(
                b"true",
                b"4.50",
                b"<ram:CalculationPercent>1.5</ram:CalculationPercent>"
                b"<ram:BasisAmount>300.00</ram:BasisAmount>",
                b"<ram:ReasonCode>FC</ram:ReasonCode><ram:Reason>Fracht</ram:Reason>",
            ),
            cii_allowance_charge(b"false", b"1.00"),
        ],
        [
            ubl_allowance_charge(
                b"false",
                b"10.00",
                b"<cbc:AllowanceChargeReasonCode>95</cbc:AllowanceChargeReasonCode>"
                b"<cbc:AllowanceChargeReason>Rabatt</cbc:AllowanceChargeReason>"
                b"<cbc:MultiplierFactorNumeric>5</cbc:MultiplierFactorNumeric>",
                b'<cbc:BaseAmount currencyID="EUR">200.00</cbc:BaseAmount>',
            ),
            ubl_allowance_charge(
                b"true",
                b"4.50",
                b"<cbc:AllowanceChargeReasonCode>FC</cbc:AllowanceChargeReasonCode>"
                b"<cbc:AllowanceChargeReason>Fracht</cbc:AllowanceChargeReason>"
                b"<cbc:MultiplierFactorNumeric>1.5</cbc:MultiplierFactorNumeric>",
                b'<cbc:BaseAmount currencyID="EUR">300.00</cbc:BaseAmount>',
            ),
            ubl_allowance_charge(b"false", b"1.00"),
        ],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.allowances == (
            replace(
                STANDARD_RATE,
                amount=Decimal("10.00"),
                base_amount=Decimal("200.00"),
                percentage=Decimal(5),
                reason="Rabatt",
                reason_code="95",
            ),
            replace(STANDARD_RATE, amount=Decimal("1.00")),
        )
        assert result.invoice.charges == (
            replace(
                STANDARD_RATE,
                amount=Decimal("4.50"),
                base_amount=Decimal("300.00"),
                percentage=Decimal("1.5"),
                reason="Fracht",
                reason_code="FC",
            ),
        )
        assert result.findings == ()


# REQ-003-D042
@pytest.mark.parametrize("neither", [b"yes", b"TRUE"])
def test_the_charge_indicator_takes_the_values_of_xs_boolean(neither: bytes) -> None:
    """`1` is a charge, `0` an allowance; any other value makes neither, `TRUE` too, which is left
    out, and the ones before and after it are read."""
    cii, ubl = with_allowances_and_charges(
        [
            cii_allowance_charge(b"1", b"4.50"),
            cii_allowance_charge(neither, b"2.00"),
            cii_allowance_charge(b" 0 ", b"1.00"),
        ],
        [
            ubl_allowance_charge(b"1", b"4.50"),
            ubl_allowance_charge(neither, b"2.00"),
            ubl_allowance_charge(b" 0 ", b"1.00"),
        ],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.allowances == (replace(STANDARD_RATE, amount=Decimal("1.00")),)
        assert result.invoice.charges == (replace(STANDARD_RATE, amount=Decimal("4.50")),)
        assert dropped(result) == ["BG-20/BG-21"]


# REQ-003-D047
def test_the_charge_indicator_is_read_as_any_term() -> None:
    """The first indicator holding a value counts, a further one is left out with a finding, and
    one holding elements is no value, so its allowance or charge is left out."""
    cii, ubl = with_allowances_and_charges(
        [
            cii_allowance_charge(b"true</udt:Indicator><udt:Indicator>false", b"4.50"),
            cii_allowance_charge(b"</udt:Indicator><udt:Indicator>false", b"1.00"),
            cii_allowance_charge(b"<ram:Name>true</ram:Name>", b"2.00"),
        ],
        [
            ubl_allowance_charge(b"true</cbc:ChargeIndicator><cbc:ChargeIndicator>false", b"4.50"),
            ubl_allowance_charge(b"</cbc:ChargeIndicator><cbc:ChargeIndicator>false", b"1.00"),
            ubl_allowance_charge(b"<cbc:Name>true</cbc:Name>", b"2.00"),
        ],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.allowances == (replace(STANDARD_RATE, amount=Decimal("1.00")),)
        assert result.invoice.charges == (replace(STANDARD_RATE, amount=Decimal("4.50")),)
        assert dropped(result) == ["BG-20/BG-21", "BG-20/BG-21"]
        assert [f.rule for f in result.findings if f.rule == "HAFL-VALUE"] == ["HAFL-VALUE"]


# REQ-003-D025, REQ-003-D048
def test_an_allowances_vat_category_is_the_first_of_vat() -> None:
    """A tax category of another tax is left out, as is a further one of VAT, each with a
    finding."""
    cii, ubl = with_allowances_and_charges(
        [
            cii_allowance_charge(
                b"false",
                b"1.00",
                after=b"<ram:CategoryTradeTax><ram:TypeCode>LOC</ram:TypeCode>"
                b"<ram:CategoryCode>Z</ram:CategoryCode>"
                b"<ram:RateApplicablePercent>3</ram:RateApplicablePercent></ram:CategoryTradeTax>",
            ),
            cii_allowance_charge(
                b"true",
                b"4.50",
                after=b"<ram:CategoryTradeTax><ram:TypeCode>VAT</ram:TypeCode>"
                b"<ram:CategoryCode>Z</ram:CategoryCode>"
                b"<ram:RateApplicablePercent>0</ram:RateApplicablePercent></ram:CategoryTradeTax>",
            ),
        ],
        [
            ubl_allowance_charge(
                b"false",
                b"1.00",
                after=b"<cac:TaxCategory><cbc:ID>Z</cbc:ID><cbc:Percent>3</cbc:Percent>"
                b"<cac:TaxScheme><cbc:ID>LOC</cbc:ID></cac:TaxScheme></cac:TaxCategory>",
            ),
            ubl_allowance_charge(
                b"true",
                b"4.50",
                after=b"<cac:TaxCategory><cbc:ID>Z</cbc:ID><cbc:Percent>0</cbc:Percent>"
                b"<cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:TaxCategory>",
            ),
        ],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.allowances == (replace(STANDARD_RATE, amount=Decimal("1.00")),)
        assert result.invoice.charges == (
            AllowanceCharge(amount=Decimal("4.50"), vat_category_code="Z", vat_rate=Decimal(0)),
        )
        assert dropped(result) == ["BT-95", "BT-102"]


# REQ-003-D010, REQ-003-D011
def test_a_tax_vat_counts_in_any_case() -> None:
    """REQ-003-PRS-F002: CEN's rules compare the type code and the tax scheme in upper case, so
    `vat` is VAT; the tax scheme is the first one holding a value."""
    data = CII.replace(b"<ram:TypeCode>VAT</ram:TypeCode>", b"<ram:TypeCode>vat</ram:TypeCode>")
    assert read_invoice(data) == read_invoice(CII)
    lower = UBL_SUBTOTAL.replace(b"<cbc:ID>VAT</cbc:ID>", b"<cbc:ID> vat </cbc:ID>")
    assert read_invoice(edit(UBL, UBL_SUBTOTAL, lower)) == read_invoice(UBL)
    cii, ubl = with_allowances_and_charges(
        [
            cii_allowance_charge(
                b"false",
                b"1.00",
                after=b"<ram:CategoryTradeTax><ram:TypeCode> vat </ram:TypeCode>"
                b"<ram:CategoryCode>Z</ram:CategoryCode>"
                b"<ram:RateApplicablePercent>0</ram:RateApplicablePercent></ram:CategoryTradeTax>",
            ),
        ],
        [
            ubl_allowance_charge(
                b"false",
                b"1.00",
                after=b"<cac:TaxCategory><cbc:ID>Z</cbc:ID><cbc:Percent>0</cbc:Percent>"
                b"<cac:TaxScheme><cbc:ID> vat </cbc:ID></cac:TaxScheme></cac:TaxCategory>",
            ),
        ],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.allowances == (
            AllowanceCharge(amount=Decimal("1.00"), vat_category_code="Z", vat_rate=Decimal(0)),
        )
        assert dropped(result) == ["BT-95"]
    ubl = with_allowances_and_charges(
        [],
        [
            ubl_allowance_charge(
                b"true",
                b"4.50",
                after=b"<cac:TaxCategory><cbc:ID>Z</cbc:ID><cbc:Percent>0</cbc:Percent>"
                b"<cac:TaxScheme><cbc:ID/></cac:TaxScheme>"
                b"<cac:TaxScheme><cbc:ID>LOC</cbc:ID></cac:TaxScheme></cac:TaxCategory>",
            ),
        ],
    )[1]
    result = read_invoice(ubl)
    assert result.invoice.charges == (replace(STANDARD_RATE, amount=Decimal("4.50")),)
    assert dropped(result) == ["BT-102"]


# REQ-003-D042, REQ-003-D124
def test_a_ubl_lines_allowance_isnt_the_invoices() -> None:
    """It is the line's (BG-27), whose VAT category EN 16931 doesn't give it: not read."""
    ubl = edit(
        UBL,
        b"</cac:OrderLineReference>",
        b"</cac:OrderLineReference>" + ubl_allowance_charge(b"false", b"1.00"),
    )
    result = read_invoice(ubl)
    assert result.invoice.allowances == ()
    assert result.invoice.lines[0].allowances == (AllowanceCharge(amount=Decimal("1.00")),)
    assert result.findings == ()


# REQ-003-PRS-F014: a line's price and item details

CII_SELLER_ITEM = b"<ram:SellerAssignedID>246</ram:SellerAssignedID>"
CII_NET_PRICE = b"<ram:NetPriceProductTradePrice>"
CII_NET_END = b"</ram:NetPriceProductTradePrice>"
UBL_SELLER_ITEM = b"<cac:SellersItemIdentification>"
UBL_PRICE_AMOUNT = b'<cbc:PriceAmount currencyID="EUR">288.79</cbc:PriceAmount>'
FIRST_LINE_PERIOD = Period(start=date(2016, 1, 1), end=date(2016, 12, 31))
FIRST_LINE = InvoiceLine(
    id="Zeitschrift [...]",
    note="Die letzte Lieferung im Rahmen des abgerechneten Abonnements erfolgt in 12/2016"
    " Lieferung erfolgt / erfolgte direkt vom Verlag",
    quantity=Decimal(1),
    unit_code="XPP",
    net_amount=Decimal("288.79"),
    purchase_order_line_reference="6171175.1",
    period=FIRST_LINE_PERIOD,
    net_price=Decimal("288.79"),
    vat_category_code="S",
    vat_rate=Decimal(7),
    item_name="Zeitschrift [...]",
    item_description="Zeitschrift Inland",
    seller_item_id="246",
    item_classifications=(ItemClassification(value="0721-880X", scheme="IB"),),
)


def cii_gross_price(*parts: bytes) -> bytes:
    """01.01a with a gross price of these parts before the first line's net price."""
    return CII.replace(
        CII_NET_PRICE,
        b"<ram:GrossPriceProductTradePrice>"
        + b"".join(parts)
        + b"</ram:GrossPriceProductTradePrice>"
        + CII_NET_PRICE,
        1,
    )


def cii_price_allowance(indicator: bytes | None, amount: bytes) -> bytes:
    """An allowance on the price; without its charge indicator where `indicator` is None."""
    return (
        b"<ram:AppliedTradeAllowanceCharge>"
        + (
            b""
            if indicator is None
            else b"<ram:ChargeIndicator><udt:Indicator>"
            + indicator
            + b"</udt:Indicator></ram:ChargeIndicator>"
        )
        + b"<ram:ActualAmount>"
        + amount
        + b"</ram:ActualAmount></ram:AppliedTradeAllowanceCharge>"
    )


def ubl_price_allowance(indicator: bytes, amount: bytes, base_amount: bytes) -> bytes:
    return (
        b"<cac:AllowanceCharge><cbc:ChargeIndicator>"
        + indicator
        + b'</cbc:ChargeIndicator><cbc:Amount currencyID="EUR">'
        + amount
        + b'</cbc:Amount><cbc:BaseAmount currencyID="EUR">'
        + base_amount
        + b"</cbc:BaseAmount></cac:AllowanceCharge>"
    )


def ubl_price(*parts: bytes) -> bytes:
    """01.01a with these parts after the first line's net price."""
    return UBL.replace(UBL_PRICE_AMOUNT, UBL_PRICE_AMOUNT + b"".join(parts), 1)


# REQ-003-D123
def test_a_lines_note_price_and_item_details() -> None:
    """Every term of BT-127 and BG-26 to BG-31 the model holds, BG-26 from 01.01a's first line;
    the gross price less the discount is the net price."""
    cii = cii_gross_price(
        b"<ram:ChargeAmount>300.00</ram:ChargeAmount>",
        b'<ram:BasisQuantity unitCode="XPP">1</ram:BasisQuantity>',
        cii_price_allowance(b"false", b"11.21"),
    ).replace(
        CII_SELLER_ITEM,
        b'<ram:GlobalID schemeID="0160">4000001000005</ram:GlobalID>'
        + CII_SELLER_ITEM
        + b"<ram:BuyerAssignedID>B-246</ram:BuyerAssignedID>",
        1,
    )
    ubl = ubl_price(
        b'<cbc:BaseQuantity unitCode="XPP">1</cbc:BaseQuantity>',
        ubl_price_allowance(b"false", b"11.21", b"300.00"),
    )
    # In UBL's order: the buyer's identifier, the seller's, then the standard one.
    ubl = edit(
        ubl,
        UBL_SELLER_ITEM,
        b"<cac:BuyersItemIdentification><cbc:ID>B-246</cbc:ID></cac:BuyersItemIdentification>"
        + UBL_SELLER_ITEM,
    )
    ubl = edit(
        ubl,
        b"</cac:SellersItemIdentification>",
        b"</cac:SellersItemIdentification><cac:StandardItemIdentification>"
        b'<cbc:ID schemeID="0160">4000001000005</cbc:ID></cac:StandardItemIdentification>',
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0] == replace(
            FIRST_LINE,
            price_discount=Decimal("11.21"),
            gross_price=Decimal("300.00"),
            base_quantity=Decimal(1),
            base_quantity_unit_code="XPP",
            buyer_item_id="B-246",
            standard_item_id=Identifier(value="4000001000005", scheme="0160"),
        )
        assert result.findings == ()


# REQ-003-D168
def test_a_rounding_amount_of_zero_is_zero() -> None:
    cii = edit(
        CII,
        b"<ram:GrandTotalAmount>",
        b"<ram:RoundingAmount>0</ram:RoundingAmount><ram:GrandTotalAmount>",
    )
    ubl = edit(
        UBL,
        b"<cbc:PayableAmount ",
        b'<cbc:PayableRoundingAmount currencyID="EUR">0</cbc:PayableRoundingAmount>'
        b"<cbc:PayableAmount ",
    )
    for data in (cii, ubl):
        totals = read_invoice(data).invoice.totals
        assert totals is not None
        assert totals.rounding_amount == Decimal(0)


# REQ-003-D123, REQ-003-D129
def test_a_credit_notes_item_details() -> None:
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    end = b"</cac:SellersItemIdentification>"
    note = edit(
        note,
        end,
        end + b"<cac:OriginCountry><cbc:IdentificationCode>FR</cbc:IdentificationCode>"
        b"</cac:OriginCountry><cac:CommodityClassification>"
        b'<cbc:ItemClassificationCode listID="HS" listVersionID="2022">49021000'
        b"</cbc:ItemClassificationCode></cac:CommodityClassification>",
    )
    result = read_invoice(note)
    line = result.invoice.lines[0]
    assert (line.item_description, line.seller_item_id) == ("Exonération du versement du PP", "V55")
    assert line.net_price == Decimal("100.11")
    assert (line.item_classifications, line.item_country_of_origin) == ((HS,), "FR")
    assert result.findings == ()


# REQ-003-PRS-F014: an item's classification and country of origin

CII_CLASSIFICATION_END = b"</ram:DesignatedProductClassification>"
UBL_CLASSIFICATION = b"<cac:CommodityClassification>"
UBL_CLASSIFICATION_END = b"</cac:CommodityClassification>"
HS = ItemClassification(value="49021000", scheme="HS", scheme_version="2022")


def cii_classification(code: bytes, after: bytes = b"") -> bytes:
    """01.01a with a further classification of this ram:ClassCode after the first line's, and
    `after` after it."""
    return edit(
        CII,
        CII_CLASSIFICATION_END,
        CII_CLASSIFICATION_END
        + b"<ram:DesignatedProductClassification>"
        + code
        + CII_CLASSIFICATION_END
        + after,
    )


def ubl_classification(code: bytes) -> bytes:
    """01.01a with a further classification of this cbc:ItemClassificationCode after the first
    line's."""
    return edit(
        UBL,
        UBL_CLASSIFICATION_END,
        UBL_CLASSIFICATION_END + UBL_CLASSIFICATION + code + UBL_CLASSIFICATION_END,
    )


# REQ-003-D123, REQ-003-D126
def test_an_items_classifications_and_country_of_origin() -> None:
    """01.01a's classification, then one with a scheme version, in document order."""
    cii = cii_classification(
        b'<ram:ClassCode listID="HS" listVersionID="2022">49021000</ram:ClassCode>',
        b"<ram:OriginTradeCountry><ram:ID>DE</ram:ID></ram:OriginTradeCountry>",
    )
    # In UBL's order: the country of origin before the classifications.
    ubl = ubl_classification(
        b'<cbc:ItemClassificationCode listID="HS" listVersionID="2022">49021000'
        b"</cbc:ItemClassificationCode>"
    ).replace(
        UBL_CLASSIFICATION,
        b"<cac:OriginCountry><cbc:IdentificationCode>DE</cbc:IdentificationCode>"
        b"</cac:OriginCountry>" + UBL_CLASSIFICATION,
        1,
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0] == replace(
            FIRST_LINE,
            item_classifications=(*FIRST_LINE.item_classifications, HS),
            item_country_of_origin="DE",
        )
        assert result.invoice.lines[1].item_classifications == ()
        assert result.findings == ()


# REQ-003-D127
@pytest.mark.parametrize(
    ("cii", "ubl", "expected"),
    [
        (
            b"<ram:ClassCode>49021000</ram:ClassCode>",
            b"<cbc:ItemClassificationCode>49021000</cbc:ItemClassificationCode>",
            ItemClassification(value="49021000"),
        ),
        (
            b'<ram:ClassCode listID="HS" listVersionID="2022"> </ram:ClassCode>',
            b'<cbc:ItemClassificationCode listID="HS" listVersionID="2022"> '
            b"</cbc:ItemClassificationCode>",
            None,
        ),
    ],
    ids=["without-a-scheme", "only-a-scheme"],
)
def test_an_item_classification_with_a_part_missing(
    cii: bytes, ubl: bytes, expected: ItemClassification | None
) -> None:
    """One without a scheme is read, which BR-65 reports; one without its value is not."""
    for data in (cii_classification(cii), ubl_classification(ubl)):
        result = read_invoice(data)
        assert result.invoice.lines[0].item_classifications == (
            *FIRST_LINE.item_classifications,
            *(() if expected is None else (expected,)),
        )
        assert result.findings == ()


# REQ-003-D128
def test_an_items_second_country_of_origin_is_dropped() -> None:
    def cii_origin(code: bytes) -> bytes:
        return b"<ram:OriginTradeCountry><ram:ID>" + code + b"</ram:ID></ram:OriginTradeCountry>"

    def ubl_origin(code: bytes) -> bytes:
        return (
            b"<cac:OriginCountry><cbc:IdentificationCode>"
            + code
            + b"</cbc:IdentificationCode></cac:OriginCountry>"
        )

    cii = edit(
        CII, CII_CLASSIFICATION_END, CII_CLASSIFICATION_END + cii_origin(b"DE") + cii_origin(b"IT")
    )
    ubl = edit(UBL, UBL_CLASSIFICATION, ubl_origin(b"DE") + ubl_origin(b"IT") + UBL_CLASSIFICATION)
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0].item_country_of_origin == "DE"
        assert dropped(result) == ["BT-159"]


# REQ-003-D128
@pytest.mark.parametrize(
    ("cii", "ubl", "term"),
    [
        (
            cii_classification(
                b'<ram:ClassCode listID="HS"><ram:Name>49021000</ram:Name></ram:ClassCode>'
            ),
            ubl_classification(
                b'<cbc:ItemClassificationCode listID="HS"><cbc:Name>49021000</cbc:Name>'
                b"</cbc:ItemClassificationCode>"
            ),
            "BT-158",
        ),
        (
            edit(
                CII,
                CII_CLASSIFICATION_END,
                CII_CLASSIFICATION_END
                + b"<ram:OriginTradeCountry><ram:ID><ram:Name>DE</ram:Name></ram:ID>"
                b"</ram:OriginTradeCountry>",
            ),
            edit(
                UBL,
                UBL_CLASSIFICATION,
                b"<cac:OriginCountry><cbc:IdentificationCode><cbc:Name>DE</cbc:Name>"
                b"</cbc:IdentificationCode></cac:OriginCountry>" + UBL_CLASSIFICATION,
            ),
            "BT-159",
        ),
    ],
    ids=["classification", "country-of-origin"],
)
def test_an_item_term_holding_an_element_is_missing(cii: bytes, ubl: bytes, term: str) -> None:
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0] == FIRST_LINE
        assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-VALUE", term)]


# REQ-003-PRS-F014: an item's attributes

CII_ITEM_DESCRIPTION = b"<ram:Description>Zeitschrift Inland</ram:Description>"
COLOUR = ItemAttribute(name="Farbe", value="Rot")
SIZE = ItemAttribute(name="Größe", value="XL")


def cii_attribute(*parts: bytes) -> bytes:
    return (
        b"<ram:ApplicableProductCharacteristic>"
        + b"".join(parts)
        + b"</ram:ApplicableProductCharacteristic>"
    )


def ubl_attribute(*parts: bytes) -> bytes:
    return b"<cac:AdditionalItemProperty>" + b"".join(parts) + b"</cac:AdditionalItemProperty>"


def with_attributes(cii: list[bytes], ubl: list[bytes]) -> tuple[bytes, bytes]:
    """01.01a with these attributes on its first line's item, in both syntaxes."""
    return (
        edit(CII, CII_ITEM_DESCRIPTION, CII_ITEM_DESCRIPTION + b"".join(cii)),
        # In UBL's order: the attributes last in the item.
        UBL.replace(b"</cac:Item>", b"".join(ubl) + b"</cac:Item>", 1),
    )


def cii_name_value(name: bytes, value: bytes) -> bytes:
    return cii_attribute(
        b"<ram:Description>" + name + b"</ram:Description><ram:Value>" + value + b"</ram:Value>"
    )


def ubl_name_value(name: bytes, value: bytes) -> bytes:
    return ubl_attribute(b"<cbc:Name>" + name + b"</cbc:Name><cbc:Value>" + value + b"</cbc:Value>")


# REQ-003-D130
def test_an_items_attributes() -> None:
    cii, ubl = with_attributes(
        [cii_name_value(b"Farbe", b"Rot"), cii_name_value("Größe".encode(), b"XL")],
        [ubl_name_value(b"Farbe", b"Rot"), ubl_name_value("Größe".encode(), b"XL")],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0] == replace(FIRST_LINE, item_attributes=(COLOUR, SIZE))
        assert result.invoice.lines[1].item_attributes == ()
        assert result.findings == ()


# REQ-003-D130
def test_a_credit_notes_item_attribute() -> None:
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    note = edit(note, b"</cac:Item>", ubl_name_value(b"Farbe", b"Rot") + b"</cac:Item>")
    result = read_invoice(note)
    assert result.invoice.lines[0].item_attributes == (
        ItemAttribute(name="2", value="Contributions - précompte professionnel"),
        COLOUR,
    )
    assert result.findings == ()


# REQ-003-D131
@pytest.mark.parametrize(
    ("cii", "ubl", "expected"),
    [
        (
            cii_attribute(b"<ram:Description>Farbe</ram:Description>"),
            ubl_attribute(b"<cbc:Name>Farbe</cbc:Name>"),
            (ItemAttribute(name="Farbe"),),
        ),
        (
            cii_attribute(b"<ram:Value>Rot</ram:Value>"),
            ubl_attribute(b"<cbc:Value>Rot</cbc:Value>"),
            (ItemAttribute(value="Rot"),),
        ),
        (
            cii_attribute(b"<ram:Description> </ram:Description><ram:Value/>"),
            ubl_attribute(b"<cbc:Name> </cbc:Name><cbc:Value/>"),
            (),
        ),
    ],
    ids=["only-a-name", "only-a-value", "neither"],
)
def test_an_item_attribute_with_a_part_missing(
    cii: bytes, ubl: bytes, expected: tuple[ItemAttribute, ...]
) -> None:
    """One with only a name or only a value is read, which BR-54 reports, or for a UBL one
    without its name UBL's XML Schema, which requires it; one with neither is not read."""
    for data in with_attributes([cii], [ubl]):
        result = read_invoice(data)
        assert result.invoice.lines[0].item_attributes == expected
        assert result.findings == ()
        rules = {finding.rule for finding in validate(data)}
        assert bool(rules & {"BR-54", "HAFL-XSD"}) == bool(expected)


# REQ-003-D132
@pytest.mark.parametrize(
    ("parts", "expected", "term"),
    [
        (
            b'<ram:Description>Gewicht</ram:Description><ram:ValueMeasure unitCode="KGM">5'
            b"</ram:ValueMeasure>",
            ItemAttribute(name="Gewicht"),
            "BT-161",
        ),
        (
            b"<ram:TypeCode>WT</ram:TypeCode><ram:Value>5 kg</ram:Value>",
            ItemAttribute(value="5 kg"),
            "BT-160",
        ),
    ],
    ids=["value-measure", "type-code"],
)
def test_an_extended_item_attributes_other_forms_are_dropped(
    parts: bytes, expected: ItemAttribute, term: str
) -> None:
    """Factur-X EXTENDED allows a name as ram:TypeCode and a value as ram:ValueMeasure, which
    aren't EN 16931's terms: left out with a finding."""
    cii, _ = with_attributes([cii_attribute(parts)], [])
    result = read_invoice(cii)
    assert result.invoice.lines[0].item_attributes == (expected,)
    assert dropped(result) == [term]


# REQ-003-D133
def test_an_item_attributes_second_value_is_dropped() -> None:
    cii, ubl = with_attributes(
        [
            cii_attribute(
                b"<ram:Description>Farbe</ram:Description><ram:Value>Rot</ram:Value>"
                b"<ram:Value>Blau</ram:Value>"
            )
        ],
        [
            ubl_attribute(
                b"<cbc:Name>Farbe</cbc:Name><cbc:Value>Rot</cbc:Value><cbc:Value>Blau</cbc:Value>"
            )
        ],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0].item_attributes == (COLOUR,)
        assert dropped(result) == ["BT-161"]


# REQ-003-PRS-F014: a line's period, read as the invoicing period is

CII_LINE_DATES = {
    "start": re.compile(rb"<ram:StartDateTime>.*?</ram:StartDateTime>", re.DOTALL),
    "end": re.compile(rb"<ram:EndDateTime>.*?</ram:EndDateTime>", re.DOTALL),
}
UBL_LINE_DATES = {
    "start": b"<cbc:StartDate>2016-01-01</cbc:StartDate>",
    "end": b"<cbc:EndDate>2016-12-31</cbc:EndDate>",
}
UBL_LINE_PERIOD = b"<cac:InvoicePeriod>"


# REQ-003-D134
@pytest.mark.parametrize("left_out", ["start", "end"])
def test_a_line_period_with_only_a_start_or_an_end(left_out: str) -> None:
    cii, count = CII_LINE_DATES[left_out].subn(b"", CII)
    assert count == 1
    ubl = edit(UBL, UBL_LINE_DATES[left_out], b"")
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0].period == replace(FIRST_LINE_PERIOD, **{left_out: None})
        assert result.invoice.invoicing_period is None
        assert result.findings == ()


# REQ-003-D135
def test_a_ubl_lines_period_without_the_models_terms_doesnt_count() -> None:
    """A line's first cac:InvoicePeriod holding only a term the model doesn't read leaves the
    period to the next one; a further one holding a date is dropped."""
    ubl = edit(
        UBL,
        UBL_LINE_PERIOD,
        b"<cac:InvoicePeriod><cbc:DescriptionCode>35</cbc:DescriptionCode></cac:InvoicePeriod>"
        + UBL_LINE_PERIOD,
    )
    ubl = edit(
        ubl,
        b"<cac:OrderLineReference>",
        b"<cac:InvoicePeriod><cbc:StartDate>2016-02-01</cbc:StartDate></cac:InvoicePeriod>"
        b"<cac:OrderLineReference>",
    )
    result = read_invoice(ubl)
    assert result.invoice.lines[0].period == FIRST_LINE_PERIOD
    assert dropped(result) == ["BG-26"]


# REQ-003-PRS-F014: a line's allowances and charges, read as the document's are

CII_LINE_PERIOD_END = b"</ram:BillingSpecifiedPeriod>"


def cii_line(indicator: bytes, amount: bytes, terms: bytes = b"", after: bytes = b"") -> bytes:
    """A line's allowance or charge, which has no VAT category."""
    return cii_allowance_charge(indicator, amount, terms, after, tax=b"")


def ubl_line(indicator: bytes, amount: bytes, terms: bytes = b"", after: bytes = b"") -> bytes:
    """A line's allowance or charge, which has no VAT category."""
    return ubl_allowance_charge(indicator, amount, terms, after, tax=b"")


def with_line_allowances_and_charges(cii: list[bytes], ubl: list[bytes]) -> tuple[bytes, bytes]:
    """01.01a with these allowances and charges on its first line, in both syntaxes."""
    return (
        edit(CII, CII_LINE_PERIOD_END, CII_LINE_PERIOD_END + b"".join(cii)),
        edit(UBL, UBL_ORDER_LINE_END, UBL_ORDER_LINE_END + b"".join(ubl)),
    )


# REQ-003-D123, REQ-003-D124
def test_a_lines_allowances_and_charges() -> None:
    """Every term, in document order, none of them the invoice's."""
    cii, ubl = with_line_allowances_and_charges(
        [
            cii_line(
                b"false",
                b"14.44",
                b"<ram:CalculationPercent>5</ram:CalculationPercent>"
                b"<ram:BasisAmount>288.79</ram:BasisAmount>",
                b"<ram:ReasonCode>95</ram:ReasonCode><ram:Reason>Rabatt</ram:Reason>",
            ),
            cii_line(
                b"true",
                b"2.50",
                after=b"<ram:ReasonCode>ABL</ram:ReasonCode><ram:Reason>Verpackung</ram:Reason>",
            ),
            cii_line(b"false", b"1.00", after=b"<ram:Reason>Treue</ram:Reason>"),
        ],
        [
            ubl_line(
                b"false",
                b"14.44",
                b"<cbc:AllowanceChargeReasonCode>95</cbc:AllowanceChargeReasonCode>"
                b"<cbc:AllowanceChargeReason>Rabatt</cbc:AllowanceChargeReason>"
                b"<cbc:MultiplierFactorNumeric>5</cbc:MultiplierFactorNumeric>",
                b'<cbc:BaseAmount currencyID="EUR">288.79</cbc:BaseAmount>',
            ),
            ubl_line(
                b"true",
                b"2.50",
                b"<cbc:AllowanceChargeReasonCode>ABL</cbc:AllowanceChargeReasonCode>"
                b"<cbc:AllowanceChargeReason>Verpackung</cbc:AllowanceChargeReason>",
            ),
            ubl_line(
                b"false", b"1.00", b"<cbc:AllowanceChargeReason>Treue</cbc:AllowanceChargeReason>"
            ),
        ],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0] == replace(
            FIRST_LINE,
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
            charges=(
                AllowanceCharge(amount=Decimal("2.50"), reason="Verpackung", reason_code="ABL"),
            ),
        )
        assert (result.invoice.allowances, result.invoice.charges) == ((), ())
        assert result.invoice.lines[1].allowances == result.invoice.lines[1].charges == ()
        assert result.findings == ()


# REQ-003-D124
def test_a_lines_charge_indicator_takes_the_values_of_xs_boolean() -> None:
    cii, ubl = with_line_allowances_and_charges(
        [
            cii_line(b"1", b"2.50"),
            cii_line(b"0", b"1.00"),
            cii_line(b"yes", b"2.00"),
        ],
        [
            ubl_line(b"1", b"2.50"),
            ubl_line(b"0", b"1.00"),
            ubl_line(b"yes", b"2.00"),
        ],
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        line = result.invoice.lines[0]
        assert line.allowances == (AllowanceCharge(amount=Decimal("1.00")),)
        assert line.charges == (AllowanceCharge(amount=Decimal("2.50")),)
        assert dropped(result) == ["BG-27/BG-28"]


# REQ-003-D124
def test_a_cii_lines_allowances_vat_category_isnt_read() -> None:
    """EN 16931 gives it none: the line's VAT category (BG-30) is the line's."""
    cii, _ = with_line_allowances_and_charges([cii_allowance_charge(b"false", b"1.00")], [])
    result = read_invoice(cii)
    assert result.invoice.lines[0].allowances == (AllowanceCharge(amount=Decimal("1.00")),)
    assert result.findings == ()


# REQ-003-D123, REQ-003-D124
def test_a_credit_notes_line_allowance_and_charge() -> None:
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    note = edit(
        note,
        b"<cac:Item>",
        ubl_line(b"false", b"1.00", b"<cbc:AllowanceChargeReason>Treue</cbc:AllowanceChargeReason>")
        + ubl_line(b"true", b"2.50")
        + b"<cac:Item>",
    )
    result = read_invoice(note)
    assert result.invoice.lines[0].charges == (AllowanceCharge(amount=Decimal("2.50")),)
    assert result.invoice.lines[0].allowances == (
        AllowanceCharge(amount=Decimal("1.00"), reason="Treue"),
    )
    assert result.findings == ()


# REQ-003-D124
def test_a_ubl_lines_price_allowance_and_line_allowance_are_each_what_they_are() -> None:
    """The price's cac:AllowanceCharge gives the price discount (BT-147), the line's its
    allowance (BG-27)."""
    ubl = ubl_price(ubl_price_allowance(b"false", b"11.21", b"300.00"))
    ubl = edit(ubl, UBL_ORDER_LINE_END, UBL_ORDER_LINE_END + ubl_line(b"false", b"1.00"))
    result = read_invoice(ubl)
    line = result.invoice.lines[0]
    assert (line.price_discount, line.gross_price) == (Decimal("11.21"), Decimal("300.00"))
    assert line.allowances == (AllowanceCharge(amount=Decimal("1.00")),)
    assert result.findings == ()


# REQ-003-PRS-F014: a line's references

CII_LINE_TOTALS_END = b"</ram:SpecifiedTradeSettlementLineMonetarySummation>"
UBL_LINE_AMOUNT = b'<cbc:LineExtensionAmount currencyID="EUR">288.79</cbc:LineExtensionAmount>'
UBL_ORDER_LINE_END = b"</cac:OrderLineReference>"
CII_ACCOUNT = (
    b"<ram:ReceivableSpecifiedTradeAccountingAccount><ram:ID>4711-K</ram:ID>"
    b"</ram:ReceivableSpecifiedTradeAccountingAccount>"
)
LINE_OBJECT = Identifier(value="ANG987654321", scheme="ABZ")


def cii_line_settlement(*parts: bytes) -> bytes:
    """01.01a with these parts after the first line's totals."""
    return CII.replace(CII_LINE_TOTALS_END, CII_LINE_TOTALS_END + b"".join(parts), 1)


def ubl_line_documents(*parts: bytes) -> bytes:
    """01.01a with these parts after the first line's order line reference."""
    return edit(UBL, UBL_ORDER_LINE_END, UBL_ORDER_LINE_END + b"".join(parts))


def ubl_line_document(type_code: bytes | None, identifier: bytes) -> bytes:
    """A line's document reference of this document type code, `identifier` its cbc:ID."""
    return (
        b"<cac:DocumentReference>"
        + identifier
        + (
            b""
            if type_code is None
            else b"<cbc:DocumentTypeCode>%s</cbc:DocumentTypeCode>" % type_code
        )
        + b"</cac:DocumentReference>"
    )


# REQ-003-D119
def test_a_lines_references() -> None:
    """BT-128 with its scheme, BT-132 from 01.01a and BT-133, none of them the invoice's."""
    cii = cii_line_settlement(
        cii_document(
            b"130", b"ANG987654321", b"<ram:ReferenceTypeCode>ABZ</ram:ReferenceTypeCode>"
        ),
        CII_ACCOUNT,
    )
    ubl = ubl_line_documents(
        ubl_line_document(b"130", b'<cbc:ID schemeID="ABZ">ANG987654321</cbc:ID>')
    )
    ubl = edit(
        ubl, UBL_LINE_AMOUNT, UBL_LINE_AMOUNT + b"<cbc:AccountingCost>4711-K</cbc:AccountingCost>"
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0] == replace(
            FIRST_LINE, object_id=LINE_OBJECT, buyer_accounting_reference="4711-K"
        )
        assert result.invoice.lines[1].purchase_order_line_reference is None
        assert result.invoice.invoiced_object_id is None
        assert result.invoice.buyer_accounting_reference is None
        assert result.invoice.purchase_order_reference is None
        assert result.findings == ()


# REQ-003-D119
def test_a_credit_notes_line_references() -> None:
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    amount = (
        b"</cbc:CreditedQuantity>\n\t\t"
        b'<cbc:LineExtensionAmount currencyID="EUR">100.11</cbc:LineExtensionAmount>'
    )
    note = edit(
        note,
        amount,
        amount
        + b"<cbc:AccountingCost>4711-K</cbc:AccountingCost>"
        + b"<cac:OrderLineReference><cbc:LineID>1</cbc:LineID></cac:OrderLineReference>"
        + ubl_line_document(b"130", b"<cbc:ID>O-1</cbc:ID>"),
    )
    result = read_invoice(note)
    line = result.invoice.lines[0]
    assert (
        line.object_id,
        line.purchase_order_line_reference,
        line.buyer_accounting_reference,
    ) == (
        Identifier(value="O-1"),
        "1",
        "4711-K",
    )
    assert result.findings == ()


# REQ-003-D120
def test_a_cii_line_objects_scheme() -> None:
    """As BT-18's: ram:ReferenceTypeCode, or else the schemeID; a differing schemeID beside it,
    and a scheme without its identifier, are left out."""
    attribute = b'<ram:IssuerAssignedID schemeID="AAA">O-1</ram:IssuerAssignedID>'
    code = b"<ram:ReferenceTypeCode>ABZ</ram:ReferenceTypeCode>"
    cases: list[tuple[bytes, Identifier | None, list[str]]] = [
        (
            attribute + b"<ram:TypeCode>130</ram:TypeCode>",
            Identifier(value="O-1", scheme="AAA"),
            [],
        ),
        (
            attribute + b"<ram:TypeCode>130</ram:TypeCode>" + code,
            Identifier(value="O-1", scheme="ABZ"),
            ["BT-128-1"],
        ),
        (b"<ram:TypeCode>130</ram:TypeCode>" + code, None, ["BT-128-1"]),
    ]
    for document, expected, drops in cases:
        data = cii_line_settlement(
            b"<ram:AdditionalReferencedDocument>"
            + document
            + b"</ram:AdditionalReferencedDocument>"
        )
        result = read_invoice(data)
        assert result.invoice.lines[0].object_id == expected
        assert dropped(result) == drops
        assert [f.rule for f in result.findings if f.rule != "HAFL-DROPPED"] == []


# REQ-003-D121
@pytest.mark.parametrize(
    ("cii", "ubl"),
    [
        (
            cii_line_settlement(
                b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>A-1"
                b"</ram:IssuerAssignedID><ram:TypeCode>916</ram:TypeCode>"
                b"</ram:AdditionalReferencedDocument>"
            ),
            ubl_line_documents(ubl_line_document(b"916", b"<cbc:ID>A-1</cbc:ID>")),
        ),
        (
            cii_line_settlement(
                b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>A-1"
                b"</ram:IssuerAssignedID></ram:AdditionalReferencedDocument>"
            ),
            ubl_line_documents(ubl_line_document(None, b"<cbc:ID>A-1</cbc:ID>")),
        ),
    ],
    ids=["another-type-code", "without-a-type-code"],
)
def test_a_lines_additional_document_not_of_bt_128_is_dropped(cii: bytes, ubl: bytes) -> None:
    """EN 16931 binds a line's additional document to BT-128 alone, of the type code 130; the
    finding names the term, not the syntax's element."""
    texts = {
        b"916": "BT-128 of the type code '916', not 130, is left out",
        None: "BT-128 without a type code is left out",
    }
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0].object_id is None
        assert result.invoice.supporting_documents == ()
        assert [f.text for f in result.findings if f.rule == "HAFL-DROPPED"] == [
            texts[b"916" if b"916" in data else None]
        ]


# REQ-003-D122, REQ-003-D142
def test_a_lines_object_documents_other_elements_are_ignored() -> None:
    """A description, location or attachment in BT-128's document is no term of the model, and no
    supporting document (BG-24) either, which EN 16931 has only for the invoice: ignored, as an
    element outside EN 16931 is, without a finding."""
    cii = cii_line_settlement(
        cii_document(
            b"130",
            b"O-1",
            b"<ram:Name>Beschreibung</ram:Name><ram:URIID>https://example.com/o-1</ram:URIID>"
            b"<ram:AttachmentBinaryObject " + ATTACHMENT + b"</ram:AttachmentBinaryObject>",
        )
    )
    ubl = ubl_line_documents(
        b"<cac:DocumentReference><cbc:ID>O-1</cbc:ID>"
        b"<cbc:DocumentTypeCode>130</cbc:DocumentTypeCode>"
        b"<cbc:DocumentDescription>Beschreibung</cbc:DocumentDescription>"
        b"<cac:Attachment><cbc:EmbeddedDocumentBinaryObject "
        + ATTACHMENT
        + b"</cbc:EmbeddedDocumentBinaryObject><cac:ExternalReference>"
        b"<cbc:URI>https://example.com/o-1</cbc:URI></cac:ExternalReference></cac:Attachment>"
        b"</cac:DocumentReference>"
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0].object_id == Identifier(value="O-1")
        assert result.invoice.supporting_documents == ()
        assert result.findings == ()


# REQ-003-D121
def test_a_lines_second_object_identifier_is_dropped() -> None:
    cii = cii_line_settlement(cii_document(b"130", b"O-1"), cii_document(b"130", b"O-2"))
    ubl = ubl_line_documents(
        ubl_line_document(b"130", b"<cbc:ID>O-1</cbc:ID>"),
        ubl_line_document(b"130", b"<cbc:ID>O-2</cbc:ID>"),
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0].object_id == Identifier(value="O-1")
        assert dropped(result) == ["BT-128"]


# REQ-003-D123
def test_a_credit_notes_line_period() -> None:
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    end = b"</cbc:CreditedQuantity>"
    note = edit(
        note,
        end,
        end + b"<cac:InvoicePeriod><cbc:EndDate>2017-01-31</cbc:EndDate></cac:InvoicePeriod>",
    )
    result = read_invoice(note)
    assert result.invoice.lines[0].period == Period(end=date(2017, 1, 31))
    assert result.findings == ()


GROSS_AMOUNT = b"<ram:ChargeAmount>288.79</ram:ChargeAmount>"


def cii_base_quantities(gross: bytes | None, net: bytes | None) -> bytes:
    """01.01a with a gross price and these base quantities in the first line's prices."""
    data = CII if gross is None else cii_gross_price(GROSS_AMOUNT, gross)
    return data if net is None else data.replace(CII_NET_END, net + CII_NET_END, 1)


def basis(attributes: bytes, value: bytes) -> bytes:
    return b"<ram:BasisQuantity" + attributes + b">" + value + b"</ram:BasisQuantity>"


C62 = b' unitCode="C62"'


# REQ-003-D019, REQ-003-D136
@pytest.mark.parametrize(
    ("data", "quantity", "dropped_terms"),
    [
        (cii_base_quantities(basis(C62, b"2"), None), (Decimal(2), "C62"), []),
        (cii_base_quantities(None, basis(C62, b"2")), (Decimal(2), "C62"), []),
        (cii_base_quantities(basis(C62, b"2.0"), basis(C62, b"2")), (Decimal(2), "C62"), []),
        (cii_base_quantities(basis(C62, b"2"), basis(C62, b"1")), (Decimal(1), "C62"), ["BT-149"]),
        (
            cii_base_quantities(basis(C62, b"2"), basis(b' unitCode="KGM"', b"2")),
            (Decimal(2), "KGM"),
            ["BT-150"],
        ),
        (cii_base_quantities(basis(b"", b"1"), basis(C62, b"1")), (Decimal(1), "C62"), []),
        (cii_base_quantities(basis(C62, b"1"), basis(b"", b"1")), (Decimal(1), "C62"), []),
        (cii_base_quantities(None, basis(C62, b" ")), (None, "C62"), []),
        (
            ubl_price(b'<cbc:BaseQuantity unitCode="C62"> </cbc:BaseQuantity>'),
            (None, "C62"),
            [],
        ),
    ],
    ids=[
        "gross",
        "net",
        "both-the-same",
        "both-differing",
        "units-differing",
        "unit-on-the-net-price",
        "unit-on-the-gross-price",
        "cii-unit-alone",
        "ubl-unit-alone",
    ],
)
def test_a_lines_base_quantity(
    data: bytes, quantity: tuple[Decimal | None, str], dropped_terms: list[str]
) -> None:
    """In CII the net price's, to which BT-146 applies, else the gross price's; a unit that only
    one of them gives counts, and also where the quantity's element is empty."""
    result = read_invoice(data)
    line = result.invoice.lines[0]
    assert (line.base_quantity, line.base_quantity_unit_code) == quantity
    assert dropped(result) == dropped_terms
    assert [f.rule for f in result.findings if f.rule != "HAFL-DROPPED"] == []


# REQ-003-D136
def test_a_base_quantity_is_a_number_as_any_other() -> None:
    """A gross price's `1E0` isn't an xs:decimal: missing, with a finding, and the net price's
    is read."""
    result = read_invoice(cii_base_quantities(basis(C62, b"1E0"), basis(C62, b"1")))
    line = result.invoice.lines[0]
    assert (line.base_quantity, line.base_quantity_unit_code) == (Decimal(1), "C62")
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-VALUE", "BT-149")]


# REQ-003-D137
def test_only_an_allowance_on_the_price_gives_the_discount() -> None:
    """A charge, which EN 16931 doesn't have on a price, one whose indicator is neither, and a
    second allowance are left out; a CII one without its indicator is an allowance."""
    cii = cii_gross_price(
        GROSS_AMOUNT,
        cii_price_allowance(b"true", b"5.00"),
        cii_price_allowance(b"maybe", b"3.00"),
        cii_price_allowance(b"", b"4.00"),
        cii_price_allowance(None, b"1.00"),
        cii_price_allowance(b"false", b"2.00"),
    )
    ubl = ubl_price(
        ubl_price_allowance(b"true", b"5.00", b"290.00"),
        ubl_price_allowance(b"maybe", b"3.00", b"291.00"),
        ubl_price_allowance(b"0", b"1.00", b"288.79"),
        ubl_price_allowance(b"false", b"2.00", b"292.00"),
    )
    for data, drops in ((cii, 4), (ubl, 3)):
        result = read_invoice(data)
        line = result.invoice.lines[0]
        assert (line.price_discount, line.gross_price) == (Decimal("1.00"), Decimal("288.79"))
        assert [term.rstrip(",") for term in dropped(result)] == ["BT-147"] * drops


# REQ-003-D138
def test_a_price_allowance_without_an_amount_gives_nothing() -> None:
    """It holds no term of BG-29, so the allowance after it gives the discount."""
    cii = cii_gross_price(
        GROSS_AMOUNT,
        b"<ram:AppliedTradeAllowanceCharge><ram:ChargeIndicator><udt:Indicator>false"
        b"</udt:Indicator></ram:ChargeIndicator></ram:AppliedTradeAllowanceCharge>",
        cii_price_allowance(b"false", b"2.00"),
    )
    ubl = ubl_price(
        b"<cac:AllowanceCharge><cbc:ChargeIndicator>false</cbc:ChargeIndicator>"
        b"<cbc:AllowanceChargeReason>Rabatt</cbc:AllowanceChargeReason></cac:AllowanceCharge>",
        ubl_price_allowance(b"false", b"2.00", b"290.79"),
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        assert result.invoice.lines[0].price_discount == Decimal("2.00")
        assert result.findings == ()


# REQ-003-D139
def test_a_cii_gross_price_without_a_discount() -> None:
    result = read_invoice(cii_gross_price(b"<ram:ChargeAmount>288.79</ram:ChargeAmount>"))
    line = result.invoice.lines[0]
    assert (line.gross_price, line.price_discount) == (Decimal("288.79"), None)
    assert result.findings == ()


# REQ-003-D140
def test_a_ubl_price_discount_without_a_gross_price() -> None:
    """The allowance's `cbc:Amount` alone gives the discount (BT-147)."""
    result = read_invoice(
        ubl_price(
            b"<cac:AllowanceCharge><cbc:ChargeIndicator>false</cbc:ChargeIndicator>"
            b'<cbc:Amount currencyID="EUR">11.21</cbc:Amount></cac:AllowanceCharge>'
        )
    )
    line = result.invoice.lines[0]
    assert (line.price_discount, line.gross_price) == (Decimal("11.21"), None)
    assert result.findings == ()


# REQ-003-D141
def test_a_standard_item_identifier_without_a_scheme() -> None:
    """Read without one, which BR-64 reports."""
    result = read_invoice(
        CII.replace(
            CII_SELLER_ITEM, b"<ram:GlobalID>4000001000005</ram:GlobalID>" + CII_SELLER_ITEM, 1
        )
    )
    assert result.invoice.lines[0].standard_item_id == Identifier(value="4000001000005")
    assert result.findings == ()


# REQ-003-PRS-F012: the document references


def cii_document(type_code: bytes, issuer_id: bytes, after: bytes = b"") -> bytes:
    """An additional referenced document of this type code, with `after` after the type code."""
    return (
        b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>"
        + issuer_id
        + b"</ram:IssuerAssignedID><ram:TypeCode>"
        + type_code
        + b"</ram:TypeCode>"
        + after
        + b"</ram:AdditionalReferencedDocument>"
    )


def ubl_document(type_code: bytes, identifier: bytes) -> bytes:
    """An additional document reference of this document type code, `identifier` its cbc:ID."""
    return (
        b"<cac:AdditionalDocumentReference>"
        + identifier
        + b"<cbc:DocumentTypeCode>"
        + type_code
        + b"</cbc:DocumentTypeCode></cac:AdditionalDocumentReference>"
    )


def cii_referenced(element: bytes, issuer_id: bytes) -> bytes:
    return (
        b"<ram:"
        + element
        + b"><ram:IssuerAssignedID>"
        + issuer_id
        + b"</ram:IssuerAssignedID></ram:"
        + element
        + b">"
    )


CII_BUYER_END = b"</ram:BuyerTradeParty>"
CII_REFERENCES = edit(
    edit(
        edit(
            CII,
            CII_BUYER_END,
            CII_BUYER_END
            + cii_referenced(b"SellerOrderReferencedDocument", b"SO-14")
            + cii_referenced(b"BuyerOrderReferencedDocument", b"PO-13")
            + cii_referenced(b"ContractReferencedDocument", b"C-12")
            + cii_document(b"916", b"Anhang")
            + cii_document(b"916", b"Ausschreibung")
            + cii_document(b"50", b"T-17")
            + cii_document(b" 130 ", b"O-18", b"<ram:ReferenceTypeCode>ABZ</ram:ReferenceTypeCode>")
            + b"<ram:SpecifiedProcuringProject><ram:ID>P-11</ram:ID>"
            b"<ram:Name>Project reference</ram:Name></ram:SpecifiedProcuringProject>",
        ),
        b"<ram:ApplicableHeaderTradeDelivery/>",
        b"<ram:ApplicableHeaderTradeDelivery>"
        + cii_referenced(b"DespatchAdviceReferencedDocument", b"D-16")
        + cii_referenced(b"ReceivingAdviceReferencedDocument", b"R-15")
        + b"</ram:ApplicableHeaderTradeDelivery>",
    ),
    b"</ram:ApplicableHeaderTradeSettlement>",
    b"<ram:ReceivableSpecifiedTradeAccountingAccount><ram:ID>A-19</ram:ID>"
    b"</ram:ReceivableSpecifiedTradeAccountingAccount></ram:ApplicableHeaderTradeSettlement>",
)
# In UBL's order; an additional document of type code 50 is a project reference only in a
# credit note, and in an invoice a supporting document, as one of any type code other than 130
# is.
UBL_REFERENCES = edit(
    edit(
        UBL,
        b"<cbc:BuyerReference>",
        b"<cbc:AccountingCost>A-19</cbc:AccountingCost><cbc:BuyerReference>",
    ),
    UBL_SUPPLIER,
    b"<cac:OrderReference><cbc:ID>PO-13</cbc:ID><cbc:SalesOrderID>SO-14</cbc:SalesOrderID>"
    b"</cac:OrderReference><cac:DespatchDocumentReference><cbc:ID>D-16</cbc:ID>"
    b"</cac:DespatchDocumentReference><cac:ReceiptDocumentReference><cbc:ID>R-15</cbc:ID>"
    b"</cac:ReceiptDocumentReference><cac:OriginatorDocumentReference><cbc:ID>T-17</cbc:ID>"
    b"</cac:OriginatorDocumentReference><cac:ContractDocumentReference><cbc:ID>C-12</cbc:ID>"
    b"</cac:ContractDocumentReference>"
    + ubl_document(b"916", b"<cbc:ID>Anhang</cbc:ID>")
    + ubl_document(b"50", b"<cbc:ID>Ausschreibung</cbc:ID>")
    + ubl_document(b" 130 ", b'<cbc:ID schemeID="ABZ">O-18</cbc:ID>')
    + b"<cac:ProjectReference><cbc:ID>P-11</cbc:ID></cac:ProjectReference>"
    + UBL_SUPPLIER,
)


def with_references(invoice: Invoice) -> Invoice:
    return replace(
        invoice,
        project_reference="P-11",
        contract_reference="C-12",
        purchase_order_reference="PO-13",
        sales_order_reference="SO-14",
        receiving_advice_reference="R-15",
        despatch_advice_reference="D-16",
        tender_or_lot_reference="T-17",
        invoiced_object_id=Identifier(value="O-18", scheme="ABZ"),
        buyer_accounting_reference="A-19",
        supporting_documents=(
            SupportingDocument(reference="Anhang"),
            SupportingDocument(reference="Ausschreibung"),
        ),
    )


# REQ-003-D078, REQ-003-D080, REQ-003-D094, REQ-003-D099
@pytest.mark.parametrize(
    ("base", "data"), [(CII, CII_REFERENCES), (UBL, UBL_REFERENCES)], ids=["cii", "ubl"]
)
def test_the_document_references(base: bytes, data: bytes) -> None:
    """BT-11 to BT-19; a supporting document (BG-24) is neither BT-17 nor BT-18, and a UBL
    one has any type code but 130."""
    result = read_invoice(data)
    assert result.invoice == with_references(read_invoice(base).invoice)
    assert result.findings == ()


# REQ-003-D078
def test_a_credit_notes_project_reference() -> None:
    """A UBL credit note has no cac:ProjectReference: the project is an additional document of
    type code 50."""
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    data = edit(
        note,
        b"<cac:AccountingSupplierParty>",
        ubl_document(b"50", b"<cbc:ID>P-11</cbc:ID>") + b"<cac:AccountingSupplierParty>",
    )
    invoice = read_invoice(data).invoice
    assert (invoice.project_reference, invoice.tender_or_lot_reference) == ("P-11", None)


# REQ-003-D090, REQ-003-D102
def test_a_second_contract_reference_and_invoiced_object_are_dropped() -> None:
    cii = edit(
        CII,
        CII_BUYER_END,
        CII_BUYER_END
        + cii_referenced(b"ContractReferencedDocument", b"C-1")
        + cii_referenced(b"ContractReferencedDocument", b"C-2")
        + cii_document(b"130", b"O-1")
        + cii_document(b"130", b"O-2"),
    )
    ubl = edit(
        UBL,
        UBL_SUPPLIER,
        b"<cac:ContractDocumentReference><cbc:ID>C-1</cbc:ID></cac:ContractDocumentReference>"
        b"<cac:ContractDocumentReference><cbc:ID>C-2</cbc:ID></cac:ContractDocumentReference>"
        + ubl_document(b"130", b"<cbc:ID>O-1</cbc:ID>")
        + ubl_document(b"130", b"<cbc:ID>O-2</cbc:ID>")
        + UBL_SUPPLIER,
    )
    for data in (cii, ubl):
        result = read_invoice(data)
        invoice = result.invoice
        assert (invoice.contract_reference, invoice.invoiced_object_id) == (
            "C-1",
            Identifier(value="O-1"),
        )
        assert dropped(result) == ["BT-12", "BT-18"]
        # Each finding names the value left out.
        assert [f.text.rsplit(": ", 1)[-1] for f in result.findings] == ["'C-2'", "'O-2'"]


# REQ-003-D094
def test_a_cii_lines_object_identifier_isnt_the_invoices() -> None:
    """A line's additional document of type code 130 is BT-128."""
    summation = b"</ram:SpecifiedTradeSettlementLineMonetarySummation>"
    data = CII.replace(summation, summation + cii_document(b"130", b"ANG-1"), 1)
    result = read_invoice(data)
    assert result.invoice.invoiced_object_id is None
    assert result.invoice.lines[0].object_id == Identifier(value="ANG-1")
    assert result.findings == ()


# REQ-003-D092
def test_a_tender_reference_holding_elements_is_reported_once() -> None:
    data = edit(
        CII,
        CII_BUYER_END,
        CII_BUYER_END
        + cii_document(b"50", b"<ram:X>a</ram:X></ram:IssuerAssignedID><ram:IssuerAssignedID>T-17"),
    )
    result = read_invoice(data)
    assert result.invoice.tender_or_lot_reference == "T-17"
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-VALUE", "BT-17")]


# REQ-003-D091
def test_a_cii_invoiced_objects_scheme() -> None:
    """ram:ReferenceTypeCode, or else the schemeID; a differing schemeID beside it, and a scheme
    without its identifier, are left out."""
    attribute = b'<ram:IssuerAssignedID schemeID="AAA">O-18</ram:IssuerAssignedID>'
    code = b"<ram:ReferenceTypeCode>ABZ</ram:ReferenceTypeCode>"
    cases: list[tuple[bytes, Identifier | None, list[str]]] = [
        (
            attribute + b"<ram:TypeCode>130</ram:TypeCode>",
            Identifier(value="O-18", scheme="AAA"),
            [],
        ),
        (
            attribute + b"<ram:TypeCode>130</ram:TypeCode>" + code,
            Identifier(value="O-18", scheme="ABZ"),
            ["BT-18-1"],
        ),
        (b"<ram:TypeCode>130</ram:TypeCode>" + code, None, ["BT-18-1"]),
    ]
    for document, expected, drops in cases:
        data = edit(
            CII,
            CII_BUYER_END,
            CII_BUYER_END
            + b"<ram:AdditionalReferencedDocument>"
            + document
            + b"</ram:AdditionalReferencedDocument>",
        )
        result = read_invoice(data)
        assert result.invoice.invoiced_object_id == expected
        assert dropped(result) == drops
        assert [f.rule for f in result.findings if f.rule != "HAFL-DROPPED"] == []


# REQ-003-D093
def test_a_supporting_documents_findings_name_bg_24() -> None:
    """Its type code decides between BG-24, BT-17 and BT-18; a second one names all three."""
    data = edit(
        CII,
        CII_BUYER_END,
        CII_BUYER_END + cii_document(b"916", b"Anhang", b"<ram:TypeCode>916</ram:TypeCode>"),
    )
    result = read_invoice(data)
    assert [f.text.split(" (")[0] for f in result.findings] == ["BG-24, BT-17, BT-18"]


# REQ-003-PRS-F012: the supporting documents

ATTACHMENT = b'mimeCode="application/pdf" filename="a-1.pdf">JVBERi0xLjcK'
CII_SUPPORTING = (
    b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>A-1</ram:IssuerAssignedID>"
    b"<ram:URIID>https://example.com/a-1.pdf</ram:URIID><ram:TypeCode>916</ram:TypeCode>"
    b"<ram:Name>Stundenzettel</ram:Name><ram:AttachmentBinaryObject "
    + ATTACHMENT
    + b"</ram:AttachmentBinaryObject></ram:AdditionalReferencedDocument>"
    + cii_document(b"916", b"A-2")
)
UBL_SUPPORTING = (
    b"<cac:AdditionalDocumentReference><cbc:ID>A-1</cbc:ID>"
    b"<cbc:DocumentDescription>Stundenzettel</cbc:DocumentDescription><cac:Attachment>"
    b"<cbc:EmbeddedDocumentBinaryObject "
    + ATTACHMENT
    + b"</cbc:EmbeddedDocumentBinaryObject><cac:ExternalReference>"
    b"<cbc:URI>https://example.com/a-1.pdf</cbc:URI></cac:ExternalReference></cac:Attachment>"
    b"</cac:AdditionalDocumentReference>"
    b"<cac:AdditionalDocumentReference><cbc:ID>A-2</cbc:ID></cac:AdditionalDocumentReference>"
)
PDF = b"%PDF-1.7\n"
PDF_ATTACHMENT = Attachment(content=PDF, mime_code="application/pdf", filename="a-1.pdf")
SUPPORTING_DOCUMENTS = (
    SupportingDocument(
        reference="A-1",
        description="Stundenzettel",
        external_location="https://example.com/a-1.pdf",
        attachment=PDF_ATTACHMENT,
    ),
    SupportingDocument(reference="A-2"),
)


# REQ-003-D079, REQ-003-D081, REQ-003-D100
@pytest.mark.parametrize(
    ("base", "data"),
    [
        (CII, edit(CII, CII_BUYER_END, CII_BUYER_END + CII_SUPPORTING)),
        (UBL, edit(UBL, UBL_SUPPLIER, UBL_SUPPORTING + UBL_SUPPLIER)),
    ],
    ids=["cii", "ubl"],
)
def test_the_supporting_documents(base: bytes, data: bytes) -> None:
    """BG-24 with every term, in document order; the attached document (BT-125) holds the bytes
    its Base64 text gives."""
    result = read_invoice(data)
    assert result.invoice == replace(
        read_invoice(base).invoice, supporting_documents=SUPPORTING_DOCUMENTS
    )
    assert result.findings == ()


# REQ-003-D079, REQ-003-D081
def test_a_credit_notes_supporting_document_beside_its_project_reference() -> None:
    note = (ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml").read_bytes()
    data = edit(
        note,
        b"<cac:AccountingSupplierParty>",
        ubl_document(b"50", b"<cbc:ID>P-11</cbc:ID>")
        + b"<cac:AdditionalDocumentReference><cbc:ID>A-1</cbc:ID><cac:Attachment>"
        b"<cbc:EmbeddedDocumentBinaryObject "
        + ATTACHMENT
        + b"</cbc:EmbeddedDocumentBinaryObject></cac:Attachment>"
        b"</cac:AdditionalDocumentReference><cac:AccountingSupplierParty>",
    )
    invoice = read_invoice(data).invoice
    assert invoice.project_reference == "P-11"
    assert invoice.supporting_documents == (
        SupportingDocument(reference="A-1", attachment=PDF_ATTACHMENT),
    )


# REQ-003-D080
@pytest.mark.parametrize(
    "name", [b"<ram:Name>Stundenzettel</ram:Name>", b""], ids=["with-name", "reference-only"]
)
@pytest.mark.parametrize(
    "type_code",
    [b"<ram:TypeCode>751</ram:TypeCode>", b""],
    ids=["other-type-code", "without-type-code"],
)
def test_a_cii_additional_document_of_another_type_code_is_dropped(
    type_code: bytes, name: bytes
) -> None:
    """EN 16931-3-3 binds BG-24 to the type code 916; one holding only its reference is left out
    too."""
    document = (
        b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>A-1</ram:IssuerAssignedID>"
        + type_code
        + name
        + b"</ram:AdditionalReferencedDocument>"
    )
    result = read_invoice(edit(CII, CII_BUYER_END, CII_BUYER_END + document))
    assert result.invoice.supporting_documents == ()
    assert dropped(result) == ["BG-24"]


# REQ-003-D080
def test_a_cii_additional_document_of_another_type_code_after_a_supporting_one_is_dropped() -> None:
    documents = cii_document(b"916", b"A-1") + cii_document(b"751", b"A-2")
    result = read_invoice(edit(CII, CII_BUYER_END, CII_BUYER_END + documents))
    assert result.invoice.supporting_documents == (SupportingDocument(reference="A-1"),)
    assert dropped(result) == ["BG-24"]


def cii_attached(
    *objects: bytes,
    reference: bytes = b"<ram:IssuerAssignedID>A-1</ram:IssuerAssignedID>",
    type_code: bytes = b"916",
) -> bytes:
    """KoSIT case 01.01a with a supporting document holding `reference` and each of `objects`, an
    attached document's attributes and text (`ATTACHMENT`'s form)."""
    return edit(
        CII,
        CII_BUYER_END,
        CII_BUYER_END
        + b"<ram:AdditionalReferencedDocument>"
        + reference
        + b"<ram:TypeCode>"
        + type_code
        + b"</ram:TypeCode>"
        + b"".join(
            b"<ram:AttachmentBinaryObject " + attached + b"</ram:AttachmentBinaryObject>"
            for attached in objects
        )
        + b"</ram:AdditionalReferencedDocument>",
    )


def ubl_attached(attached: bytes, reference: bytes = b"<cbc:ID>A-1</cbc:ID>") -> bytes:
    """The UBL form of `cii_attached` with one attached document."""
    return edit(
        UBL,
        UBL_SUPPLIER,
        b"<cac:AdditionalDocumentReference>"
        + reference
        + b"<cac:Attachment><cbc:EmbeddedDocumentBinaryObject "
        + attached
        + b"</cbc:EmbeddedDocumentBinaryObject></cac:Attachment>"
        b"</cac:AdditionalDocumentReference>" + UBL_SUPPLIER,
    )


ATTACHED = pytest.mark.parametrize("attached", [cii_attached, ubl_attached], ids=["cii", "ubl"])


# REQ-003-D081
@ATTACHED
def test_an_attached_documents_base64_may_break_lines(attached: Callable[..., bytes]) -> None:
    """`xs:base64Binary` allows whitespace between its characters: the bytes are the same."""
    result = read_invoice(
        attached(b'mimeCode="application/pdf" filename="a-1.pdf">\n  JVBE\r\n Ri0x\tLjcK\n')
    )
    assert result.invoice.supporting_documents == (
        SupportingDocument(reference="A-1", attachment=PDF_ATTACHMENT),
    )
    assert result.findings == ()


# REQ-003-D082
@ATTACHED
def test_a_supporting_document_holding_only_an_attachment_is_read(
    attached: Callable[..., bytes],
) -> None:
    """The file reaches the caller; CEN's rules report the missing reference (BR-52), or in UBL
    its XML Schema, which requires cbc:ID."""
    data = attached(ATTACHMENT, reference=b"")
    result = read_invoice(data)
    assert result.invoice.supporting_documents == (SupportingDocument(attachment=PDF_ATTACHMENT),)
    assert result.findings == ()
    assert {finding.rule for finding in validate(data)} & {"BR-52", "HAFL-XSD"}


# REQ-003-D083
@ATTACHED
def test_an_attachment_without_media_type_and_file_name_is_read_without_them(
    attached: Callable[..., bytes],
) -> None:
    result = read_invoice(attached(b">JVBERi0xLjcK"))
    assert result.invoice.supporting_documents == (
        SupportingDocument(reference="A-1", attachment=Attachment(content=PDF)),
    )
    assert result.findings == ()


# REQ-003-D083
@ATTACHED
def test_an_attachment_holding_no_text_isnt_read(attached: Callable[..., bytes]) -> None:
    """Its media type and file name alone are no attached document."""
    result = read_invoice(attached(b'mimeCode="application/pdf" filename="a-1.pdf"> \n'))
    assert result.invoice.supporting_documents == (SupportingDocument(reference="A-1"),)
    assert result.findings == ()


# REQ-003-D084
@ATTACHED
@pytest.mark.parametrize(
    "text",
    [b"JVBERi0x!LjcK", b"JVBERi0xLjc", "JVBERi0x\u00a0LjcK".encode(), b"JVBERi0xLjcKQR=="],
    ids=["not-base64", "unpadded", "non-ascii", "bits-past-the-bytes"],
)
def test_an_attached_document_not_written_as_base64_is_missing(
    attached: Callable[..., bytes], text: bytes
) -> None:
    """As `xs:base64Binary` writes it: `QR==` carries bits the byte `A` (`QQ==`) doesn't have,
    which Python's decoder ignores and the XML Schemas refuse. libxml2, which checks them, lets
    other characters through (ITEM-006)."""
    data = attached(b'mimeCode="application/pdf" filename="a-1.pdf">' + text)
    result = read_invoice(data)
    assert result.invoice.supporting_documents == (SupportingDocument(reference="A-1"),)
    assert [(f.rule, f.text.split()[0]) for f in result.findings] == [("HAFL-VALUE", "BT-125")]
    assert "a-1.pdf" in result.findings[0].text
    schema = "HAFL-XSD" in {finding.rule for finding in validate(data)}
    assert schema == (text in {b"JVBERi0xLjc", b"JVBERi0xLjcKQR=="})


# REQ-003-D085
# REQ-002-D092
@ATTACHED
def test_findings_on_a_large_attachment_show_neither_its_content_nor_a_long_file_name(
    attached: Callable[..., bytes],
) -> None:
    """Reading names the attachment by its file name, shortened, and validation shortens the
    value the XML Schema quotes."""
    filename = b"a" * 100_000 + b".pdf"
    data = attached(
        b'mimeCode="application/pdf" filename="' + filename + b'">' + b"JVBE" * 100_000 + b"QR=="
    )
    findings = (*read_invoice(data).findings, *validate(data))
    assert {"HAFL-VALUE", "HAFL-XSD"} <= {finding.rule for finding in findings}
    assert all(len(finding.text) < 1_000 for finding in findings), findings
    (quoted, *_) = [finding.text for finding in findings if finding.rule == "HAFL-XSD"]
    assert "'JVBEJVBE" in quoted
    assert " characters left out)" in quoted


# REQ-003-D086
def test_a_second_attached_document_in_a_cii_supporting_document_is_dropped() -> None:
    """CII D16B allows several, EN 16931 one; the finding names the file, not its content."""
    result = read_invoice(
        cii_attached(ATTACHMENT, b'mimeCode="image/png" filename="b-1.png">iVBORw0KGgo=')
    )
    assert result.invoice.supporting_documents == (
        SupportingDocument(reference="A-1", attachment=PDF_ATTACHMENT),
    )
    assert dropped(result) == ["BT-125"]
    assert "b-1.png" in result.findings[0].text
    assert "iVBORw0KGgo" not in result.findings[0].text
    assert "(12 characters of Base64)" in result.findings[0].text


# REQ-003-D088, REQ-003-D104
@pytest.mark.parametrize("type_code", [b"751", b""], ids=["other-type-code", "empty-type-code"])
def test_a_cii_document_of_another_type_code_holding_only_an_attachment_is_dropped(
    type_code: bytes,
) -> None:
    result = read_invoice(cii_attached(ATTACHMENT, reference=b"", type_code=type_code))
    assert result.invoice.supporting_documents == ()
    assert dropped(result) == ["BG-24"]


# REQ-003-D087, REQ-003-D089
@pytest.mark.parametrize(
    ("data", "tender", "invoiced", "drops"),
    [
        (
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END + cii_document(b"50", b"T-17", b"<ram:Name>Ausschreibung</ram:Name>"),
            ),
            "T-17",
            None,
            ["BT-123"],
        ),
        (
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END + b"<ram:AdditionalReferencedDocument>"
                b"<ram:URIID>https://example.com/a-1.pdf</ram:URIID>"
                b"<ram:TypeCode>130</ram:TypeCode><ram:Name>Stundenzettel</ram:Name>"
                b"</ram:AdditionalReferencedDocument>",
            ),
            None,
            None,
            ["BT-124", "BT-123"],
        ),
        (
            edit(
                UBL,
                UBL_SUPPLIER,
                b"<cac:AdditionalDocumentReference><cbc:ID>O-18</cbc:ID>"
                b"<cbc:DocumentTypeCode>130</cbc:DocumentTypeCode>"
                b"<cbc:DocumentDescription>Stundenzettel</cbc:DocumentDescription>"
                b"</cac:AdditionalDocumentReference>" + UBL_SUPPLIER,
            ),
            None,
            Identifier(value="O-18"),
            ["BT-123"],
        ),
        (
            edit(
                UBL,
                UBL_SUPPLIER,
                b"<cac:AdditionalDocumentReference>"
                b"<cbc:DocumentTypeCode>130</cbc:DocumentTypeCode>"
                b"<cbc:DocumentDescription>Stundenzettel</cbc:DocumentDescription><cac:Attachment>"
                b"<cac:ExternalReference><cbc:URI>https://example.com/a-1.pdf</cbc:URI>"
                b"</cac:ExternalReference></cac:Attachment></cac:AdditionalDocumentReference>"
                + UBL_SUPPLIER,
            ),
            None,
            None,
            ["BT-123", "BT-124"],
        ),
        (
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END
                + cii_document(
                    b"50",
                    b"T-17",
                    b"<ram:AttachmentBinaryObject " + ATTACHMENT + b"</ram:AttachmentBinaryObject>",
                ),
            ),
            "T-17",
            None,
            ["BT-125"],
        ),
        (
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END
                + cii_document(
                    b"130",
                    b"O-18",
                    b"<ram:AttachmentBinaryObject " + ATTACHMENT + b"</ram:AttachmentBinaryObject>",
                ),
            ),
            None,
            Identifier(value="O-18"),
            ["BT-125"],
        ),
        (
            edit(
                UBL,
                UBL_SUPPLIER,
                b"<cac:AdditionalDocumentReference><cbc:ID>O-18</cbc:ID>"
                b"<cbc:DocumentTypeCode>130</cbc:DocumentTypeCode>"
                + b"<cac:Attachment><cbc:EmbeddedDocumentBinaryObject "
                + ATTACHMENT
                + b"</cbc:EmbeddedDocumentBinaryObject></cac:Attachment>"
                + b"</cac:AdditionalDocumentReference>"
                + UBL_SUPPLIER,
            ),
            None,
            Identifier(value="O-18"),
            ["BT-125"],
        ),
    ],
    ids=[
        "cii-tender",
        "cii-130-without-identifier",
        "ubl-invoiced",
        "ubl-130-without-identifier",
        "cii-tender-attachment",
        "cii-invoiced-attachment",
        "ubl-invoiced-attachment",
    ],
)
def test_a_description_location_or_attachment_in_a_references_document_is_dropped(
    data: bytes, tender: str | None, invoiced: Identifier | None, drops: list[str]
) -> None:
    """The type code decides: an additional document of BT-17's or BT-18's type code holds only
    its identifier, and is no supporting document even without one. A finding names an attached
    document by its file name, not its content."""
    result = read_invoice(data)
    assert result.invoice.tender_or_lot_reference == tender
    assert result.invoice.invoiced_object_id == invoiced
    assert result.invoice.supporting_documents == ()
    assert dropped(result) == drops
    assert all("JVBERi0x" not in finding.text for finding in result.findings)


# REQ-003-PRS-F011: the payee, the tax representative and the parties' remaining terms

CII_PAYEE = (
    b'<ram:PayeeTradeParty><ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>'
    b"<ram:Name>Example Factoring GmbH</ram:Name><ram:SpecifiedLegalOrganization>"
    b'<ram:ID schemeID="0002">HRB 12345</ram:ID></ram:SpecifiedLegalOrganization>'
    b"</ram:PayeeTradeParty>"
)
CII_TAX_REPRESENTATIVE = (
    b"<ram:SellerTaxRepresentativeTradeParty><ram:Name>Example Steuervertretung GmbH</ram:Name>"
    b"<ram:PostalTradeAddress><ram:PostcodeCode>10115</ram:PostcodeCode>"
    b"<ram:LineOne>Musterstrasse 1</ram:LineOne><ram:LineTwo>Hinterhaus</ram:LineTwo>"
    b"<ram:LineThree>3. OG</ram:LineThree><ram:CityName>Berlin</ram:CityName>"
    b"<ram:CountryID>DE</ram:CountryID><ram:CountrySubDivisionName>Berlin"
    b"</ram:CountrySubDivisionName></ram:PostalTradeAddress><ram:SpecifiedTaxRegistration>"
    b'<ram:ID schemeID="VA">DE123456789</ram:ID></ram:SpecifiedTaxRegistration>'
    b"</ram:SellerTaxRepresentativeTradeParty>"
)
UBL_PAYEE = (
    b'<cac:PayeeParty><cac:PartyIdentification><cbc:ID schemeID="0088">4000001000005</cbc:ID>'
    b"</cac:PartyIdentification><cac:PartyName><cbc:Name>Example Factoring GmbH</cbc:Name>"
    b'</cac:PartyName><cac:PartyLegalEntity><cbc:CompanyID schemeID="0002">HRB 12345'
    b"</cbc:CompanyID></cac:PartyLegalEntity></cac:PayeeParty>"
)
UBL_TAX_REPRESENTATIVE = (
    b"<cac:TaxRepresentativeParty><cac:PartyName><cbc:Name>Example Steuervertretung GmbH"
    b"</cbc:Name></cac:PartyName><cac:PostalAddress><cbc:StreetName>Musterstrasse 1"
    b"</cbc:StreetName><cbc:AdditionalStreetName>Hinterhaus</cbc:AdditionalStreetName>"
    b"<cbc:CityName>Berlin</cbc:CityName><cbc:PostalZone>10115</cbc:PostalZone>"
    b"<cbc:CountrySubentity>Berlin</cbc:CountrySubentity><cac:AddressLine><cbc:Line>3. OG"
    b"</cbc:Line></cac:AddressLine><cac:Country><cbc:IdentificationCode>DE"
    b"</cbc:IdentificationCode></cac:Country></cac:PostalAddress><cac:PartyTaxScheme>"
    b"<cbc:CompanyID>DE123456789</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID>"
    b"</cac:TaxScheme></cac:PartyTaxScheme></cac:TaxRepresentativeParty>"
)
CII_CURRENCY = b"<ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>"
UBL_CUSTOMER_END = b"</cac:AccountingCustomerParty>"
PAYEE = Payee(
    name="Example Factoring GmbH",
    identifier=Identifier(value="4000001000005", scheme="0088"),
    legal_registration_id=Identifier(value="HRB 12345", scheme="0002"),
)
TAX_REPRESENTATIVE = TaxRepresentative(
    name="Example Steuervertretung GmbH",
    vat_id="DE123456789",
    address_line_1="Musterstrasse 1",
    address_line_2="Hinterhaus",
    address_line_3="3. OG",
    city="Berlin",
    post_code="10115",
    country_subdivision="Berlin",
    country_code="DE",
)


# REQ-003-D056
@pytest.mark.parametrize(
    ("base", "data"),
    [
        (
            CII,
            edit(
                edit(
                    edit(
                        CII,
                        b"<ram:ID>[HRA-Eintrag]</ram:ID>",
                        b'<ram:ID schemeID="0002">[HRA-Eintrag]</ram:ID>',
                    ),
                    CII_BUYER_END,
                    CII_BUYER_END + CII_TAX_REPRESENTATIVE,
                ),
                CII_CURRENCY,
                CII_CURRENCY + CII_PAYEE,
            ),
        ),
        (
            UBL,
            edit(
                edit(
                    UBL,
                    b"<cbc:CompanyID>[HRA-Eintrag]</cbc:CompanyID>",
                    b'<cbc:CompanyID schemeID="0002">[HRA-Eintrag]</cbc:CompanyID>',
                ),
                UBL_CUSTOMER_END,
                UBL_CUSTOMER_END + UBL_PAYEE + UBL_TAX_REPRESENTATIVE,
            ),
        ),
    ],
    ids=["cii", "ubl"],
)
def test_the_payee_tax_representative_and_legal_terms(base: bytes, data: bytes) -> None:
    """BG-10, BG-11 with BG-12, the seller's BT-33 and the legal registration's scheme."""
    result = read_invoice(data)
    invoice = read_invoice(base).invoice
    assert invoice.seller is not None
    assert invoice.seller.additional_legal_information == "123/456/7890, HRA-Eintrag in […]"
    assert result.invoice == replace(
        invoice,
        seller=replace(
            invoice.seller,
            legal_registration_id=Identifier(value="[HRA-Eintrag]", scheme="0002"),
        ),
        payee=PAYEE,
        tax_representative=TAX_REPRESENTATIVE,
    )
    assert result.findings == ()


# REQ-003-D056
@pytest.mark.parametrize(
    ("data", "name", "legal_information"),
    [
        (
            CII,
            b"<ram:Name>[Buyer name]</ram:Name>",
            b"<ram:Description>Kunde seit 2010</ram:Description>",
        ),
        (
            UBL,
            b"<cbc:RegistrationName>[Buyer name]</cbc:RegistrationName>",
            b"<cbc:CompanyLegalForm>GmbH</cbc:CompanyLegalForm>",
        ),
    ],
    ids=["cii", "ubl"],
)
def test_the_buyer_has_no_additional_legal_information(
    data: bytes, name: bytes, legal_information: bytes
) -> None:
    """BT-33 is the seller's only: the buyer's element of it isn't read."""
    result = read_invoice(edit(data, name, name + legal_information))
    assert result.invoice == read_invoice(data).invoice
    assert result.findings == ()


# REQ-003-D057
def test_a_ubl_payees_sepa_identifier_is_the_creditor_identifier_only() -> None:
    """Without a mandate it is no direct debit's, and dropped as BT-90, not read as BT-60."""
    payee = (
        b'<cac:PayeeParty><cac:PartyIdentification><cbc:ID schemeID="SEPA">DE98ZZZ09999999999'
        b"</cbc:ID></cac:PartyIdentification><cac:PartyName><cbc:Name>Example Factoring GmbH"
        b"</cbc:Name></cac:PartyName></cac:PayeeParty>"
    )
    result = read_invoice(edit(UBL, UBL_CUSTOMER_END, UBL_CUSTOMER_END + payee))
    assert result.invoice.payee == Payee(name="Example Factoring GmbH")
    assert dropped(result) == ["BT-90"]


CII_SECOND_PAYEE = CII_PAYEE.replace(b"Example Factoring GmbH", b"Example Inkasso GmbH")
UBL_SECOND_PAYEE = UBL_PAYEE.replace(b"Example Factoring GmbH", b"Example Inkasso GmbH")
CII_SECOND_TAX_REPRESENTATIVE = CII_TAX_REPRESENTATIVE.replace(
    b"Example Steuervertretung GmbH", b"Example Fiskalvertretung GmbH"
)
UBL_SECOND_TAX_REPRESENTATIVE = UBL_TAX_REPRESENTATIVE.replace(
    b"Example Steuervertretung GmbH", b"Example Fiskalvertretung GmbH"
)


# REQ-003-D058
@pytest.mark.parametrize(
    ("data", "payee", "tax_representative", "group"),
    [
        (
            edit(CII, CII_CURRENCY, CII_CURRENCY + CII_PAYEE + CII_SECOND_PAYEE),
            PAYEE,
            None,
            "BG-10",
        ),
        (
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END + CII_TAX_REPRESENTATIVE + CII_SECOND_TAX_REPRESENTATIVE,
            ),
            None,
            TAX_REPRESENTATIVE,
            "BG-11",
        ),
        (
            edit(UBL, UBL_CUSTOMER_END, UBL_CUSTOMER_END + UBL_PAYEE + UBL_SECOND_PAYEE),
            PAYEE,
            None,
            "BG-10",
        ),
        (
            edit(
                UBL,
                UBL_CUSTOMER_END,
                UBL_CUSTOMER_END + UBL_TAX_REPRESENTATIVE + UBL_SECOND_TAX_REPRESENTATIVE,
            ),
            None,
            TAX_REPRESENTATIVE,
            "BG-11",
        ),
    ],
    ids=["cii-payee", "cii-tax-representative", "ubl-payee", "ubl-tax-representative"],
)
def test_a_second_payee_or_tax_representative_is_dropped(
    data: bytes, payee: Payee | None, tax_representative: TaxRepresentative | None, group: str
) -> None:
    result = read_invoice(data)
    assert result.invoice.payee == payee
    assert result.invoice.tax_representative == tax_representative
    assert dropped(result) == [group]


# REQ-003-D057
def test_a_dropped_ubl_payees_sepa_identifier_is_no_creditor_identifier() -> None:
    """Only the payee read gives BT-90: the second one is left out whole, not dropped as BT-90
    as well."""
    second = UBL_SECOND_PAYEE.replace(
        b'<cbc:ID schemeID="0088">4000001000005</cbc:ID>',
        b'<cbc:ID schemeID="SEPA">DE98ZZZ09999999999</cbc:ID>',
    )
    result = read_invoice(edit(UBL, UBL_CUSTOMER_END, UBL_CUSTOMER_END + UBL_PAYEE + second))
    assert result.invoice.payee == PAYEE
    assert dropped(result) == ["BG-10"]


CII_SECOND_ADDRESS = (
    b"<ram:PostalTradeAddress><ram:CityName>Hamburg</ram:CityName>"
    b"<ram:CountryID>DE</ram:CountryID></ram:PostalTradeAddress>"
)
UBL_SECOND_ADDRESS = (
    b"<cac:PostalAddress><cbc:CityName>Hamburg</cbc:CityName><cac:Country>"
    b"<cbc:IdentificationCode>DE</cbc:IdentificationCode></cac:Country></cac:PostalAddress>"
)
CII_TAX_REPRESENTATIVE_VAT_ID = b'<ram:ID schemeID="VA">DE123456789</ram:ID>'
UBL_TAX_REPRESENTATIVE_VAT_ID = (
    b"<cac:PartyTaxScheme><cbc:CompanyID>DE123456789</cbc:CompanyID><cac:TaxScheme>"
    b"<cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>"
)


# REQ-003-D073
@pytest.mark.parametrize(
    ("data", "drop"),
    [
        (
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END
                + edit(
                    CII_TAX_REPRESENTATIVE,
                    b"</ram:PostalTradeAddress>",
                    b"</ram:PostalTradeAddress>" + CII_SECOND_ADDRESS,
                ),
            ),
            "BG-12",
        ),
        (
            edit(
                UBL,
                UBL_CUSTOMER_END,
                UBL_CUSTOMER_END
                + edit(
                    UBL_TAX_REPRESENTATIVE,
                    b"</cac:PostalAddress>",
                    b"</cac:PostalAddress>" + UBL_SECOND_ADDRESS,
                ),
            ),
            "BG-12",
        ),
        (
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END
                + edit(
                    CII_TAX_REPRESENTATIVE,
                    b"</ram:SpecifiedTaxRegistration>",
                    b"</ram:SpecifiedTaxRegistration><ram:SpecifiedTaxRegistration>"
                    b'<ram:ID schemeID="VA">DE999999999</ram:ID></ram:SpecifiedTaxRegistration>',
                ),
            ),
            "BT-63",
        ),
        (
            edit(
                UBL,
                UBL_CUSTOMER_END,
                UBL_CUSTOMER_END
                + edit(
                    UBL_TAX_REPRESENTATIVE,
                    UBL_TAX_REPRESENTATIVE_VAT_ID,
                    UBL_TAX_REPRESENTATIVE_VAT_ID
                    + UBL_TAX_REPRESENTATIVE_VAT_ID.replace(b"DE123456789", b"DE999999999"),
                ),
            ),
            "BT-63",
        ),
    ],
    ids=["cii-address", "ubl-address", "cii-vat-id", "ubl-vat-id"],
)
def test_a_tax_representatives_second_address_or_vat_identifier_is_dropped(
    data: bytes, drop: str
) -> None:
    result = read_invoice(data)
    assert result.invoice.tax_representative == TAX_REPRESENTATIVE
    assert dropped(result) == [drop]


# REQ-003-D073
@pytest.mark.parametrize(
    "data",
    [
        edit(
            CII,
            CII_CURRENCY,
            CII_CURRENCY
            + edit(
                CII_PAYEE,
                b"</ram:SpecifiedLegalOrganization>",
                b"</ram:SpecifiedLegalOrganization><ram:SpecifiedLegalOrganization>"
                b"<ram:ID>HRB 99999</ram:ID></ram:SpecifiedLegalOrganization>",
            ),
        ),
        edit(
            UBL,
            UBL_CUSTOMER_END,
            UBL_CUSTOMER_END
            + edit(
                UBL_PAYEE,
                b"</cac:PartyLegalEntity>",
                b"</cac:PartyLegalEntity><cac:PartyLegalEntity><cbc:CompanyID>HRB 99999"
                b"</cbc:CompanyID></cac:PartyLegalEntity>",
            ),
        ),
    ],
    ids=["cii", "ubl"],
)
def test_a_payees_second_legal_organization_is_dropped(data: bytes) -> None:
    result = read_invoice(data)
    assert result.invoice.payee == PAYEE
    assert dropped(result) == ["BT-61"]


# REQ-003-D059
@pytest.mark.parametrize(
    ("scheme", "how"),
    [(b"", "without schemeID"), (b' schemeID="FC"', "with schemeID 'FC', not VA,")],
    ids=["without-scheme", "other-scheme"],
)
def test_a_cii_tax_representatives_vat_identifier_is_one_with_scheme_va(
    scheme: bytes, how: str
) -> None:
    """As CEN's `BR-56` counts only `VA`, one without a scheme or with another is left out with a
    finding (REQ-003-PRS-F011)."""
    representative = edit(
        CII_TAX_REPRESENTATIVE,
        CII_TAX_REPRESENTATIVE_VAT_ID,
        b"<ram:ID%s>DE123456789</ram:ID>" % scheme,
    )
    result = read_invoice(edit(CII, CII_BUYER_END, CII_BUYER_END + representative))
    assert result.invoice.tax_representative == replace(TAX_REPRESENTATIVE, vat_id=None)
    assert [(f.rule, f.text) for f in result.findings] == [
        (
            "HAFL-DROPPED",
            f"BT-63 in a ram:SpecifiedTaxRegistration {how} is left out: 'DE123456789'",
        )
    ]


# REQ-003-D072
@pytest.mark.parametrize("tax_scheme", ["VA", "GST"])
def test_a_ubl_tax_representatives_tax_scheme_of_another_tax_is_left_out_with_a_finding(
    tax_scheme: str, selects: Callable[[bytes, str], Element]
) -> None:
    """EN 16931 has no tax registration identifier for the tax representative, and CEN's `BR-56`
    counts only VAT's; as in CII, the identifier is left out with a finding (REQ-003-PRS-F011)."""
    representative = UBL_TAX_REPRESENTATIVE.replace(
        b"<cbc:ID>VAT</cbc:ID>", b"<cbc:ID>%s</cbc:ID>" % tax_scheme.encode()
    )
    data = edit(UBL, UBL_CUSTOMER_END, UBL_CUSTOMER_END + representative)
    result = read_invoice(data)
    assert result.invoice.tax_representative == replace(TAX_REPRESENTATIVE, vat_id=None)
    assert [(f.rule, f.text) for f in result.findings] == [
        (
            "HAFL-DROPPED",
            f"BT-63 in a cac:PartyTaxScheme of the tax scheme {tax_scheme!r}, not VAT, is left"
            " out: 'DE123456789'",
        )
    ]
    assert selects(data, result.findings[0].location).text == "DE123456789"


# REQ-003-D059
def test_a_ubl_tax_representatives_tax_scheme_vat_in_any_case_gives_its_vat_identifier() -> None:
    """As CEN's rules compare it (REQ-003-PRS-F011)."""
    representative = UBL_TAX_REPRESENTATIVE.replace(
        b"<cbc:ID>VAT</cbc:ID>", b"<cbc:ID>vat</cbc:ID>"
    )
    result = read_invoice(edit(UBL, UBL_CUSTOMER_END, UBL_CUSTOMER_END + representative))
    assert result.invoice.tax_representative == TAX_REPRESENTATIVE
    assert result.findings == ()


# REQ-001-PRS-F005: findings the KoSIT suite's files give no case of

UBL_CREDIT_NOTE = (
    ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml"
).read_bytes()


def credit_note(*documents: bytes) -> bytes:
    """CEN's credit note with these additional document references before its seller."""
    return edit(UBL_CREDIT_NOTE, UBL_SUPPLIER, b"".join(documents) + UBL_SUPPLIER)


def added(data: bytes, base: bytes) -> list[tuple[str, str]]:
    """The rule and text of each finding on `data` that `base`, which it changes, doesn't get."""
    before = read_invoice(base).findings
    return [(f.rule, f.text) for f in read_invoice(data).findings if f not in before]


# REQ-003-D089, REQ-003-D105
# REQ-001-D024
@pytest.mark.parametrize(
    ("data", "base", "field", "value", "text"),
    [
        pytest.param(
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END + cii_document(b"50", b"T-17", b"<ram:Name>Los 3</ram:Name>"),
            ),
            CII,
            "tender_or_lot_reference",
            "T-17",
            "BT-123 in BT-17's additional document (type code 50) is left out: 'Los 3'",
            id="cii-bt-17",
        ),
        pytest.param(
            edit(
                CII,
                CII_BUYER_END,
                CII_BUYER_END + cii_document(b"130", b"O-18", b"<ram:Name>Meter 7</ram:Name>"),
            ),
            CII,
            "invoiced_object_id",
            Identifier(value="O-18"),
            "BT-123 in BT-18's additional document (type code 130) is left out: 'Meter 7'",
            id="cii-bt-18",
        ),
        pytest.param(
            edit(
                UBL,
                UBL_SUPPLIER,
                ubl_document(
                    b"130",
                    b"<cbc:ID>O-18</cbc:ID><cbc:DocumentDescription>Meter 7"
                    b"</cbc:DocumentDescription>",
                )
                + UBL_SUPPLIER,
            ),
            UBL,
            "invoiced_object_id",
            Identifier(value="O-18"),
            "BT-123 in BT-18's additional document (type code 130) is left out: 'Meter 7'",
            id="ubl-bt-18",
        ),
        pytest.param(
            credit_note(
                ubl_document(
                    b"50",
                    b"<cbc:ID>P-11</cbc:ID><cbc:DocumentDescription>Neubau</cbc:DocumentDescription>",
                )
            ),
            UBL_CREDIT_NOTE,
            "project_reference",
            "P-11",
            "BT-123 in BT-11's additional document (type code 50) is left out: 'Neubau'",
            id="ubl-credit-note-bt-11",
        ),
    ],
)
def test_a_supporting_documents_term_in_another_reference_names_both(
    data: bytes, base: bytes, field: str, value: object, text: str
) -> None:
    """The additional document of BT-11, BT-17 or BT-18 holds only the identifier: a description
    (BT-123) in it is left out with a finding naming the term and the reference."""
    assert getattr(read_invoice(data).invoice, field) == value
    assert added(data, base) == [("HAFL-DROPPED", text)]


# REQ-003-D102
# REQ-001-D026
@pytest.mark.parametrize(
    "documents",
    [
        (
            ubl_document(b"50", b"<cbc:ID>P-11</cbc:ID>"),
            ubl_document(b"50", b"<cbc:ID>P-12</cbc:ID>"),
        ),
        (ubl_document(b"50", b"<cbc:ID>P-11</cbc:ID><cbc:ID>P-12</cbc:ID>"),),
    ],
    ids=["two-documents", "two-identifiers"],
)
def test_a_credit_notes_second_project_reference_names_bt_11(documents: tuple[bytes, ...]) -> None:
    data = credit_note(*documents)
    assert read_invoice(data).invoice.project_reference == "P-11"
    assert added(data, UBL_CREDIT_NOTE) == [
        ("HAFL-DROPPED", "BT-11 appears more than once; this one is left out: 'P-12'")
    ]


# REQ-001-D025
@pytest.mark.parametrize(
    ("data", "base", "terms"),
    [
        (
            edit(
                UBL, UBL_SUPPLIER, ubl_document(b"916<b/>", b"<cbc:ID>D-1</cbc:ID>") + UBL_SUPPLIER
            ),
            UBL,
            "BG-24, BT-18",
        ),
        (
            credit_note(ubl_document(b"916<b/>", b"<cbc:ID>D-1</cbc:ID>")),
            UBL_CREDIT_NOTE,
            "BG-24, BT-11, BT-18",
        ),
    ],
    ids=["invoice", "credit-note"],
)
def test_an_additional_documents_type_code_names_what_it_selects(
    data: bytes, base: bytes, terms: str
) -> None:
    """The type code of a UBL additional document selects BT-18 or a supporting document (BG-24),
    and in a credit note also BT-11."""
    assert added(data, base) == [
        (
            "HAFL-VALUE",
            f"{terms} (cbc:DocumentTypeCode) is not written as text alone, without elements:"
            " '916'; read as missing",
        )
    ]


# REQ-001-D026
def test_a_ubl_payees_second_legal_registration_identifier_names_bt_61() -> None:
    payee = edit(
        UBL_PAYEE,
        b"</cbc:CompanyID>",
        b"</cbc:CompanyID><cbc:CompanyID>HRB 67890</cbc:CompanyID>",
    )
    data = edit(UBL, UBL_CUSTOMER_END, UBL_CUSTOMER_END + payee)
    assert read_invoice(data).invoice.payee == PAYEE
    assert added(data, UBL) == [
        ("HAFL-DROPPED", "BT-61 appears more than once; this one is left out: 'HRB 67890'")
    ]


# REQ-003-D112
# REQ-001-D026
def test_a_ubl_payment_means_text_given_otherwise_names_bt_82() -> None:
    code = b"<cbc:PaymentMeansCode>58</cbc:PaymentMeansCode>"
    data = edit(
        UBL,
        code,
        b'<cbc:PaymentMeansCode name="SEPA credit transfer">58</cbc:PaymentMeansCode>',
    )
    data = edit(
        data,
        b"</cac:PaymentMeans>",
        b'</cac:PaymentMeans><cac:PaymentMeans><cbc:PaymentMeansCode name="Credit transfer">58'
        b"</cbc:PaymentMeansCode></cac:PaymentMeans>",
    )
    result = read_invoice(data)
    assert result.invoice.payment_instructions is not None
    assert result.invoice.payment_instructions.means_text == "SEPA credit transfer"
    assert added(data, UBL) == [
        (
            "HAFL-DROPPED",
            "BT-82 appears again with another value; this one is left out: 'Credit transfer'",
        )
    ]


# REQ-003-D020
# REQ-001-D027
def test_a_ubl_vat_entrys_second_tax_category_names_its_terms() -> None:
    data = edit(
        UBL,
        b"</cac:TaxSubtotal>",
        b"<cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>19</cbc:Percent></cac:TaxCategory>"
        b"</cac:TaxSubtotal>",
    )
    assert read_invoice(data).invoice.vat_breakdown == read_invoice(UBL).invoice.vat_breakdown
    assert added(data, UBL) == [
        (
            "HAFL-DROPPED",
            "BT-118, BT-119, BT-120, BT-121 (cac:TaxCategory) appears more than once;"
            " this one is left out",
        )
    ]


# REQ-001-D028
def test_a_cii_vat_point_date_code_holding_an_element_names_bt_8() -> None:
    # In the VAT breakdown, after the category code, where CII's XML Schema has it.
    category = b"</ram:CategoryCode>"
    end = CII.index(category, CII.index(b"<ram:BasisAmount>314.86")) + len(category)
    data = CII[:end] + b"<ram:DueDateTypeCode>5<ram:Code/></ram:DueDateTypeCode>" + CII[end:]
    assert read_invoice(data).invoice.vat_point_date_code is None
    assert added(data, CII) == [
        (
            "HAFL-VALUE",
            "BT-8 is not written as text alone, without elements: '5'; read as missing",
        )
    ]


# REQ-003-PRS-F015: the other Factur-X EXTENDED terms, in every profile

DATE_102 = b'<udt:DateTimeString format="102">'
TERM_WITH_DISCOUNT = (
    b"<ram:SpecifiedTradePaymentTerms><ram:Description>Rate 1</ram:Description>"
    b"<ram:DueDateDateTime>" + DATE_102 + b"20260115</udt:DateTimeString></ram:DueDateDateTime>"
    b"<ram:PartialPaymentAmount>100.00</ram:PartialPaymentAmount>"
    b"<ram:ApplicableTradePaymentDiscountTerms>"
    b"<ram:BasisDateTime>" + DATE_102 + b"20260110</udt:DateTimeString></ram:BasisDateTime>"
    b'<ram:BasisPeriodMeasure unitCode="DAY">10</ram:BasisPeriodMeasure>'
    b"<ram:BasisAmount>100.00</ram:BasisAmount>"
    b"<ram:CalculationPercent>2.00</ram:CalculationPercent>"
    b"<ram:ActualDiscountAmount>2.00</ram:ActualDiscountAmount>"
    b"</ram:ApplicableTradePaymentDiscountTerms></ram:SpecifiedTradePaymentTerms>"
)
TERMS_START = CII.index(b"<ram:SpecifiedTradePaymentTerms>")
TERMS_END = CII.index(b"</ram:SpecifiedTradePaymentTerms>") + len(
    b"</ram:SpecifiedTradePaymentTerms>"
)
ORIGINAL_TERMS = CII[TERMS_START:TERMS_END]
DISCOUNT = PaymentDiscount(
    basis_date=date(2026, 1, 10),
    basis_period=Decimal(10),
    basis_period_unit="DAY",
    basis_amount=Decimal("100.00"),
    percent=Decimal("2.00"),
    amount=Decimal("2.00"),
)


# REQ-003-D148, REQ-003-D156
@pytest.mark.parametrize("specification_id", [XRECHNUNG_ID, EXTENDED_ID])
def test_a_payment_term_with_a_partial_amount_and_a_discount_is_a_schedule(
    specification_id: bytes,
) -> None:
    data = edit(edit(CII, XRECHNUNG_ID, specification_id), ORIGINAL_TERMS, TERM_WITH_DISCOUNT)
    result = read_invoice(data)
    assert result.invoice.due_date == date(2026, 1, 15)
    assert result.invoice.payment_terms == "Rate 1"
    assert result.invoice.payment_schedule == (
        PaymentTerm(
            description="Rate 1",
            due_date=date(2026, 1, 15),
            partial_amount=Decimal("100.00"),
            discount=DISCOUNT,
        ),
    )
    assert result.findings == ()


# REQ-003-D148
# REQ-002-D134
def test_a_second_partial_amount_is_left_out() -> None:
    second = b"<ram:PartialPaymentAmount>100.00</ram:PartialPaymentAmount>"
    term = TERM_WITH_DISCOUNT.replace(second, second + second.replace(b"100", b"200"))
    result = read_invoice(edit(CII, ORIGINAL_TERMS, term))
    [scheduled] = result.invoice.payment_schedule
    assert scheduled.partial_amount == Decimal("100.00")
    assert [(f.rule, f.terms) for f in result.findings] == [("HAFL-DROPPED", ("BT-X-275",))]


def with_order_dates_fax_and_delivery_note(data: bytes) -> bytes:
    def document(name: bytes, reference: bytes, day: bytes) -> bytes:
        return (
            b"<ram:" + name + b"><ram:IssuerAssignedID>" + reference + b"</ram:IssuerAssignedID>"
            b'<ram:FormattedIssueDateTime><qdt:DateTimeString format="102">'
            + day
            + b"</qdt:DateTimeString></ram:FormattedIssueDateTime></ram:"
            + name
            + b">"
        )

    orders = document(b"SellerOrderReferencedDocument", b"SO-1", b"20260102") + document(
        b"BuyerOrderReferencedDocument", b"PO-1", b"20260101"
    )
    data = edit(data, b"</ram:BuyerTradeParty>", b"</ram:BuyerTradeParty>" + orders)
    fax = (
        b"<ram:FaxUniversalCommunication><ram:CompleteNumber>+49 1234-5679</ram:CompleteNumber>"
        b"</ram:FaxUniversalCommunication>"
    )
    data = edit(data, b"</ram:DefinedTradeContact>", fax + b"</ram:DefinedTradeContact>")
    buyer_contact = (
        b"<ram:DefinedTradeContact>" + fax.replace(b"5679", b"9999") + b"</ram:DefinedTradeContact>"
    )
    data = edit(data, b"</ram:BuyerTradeParty>", buyer_contact + b"</ram:BuyerTradeParty>")
    note = document(b"DeliveryNoteReferencedDocument", b"DN-1", b"20260103").replace(
        b"</ram:IssuerAssignedID>", b"</ram:IssuerAssignedID><ram:LineID>2</ram:LineID>"
    )
    quantity = b'<ram:BilledQuantity unitCode="XPP">1</ram:BilledQuantity>'
    return data.replace(quantity, quantity + note, 1)


# REQ-003-D149
@pytest.mark.parametrize("specification_id", [XRECHNUNG_ID, EXTENDED_ID])
def test_order_dates_fax_numbers_and_a_line_delivery_note_are_read(
    specification_id: bytes,
) -> None:
    data = edit(CII, XRECHNUNG_ID, specification_id)
    result = read_invoice(with_order_dates_fax_and_delivery_note(data))
    invoice = result.invoice
    assert (invoice.purchase_order_reference, invoice.purchase_order_date) == (
        "PO-1",
        date(2026, 1, 1),
    )
    assert (invoice.sales_order_reference, invoice.sales_order_date) == ("SO-1", date(2026, 1, 2))
    assert invoice.seller is not None
    assert invoice.seller.contact is not None
    assert invoice.seller.contact.fax == "+49 1234-5679"
    assert invoice.buyer is not None
    assert invoice.buyer.contact == Contact(fax="+49 1234-9999")
    assert invoice.lines[0].delivery_note == DeliveryNote(
        reference="DN-1", line_id="2", date=date(2026, 1, 3)
    )
    assert invoice.lines[1].delivery_note is None
    assert result.findings == ()


# REQ-003-D222
@pytest.mark.parametrize(
    ("name", "term", "order"),
    [(b"Buyer", "BT-X-147", "purchase_order"), (b"Seller", "BT-X-146", "sales_order")],
    ids=["BT-13", "BT-14"],
)
def test_an_order_date_comes_from_the_order_document_read(
    name: bytes, term: str, order: str
) -> None:
    """The date of another order document is left out with a finding."""
    tag = b"ram:" + name + b"OrderReferencedDocument>"

    def dated(day: bytes) -> bytes:
        return (
            b"<"
            + tag
            + b'<ram:FormattedIssueDateTime><qdt:DateTimeString format="102">'
            + day
            + b"</qdt:DateTimeString></ram:FormattedIssueDateTime></"
            + tag
        )

    referenced = b"<" + tag + b"<ram:IssuerAssignedID>O-1</ram:IssuerAssignedID></" + tag
    first, second = dated(b"20260101"), dated(b"20260102")
    end = b"</ram:BuyerTradeParty>"
    for documents, expected, left_out in (
        (first + referenced, ["O-1", None], ["20260101"]),
        (referenced + first, ["O-1", None], ["20260101"]),
        (first, [None, date(2026, 1, 1)], []),
        (first + second, [None, date(2026, 1, 1)], ["20260102"]),
    ):
        result = read_invoice(edit(CII, end, end + documents))
        read = [getattr(result.invoice, f"{order}_{field}") for field in ("reference", "date")]
        assert read == expected
        assert dropped(result) == [term] * len(left_out)
        assert all(day in f.text for day, f in zip(left_out, result.findings, strict=True))


# REQ-003-D162
def test_malformed_extended_dates_are_missing_with_a_finding() -> None:
    data = with_order_dates_fax_and_delivery_note(CII)
    for day in (b"20260101", b"20260102", b"20260103"):
        data = edit(data, day, b"x")
    data = edit(data, ORIGINAL_TERMS, TERM_WITH_DISCOUNT.replace(b"20260110", b"x"))
    result = read_invoice(data)
    invoice = result.invoice
    assert (invoice.purchase_order_date, invoice.sales_order_date) == (None, None)
    assert invoice.lines[0].delivery_note == DeliveryNote(reference="DN-1", line_id="2")
    assert invoice.payment_schedule[0].discount == replace(DISCOUNT, basis_date=None)
    assert sorted((f.rule, f.text.split()[0]) for f in result.findings) == [
        ("HAFL-VALUE", "BT-X-146"),
        ("HAFL-VALUE", "BT-X-147"),
        ("HAFL-VALUE", "BT-X-282"),
        ("HAFL-VALUE", "BT-X-94"),
    ]


# REQ-003-D150
def test_a_term_holding_only_a_direct_debit_mandate_gives_no_schedule() -> None:
    mandate = (
        b"<ram:SpecifiedTradePaymentTerms><ram:DirectDebitMandateID>M1</ram:DirectDebitMandateID>"
        b"</ram:SpecifiedTradePaymentTerms>"
    )
    result = read_invoice(edit(CII, ORIGINAL_TERMS, ORIGINAL_TERMS + mandate))
    assert result.invoice.payment_schedule == ()
    assert result.invoice.payment_terms == "Zahlbar sofort ohne Abzug."
    assert result.findings == ()


# REQ-003-D150
def test_a_first_terms_malformed_due_date_is_bt_9_missing() -> None:
    """REQ-003-PRS-F015: BT-9 is the first due date holding a value, a malformed one too."""
    first = TERM_WITH_DISCOUNT.replace(b">20260115<", b">2026-01-15<")
    second = TERM_WITH_DISCOUNT.replace(b">20260115<", b">20260215<")
    result = read_invoice(edit(CII, ORIGINAL_TERMS, first + second))
    assert result.invoice.due_date is None
    assert [term.due_date for term in result.invoice.payment_schedule] == [
        None,
        date(2026, 2, 15),
    ]
    assert [(f.rule, f.terms) for f in result.findings] == [("HAFL-VALUE", ("BT-9",))]
