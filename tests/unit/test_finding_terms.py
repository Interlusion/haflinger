"""Findings name the business terms they concern (REQ-002-PRS-F016)."""

import re
import time
from dataclasses import replace
from pathlib import Path

import pytest

from haflinger import (
    Finding,
    InvoiceWriteError,
    check_german_vat,
    read_invoice,
    validate,
    write_cii,
)
from haflinger._input import open_invoice
from haflinger._validation import with_terms
from haflinger._xml import MAX_SIZE

ROOT = Path(__file__).resolve().parents[2]
STANDARD = ROOT / "tests/data/kosit-testsuite/instances/standard"
CII = (STANDARD / "01.01a-INVOICE_uncefact.xml").read_bytes()
UBL = (STANDARD / "01.01a-INVOICE_ubl.xml").read_bytes()
CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
RSM = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
RAM = "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"


def edited(data: bytes, old: bytes, new: bytes) -> bytes:
    assert data.count(old) >= 1
    return data.replace(old, new, 1)


def terms(findings: tuple[Finding, ...], rule: str) -> list[tuple[str, ...]]:
    return [finding.terms for finding in findings if finding.rule == rule]


# REQ-002-D132
def test_a_finding_made_without_terms_has_none() -> None:
    assert Finding(rule="X", flag="error", location="/", text="BT-1").terms == ()


# REQ-002-D133
def test_the_terms_a_rules_text_names() -> None:
    """In order, each once; the location's fields aren't added."""
    data = edited(
        UBL, b'<cbc:PayableAmount currencyID="EUR">', b'<cbc:PayableAmount currencyID="EUR">1'
    )
    assert terms(validate(data), "BR-CO-16") == [("BT-115", "BT-112", "BT-113", "BT-114")]


# REQ-002-D135
@pytest.mark.parametrize(
    ("data", "rule"),
    [
        (edited(CII, b"<ram:TypeCode>380", b"<ram:TypeCode>999"), "BR-CL-01"),
        (edited(UBL, b"<cbc:InvoiceTypeCode>380", b"<cbc:InvoiceTypeCode>999"), "BR-CL-01"),
    ],
    ids=["cii", "ubl"],
)
def test_where_the_text_names_none_the_fields_of_the_element(data: bytes, rule: str) -> None:
    assert terms(validate(data), rule) == [("BT-3",)]


# REQ-002-D136
def test_a_rule_on_an_attribute_names_its_elements_fields() -> None:
    """BR-CL-23 checks the unit code (BT-130), an attribute of the quantity (BT-129), and is
    located at the quantity."""
    data = edited(CII, b'unitCode="XPP"', b'unitCode="QQQ"')
    assert terms(validate(data), "BR-CL-23") == [("BT-129", "BT-130")]


CII_BUYER_ADDRESS = re.compile(
    rb"<ram:URIUniversalCommunication>\s*<ram:URIID[^>]*>buyer@info\.de</ram:URIID>\s*"
    rb"</ram:URIUniversalCommunication>"
)
CII_SELLER_ADDRESS = re.compile(
    rb"<ram:URIUniversalCommunication>\s*<ram:URIID[^>]*>seller@email\.de</ram:URIID>\s*"
    rb"</ram:URIUniversalCommunication>"
)


def removed(data: bytes, pattern: re.Pattern[bytes]) -> bytes:
    edited, count = pattern.subn(b"", data)
    assert count == 1
    return edited


# REQ-002-D139
@pytest.mark.parametrize(
    ("data", "rule", "expected"),
    [
        (removed(CII, CII_BUYER_ADDRESS), "PEPPOL-EN16931-R010", ("BT-49",)),
        (
            edited(UBL, b'<cbc:EndpointID schemeID="EM">buyer@info.de</cbc:EndpointID>', b""),
            "PEPPOL-EN16931-R010",
            ("BT-49",),
        ),
        (removed(CII, CII_SELLER_ADDRESS), "PEPPOL-EN16931-R020", ("BT-34",)),
        (
            edited(UBL, b'<cbc:EndpointID schemeID="EM">seller@email.de</cbc:EndpointID>', b""),
            "PEPPOL-EN16931-R020",
            ("BT-34",),
        ),
        (
            edited(CII, b"<ram:TypeCode>58</ram:TypeCode>", b"<ram:TypeCode>59</ram:TypeCode>"),
            "PEPPOL-EN16931-R061",
            ("BT-89",),
        ),
        (
            edited(UBL, b"<cbc:PaymentMeansCode>58", b"<cbc:PaymentMeansCode>59"),
            "PEPPOL-EN16931-R061",
            ("BT-89",),
        ),
    ],
    ids=["r010-cii", "r010-ubl", "r020-cii", "r020-ubl", "r061-cii", "r061-ubl"],
)
def test_a_missing_term_peppols_text_doesnt_name(
    data: bytes, rule: str, expected: tuple[str, ...]
) -> None:
    """A missing electronic address or mandate reference: Peppol's rule names no term and is
    located at the party's or the payment means' element, which gives no field."""
    assert terms(validate(data), rule) == [expected]


# REQ-002-D140
def test_the_xml_schema_checks_findings() -> None:
    data = edited(UBL, b"<cbc:IssueDate>2016-04-04", b"<cbc:IssueDate>x")
    assert terms(validate(data), "HAFL-XSD") == [("BT-2",)]


# REQ-002-D141
def test_an_element_without_a_field_names_none() -> None:
    data = edited(UBL, b"<cbc:IssueDate>", b"<cbc:Unknown>x</cbc:Unknown><cbc:IssueDate>")
    assert terms(validate(data), "HAFL-XSD") == [()]


# REQ-002-D150
def test_readings_findings() -> None:
    data = edited(
        UBL,
        b'<cbc:TaxExclusiveAmount currencyID="EUR">',
        b'<cbc:TaxExclusiveAmount currencyID="EUR">x',
    )
    assert terms(read_invoice(data).findings, "HAFL-VALUE") == [("BT-109",)]


# REQ-002-D151
def test_the_german_vat_checks_findings() -> None:
    assert terms(check_german_vat(CII), "BR-DE-TMP-32") == [("BT-72", "BG-14", "BG-26")]


# REQ-002-D152
def test_a_refusal_after_writing() -> None:
    invoice = read_invoice(CII).invoice
    with pytest.raises(InvoiceWriteError) as raised:
        write_cii(replace(invoice, currency_code="QQQ"))
    assert ("BT-5",) in terms(raised.value.findings, "BR-CL-04")


# REQ-002-D146
@pytest.mark.parametrize(
    ("data", "rule", "expected"),
    [
        (edited(UBL, b"<cbc:IssueDate>2016-04-04", b"<cbc:IssueDate>BT-5"), "HAFL-XSD", ("BT-2",)),
        (
            edited(
                UBL,
                b'<cbc:TaxExclusiveAmount currencyID="EUR">',
                b'<cbc:TaxExclusiveAmount currencyID="EUR">BT-8 x',
            ),
            "HAFL-VALUE",
            ("BT-109",),
        ),
    ],
    ids=["xml-schema", "reading"],
)
def test_a_value_that_looks_like_a_term_names_none(
    data: bytes, rule: str, expected: tuple[str, ...]
) -> None:
    """Haflinger's own findings quote the invoice's values; their terms are those they are made
    for."""
    findings = validate(data) if rule == "HAFL-XSD" else read_invoice(data).findings
    assert terms(findings, rule) == [expected]


# REQ-002-D137
def test_a_term_with_its_scheme() -> None:
    """BR-CL-25 checks the scheme of an electronic address (BT-49-1), located at the address."""
    data = edited(
        CII,
        b'<ram:URIID schemeID="EM">buyer@info.de',
        b'<ram:URIID schemeID="QQ">buyer@info.de',
    )
    assert terms(validate(data), "BR-CL-25") == [("BT-49", "BT-49-1")]


# REQ-002-D138
def test_a_term_a_text_names_twice_once() -> None:
    """BR-30's text names both dates of a line's period twice."""
    data = edited(CII, b"20161231</udt:DateTimeString>", b"20150101</udt:DateTimeString>")
    (named,) = terms(validate(data), "BR-30")
    assert sorted(named) == ["BT-134", "BT-135"]


# REQ-002-D154
def test_a_written_invoice_too_large_to_read_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """Its XML Schema findings, without terms."""
    monkeypatch.setattr("haflinger._write.MAX_SIZE", 1_000)
    with pytest.raises(InvoiceWriteError) as raised:
        write_cii(replace(read_invoice(CII).invoice, number=None))
    assert terms(raised.value.findings, "HAFL-XSD") == [()]


# REQ-002-D147
def test_a_group_left_out_names_the_group() -> None:
    delivery = (
        b"<cac:Delivery><cbc:ActualDeliveryDate>2016-01-01</cbc:ActualDeliveryDate></cac:Delivery>"
    )
    data = edited(UBL, b"<cac:PaymentMeans>", delivery * 2 + b"<cac:PaymentMeans>")
    assert terms(read_invoice(data).findings, "HAFL-DROPPED") == [("BG-13",)]


# REQ-002-D142
def test_a_code_that_only_selects_a_group_names_no_field() -> None:
    """A supporting document's type code selects BG-24, BT-17 or BT-18 and gives none of them."""
    data = (STANDARD / "01.09a-INVOICE_uncefact.xml").read_bytes()
    opened = open_invoice(data, MAX_SIZE, pdf="")
    location = (
        f"{opened.reading.root.path}/Q{{{RSM}}}SupplyChainTradeTransaction[1]"
        f"/Q{{{RAM}}}ApplicableHeaderTradeAgreement[1]/Q{{{RAM}}}AdditionalReferencedDocument[1]"
        f"/Q{{{RAM}}}TypeCode[1]"
    )
    (finding,) = with_terms(opened, [Finding(rule="X", flag="error", location=location, text="")])
    assert finding.terms == ()


# REQ-002-D155
def test_the_terms_of_many_findings_in_linear_time() -> None:
    """20,000 lines, each with a finding: about 1.5 s, 14 s were it quadratic."""
    line = re.search(rb"<cac:InvoiceLine>.*?</cac:InvoiceLine>", UBL, re.DOTALL)
    assert line is not None
    count = 20_000
    opened = open_invoice(edited(UBL, line[0], line[0] * count), 64 * 1024 * 1024, pdf="")
    root = opened.reading.root.path
    findings = [
        Finding(
            rule="X",
            flag="error",
            location=f"{root}/Q{{{CAC}}}InvoiceLine[{n}]/Q{{{CBC}}}InvoicedQuantity[1]",
            text="",
        )
        for n in range(1, count + 1)
    ]
    started = time.thread_time()  # not the time other processes take
    named = with_terms(opened, findings)
    assert time.thread_time() - started < 6
    assert {finding.terms for finding in named} == {("BT-129", "BT-130")}


# REQ-002-D148
def test_a_group_of_several_fields_left_out_names_each() -> None:
    category = b"<cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>19</cbc:Percent></cac:TaxCategory>"
    data = edited(UBL, b"</cac:TaxSubtotal>", category + b"</cac:TaxSubtotal>")
    dropped = terms(read_invoice(data).findings, "HAFL-DROPPED")
    assert dropped == [("BT-118", "BT-119", "BT-120", "BT-121")]
