"""Reading rules of REQ-003 whose cases are one small change to KoSIT's case 01.01a or to CEN's
credit note each; the larger ones are in test_read."""

import re
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from haflinger import (
    AllowanceCharge,
    Identifier,
    Invoice,
    PaymentDiscount,
    PaymentTerm,
    read_invoice,
)

DATA = Path(__file__).resolve().parents[1] / "data"
STANDARD = DATA / "kosit-testsuite/instances/standard"
CII = (STANDARD / "01.01a-INVOICE_uncefact.xml").read_bytes()
UBL = (STANDARD / "01.01a-INVOICE_ubl.xml").read_bytes()
CREDIT_NOTE = next((DATA / "cen-en16931").rglob("ubl-tc434-creditnote1.xml")).read_bytes()
EXTENDED = CII.replace(
    b"urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0",
    b"urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended",
)
VAT = b"<ram:TypeCode>VAT</ram:TypeCode>"
SCHEME = b"<cac:TaxScheme><cbc:ID>%s</cbc:ID></cac:TaxScheme>"


def put(data: bytes, new: bytes, *, before: bytes = b"", after: bytes = b"") -> bytes:
    """`data` with `new` before or after the first occurrence of the text given."""
    anchor = before or after
    assert anchor in data, anchor
    return data.replace(anchor, new + anchor if before else anchor + new, 1)


def refs(*documents: bytes, data: bytes = CII) -> bytes:
    return put(data, b"".join(documents), after=b"</ram:BuyerTradeParty>")


def head(*elements: bytes, data: bytes = UBL) -> bytes:
    """`data`, a UBL invoice or credit note, with these elements before its seller."""
    return put(data, b"".join(elements), before=b"<cac:AccountingSupplierParty>")


def settled(*elements: bytes, data: bytes = CII) -> bytes:
    """`data` with these elements before its payment terms."""
    return put(data, b"".join(elements), before=b"<ram:SpecifiedTradePaymentTerms>")


def dropped(data: bytes) -> list[str]:
    """The term each `HAFL-DROPPED` finding on `data` names first."""
    return [
        finding.text.split()[0].rstrip(",")
        for finding in read_invoice(data).findings
        if finding.rule == "HAFL-DROPPED"
    ]


OTHER_LINE_DOCUMENT = (
    b"<ram:AdditionalReferencedDocument><ram:URIID>u</ram:URIID><ram:TypeCode>916</ram:TypeCode>"
    b'<ram:Name>n</ram:Name><ram:AttachmentBinaryObject mimeCode="text/csv" filename="a.csv">QUI='
    b"</ram:AttachmentBinaryObject></ram:AdditionalReferencedDocument>"
)


@pytest.mark.parametrize(
    ("base", "data"),
    [
        # REQ-003-D117
        pytest.param(
            CII,
            put(
                CII,
                b"<ram:SpecifiedTradeSettlementPaymentMeans/>",
                before=b"<ram:SpecifiedTradeSettlementPaymentMeans>",
            ),
            id="empty-payment-means",
        ),
        # REQ-003-D053
        pytest.param(
            CII, settled(b"<ram:SpecifiedTradeAllowanceCharge/>"), id="empty-allowance-charge"
        ),
        # REQ-003-D146
        pytest.param(
            CII,
            put(
                CII,
                b'<ram:GlobalID schemeID="0160"> </ram:GlobalID>',
                before=b"<ram:SellerAssignedID>",
            ),
            id="standard-identifiers-scheme-alone-cii",
        ),
        # REQ-003-D146
        pytest.param(
            UBL,
            put(
                UBL,
                b'<cac:StandardItemIdentification><cbc:ID schemeID="0160"> </cbc:ID>'
                b"</cac:StandardItemIdentification>",
                before=b"<cac:CommodityClassification>",
            ),
            id="standard-identifiers-scheme-alone-ubl",
        ),
        # REQ-003-D026
        pytest.param(CII, CII.replace(VAT, b""), id="taxes-without-type-code"),
        # REQ-003-D026
        pytest.param(
            UBL,
            re.sub(
                rb"(</cbc:Percent>)\s*<cac:TaxScheme>.*?</cac:TaxScheme>", rb"\1", UBL, flags=re.S
            ),
            id="tax-categories-without-tax-scheme",
        ),
        # REQ-003-D160
        pytest.param(
            CII,
            put(
                CII,
                b"<ram:ApplicableTradePaymentPenaltyTerms><ram:CalculationPercent>2"
                b"</ram:CalculationPercent></ram:ApplicableTradePaymentPenaltyTerms>",
                before=b"</ram:SpecifiedTradePaymentTerms>",
            ),
            id="penalty-terms",
        ),
        # REQ-003-D030
        pytest.param(
            UBL,
            put(UBL, b"<cac:TaxSubtotal> </cac:TaxSubtotal>", before=b"<cac:TaxSubtotal>"),
            id="empty-vat-breakdown-ubl",
        ),
        # REQ-003-D106
        pytest.param(
            CII,
            refs(
                b"<ram:AdditionalReferencedDocument><ram:TypeCode>916</ram:TypeCode>"
                b"</ram:AdditionalReferencedDocument>"
            ),
            id="empty-supporting-document-cii",
        ),
        # REQ-003-D106
        pytest.param(
            UBL,
            head(
                b"<cac:AdditionalDocumentReference><cbc:DocumentTypeCode>916"
                b"</cbc:DocumentTypeCode></cac:AdditionalDocumentReference>"
            ),
            id="empty-supporting-document-ubl",
        ),
        # REQ-003-D144
        pytest.param(
            CII,
            put(
                CII,
                OTHER_LINE_DOCUMENT,
                after=b"</ram:SpecifiedTradeSettlementLineMonetarySummation>",
            ),
            id="lines-other-document-cii",
        ),
        # REQ-003-D144
        pytest.param(
            UBL,
            put(
                UBL,
                b"<cac:DocumentReference><cbc:DocumentTypeCode>916</cbc:DocumentTypeCode>"
                b"<cbc:DocumentDescription>n</cbc:DocumentDescription><cac:Attachment>"
                b'<cbc:EmbeddedDocumentBinaryObject mimeCode="text/csv" filename="a.csv">QUI='
                b"</cbc:EmbeddedDocumentBinaryObject><cac:ExternalReference><cbc:URI>u</cbc:URI></cac:ExternalReference>"
                b"</cac:Attachment></cac:DocumentReference>",
                before=b"<cac:Item>",
            ),
            id="lines-other-document-ubl",
        ),
        # REQ-003-D161
        pytest.param(
            UBL,
            head(
                b"<cac:OrderReference><cbc:IssueDate>2026-01-01</cbc:IssueDate></cac:OrderReference>"
            ),
            id="order-date-ubl",
        ),
    ],
)
def test_what_reads_as_if_it_werent_there(base: bytes, data: bytes) -> None:
    assert data != base
    assert read_invoice(data) == read_invoice(base)


def field(get: Callable[[Invoice], object]) -> Callable[[Invoice], object]:
    """`get` as it is, with its types for the type checker."""
    return get


def buyer_ids(invoice: Invoice) -> object:
    assert invoice.buyer is not None
    return invoice.buyer.identifiers


def payee_id(invoice: Invoice) -> object:
    assert invoice.payee is not None
    return invoice.payee.identifier


def location(invoice: Invoice) -> object:
    assert invoice.delivery is not None
    return invoice.delivery.location


def cii_reference(name: str, value: str, type_code: str = "") -> bytes:
    code = f"<ram:TypeCode>{type_code}</ram:TypeCode>" if type_code else ""
    return (
        f"<ram:{name}><ram:IssuerAssignedID>{value}</ram:IssuerAssignedID>{code}</ram:{name}>"
    ).encode()


def cii_other(terms: bytes, code: bytes = b"<ram:TypeCode>1</ram:TypeCode>") -> bytes:
    return refs(
        b"<ram:AdditionalReferencedDocument>"
        + code
        + terms
        + b"</ram:AdditionalReferencedDocument>"
    )


def ubl_id(name: str, value: str, element: str = "cbc:ID") -> bytes:
    return f"<cac:{name}><{element}>{value}</{element}></cac:{name}>".encode()


def project(document: bytes, identifier: bytes = b"<cbc:ID>P-1</cbc:ID>") -> bytes:
    """CEN's credit note whose project reference (BT-11) also holds `document`."""
    return head(
        b"<cac:AdditionalDocumentReference>",
        identifier,
        b"<cbc:DocumentTypeCode>50</cbc:DocumentTypeCode><cac:Attachment>",
        document,
        b"</cac:Attachment></cac:AdditionalDocumentReference>",
        data=CREDIT_NOTE,
    )


LOCATION = b"<cac:ExternalReference><cbc:URI>u</cbc:URI></cac:ExternalReference>"
FILE = (
    b'<cbc:EmbeddedDocumentBinaryObject mimeCode="text/csv" filename="a.csv">QUI='
    b"</cbc:EmbeddedDocumentBinaryObject>"
)


def of_project(invoice: Invoice) -> object:
    return invoice.project_reference, len(invoice.supporting_documents)


def cii_means(*held: bytes) -> bytes:
    """01.01a with a further payment means of the code 58 for each of `held`."""
    return put(
        CII,
        b"".join(
            b"<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>58</ram:TypeCode>"
            + value
            + b"</ram:SpecifiedTradeSettlementPaymentMeans>"
            for value in held
        ),
        after=b"</ram:SpecifiedTradeSettlementPaymentMeans>",
    )


def ubl_means(*held: bytes) -> bytes:
    return put(
        UBL,
        b"".join(
            b"<cac:PaymentMeans><cbc:PaymentMeansCode>58</cbc:PaymentMeansCode>"
            + value
            + b"</cac:PaymentMeans>"
            for value in held
        ),
        after=b"</cac:PaymentMeans>",
    )


def each(template: bytes, *values: bytes) -> tuple[bytes, ...]:
    return tuple(template % value for value in values)


CII_CARD = (
    b"<ram:ApplicableTradeSettlementFinancialCard><ram:ID>%s</ram:ID>"
    b"</ram:ApplicableTradeSettlementFinancialCard>"
)
UBL_CARD = (
    b"<cac:CardAccount><cbc:PrimaryAccountNumberID>%s</cbc:PrimaryAccountNumberID>"
    b"</cac:CardAccount>"
)
MANDATE = b"<cac:PaymentMandate><cbc:ID>%s</cbc:ID></cac:PaymentMandate>"
DEBITED = (
    b"<ram:PayerPartyDebtorFinancialAccount><ram:IBANID>%s</ram:IBANID>"
    b"</ram:PayerPartyDebtorFinancialAccount>"
)


def card(invoice: Invoice) -> object:
    assert invoice.payment_instructions is not None
    assert invoice.payment_instructions.card is not None
    return invoice.payment_instructions.card.account_number


def debit(field: str) -> Callable[[Invoice], object]:
    def get(invoice: Invoice) -> object:
        assert invoice.payment_instructions is not None
        return getattr(invoice.payment_instructions.direct_debit, field)

    return get


def cii_allowance(tax: bytes = b"", indicator: bytes | None = b"false") -> bytes:
    flag = (
        b""
        if indicator is None
        else b"<ram:ChargeIndicator><udt:Indicator>%s</udt:Indicator></ram:ChargeIndicator>"
        % indicator
    )
    return settled(
        b"<ram:SpecifiedTradeAllowanceCharge>",
        flag,
        b"<ram:ActualAmount>1.00</ram:ActualAmount>",
        tax,
        b"</ram:SpecifiedTradeAllowanceCharge>",
    )


def ubl_indicator(indicator: bytes | None) -> bytes:
    if indicator is None:
        return b""
    return b"<cbc:ChargeIndicator>%s</cbc:ChargeIndicator>" % indicator


def ubl_allowance(tax: bytes = b"", indicator: bytes | None = b"false") -> bytes:
    flag = ubl_indicator(indicator)
    return put(
        UBL,
        b"<cac:AllowanceCharge>"
        + flag
        + b'<cbc:Amount currencyID="EUR">1.00</cbc:Amount>'
        + tax
        + b"</cac:AllowanceCharge>",
        before=b"<cac:TaxTotal>",
    )


CII_RATE = (
    b"<ram:CategoryCode>S</ram:CategoryCode>"
    b"<ram:RateApplicablePercent>7</ram:RateApplicablePercent>"
)
UBL_RATE = b"<cbc:ID>S</cbc:ID><cbc:Percent>7</cbc:Percent>"
ALLOWANCE = (AllowanceCharge(amount=Decimal("1.00"), vat_category_code="S", vat_rate=Decimal(7)),)


def allowances(invoice: Invoice) -> object:
    return invoice.allowances


def ubl_price_allowance(indicator: bytes | None, amount: bytes) -> bytes:
    flag = ubl_indicator(indicator)
    return (
        b"<cac:AllowanceCharge>"
        + flag
        + b'<cbc:Amount currencyID="EUR">'
        + amount
        + b"</cbc:Amount></cac:AllowanceCharge>"
    )


def cii_attribute(names: bytes) -> bytes:
    return (
        b"<ram:ApplicableProductCharacteristic>"
        + names
        + b"<ram:Value>Rot</ram:Value></ram:ApplicableProductCharacteristic>"
    )


def attributes(invoice: Invoice) -> object:
    return [(attribute.name, attribute.value) for attribute in invoice.lines[0].item_attributes]


def charges(*taxes: bytes) -> bytes:
    """An EXTENDED copy of 01.01a with a logistics service charge of these taxes."""
    return settled(
        b"<ram:SpecifiedLogisticsServiceCharge><ram:Description>Fracht</ram:Description>"
        b"<ram:AppliedAmount>5.00</ram:AppliedAmount>",
        *taxes,
        b"</ram:SpecifiedLogisticsServiceCharge>",
        data=EXTENDED,
    )


def logistics_tax(kind: bytes, rate: bytes) -> bytes:
    return (
        b"<ram:AppliedTradeTax><ram:TypeCode>%s</ram:TypeCode><ram:CategoryCode>S"
        b"</ram:CategoryCode><ram:RateApplicablePercent>%s</ram:RateApplicablePercent>"
        b"</ram:AppliedTradeTax>" % (kind, rate)
    )


def logistics(invoice: Invoice) -> object:
    return [(charge.amount, charge.vat_rate) for charge in invoice.logistics_charges]


def terms(held: bytes) -> bytes:
    """01.01a whose payment term holds `held` alone."""
    return CII.replace(b"<ram:Description>Zahlbar sofort ohne Abzug.</ram:Description>", held)


def schedule(invoice: Invoice) -> object:
    return invoice.payment_schedule


SECOND_REFERENCES_CII = tuple(
    document
    for value in ("1", "2")
    for document in (
        cii_reference("SellerOrderReferencedDocument", value),
        cii_reference("BuyerOrderReferencedDocument", value),
        cii_reference("AdditionalReferencedDocument", value, "50"),
        b"<ram:SpecifiedProcuringProject><ram:ID>%s</ram:ID></ram:SpecifiedProcuringProject>"
        % value.encode(),
    )
)


def references(invoice: Invoice) -> object:
    return (
        invoice.project_reference,
        invoice.purchase_order_reference,
        invoice.sales_order_reference,
        invoice.receiving_advice_reference,
        invoice.despatch_advice_reference,
        invoice.tender_or_lot_reference,
        invoice.buyer_accounting_reference,
    )


def twice_cii() -> bytes:
    data = refs(*SECOND_REFERENCES_CII)
    delivery = b"".join(
        cii_reference(name, value)
        for value in ("1", "2")
        for name in ("DespatchAdviceReferencedDocument", "ReceivingAdviceReferencedDocument")
    )
    data = data.replace(
        b"<ram:ApplicableHeaderTradeDelivery/>",
        b"<ram:ApplicableHeaderTradeDelivery>" + delivery + b"</ram:ApplicableHeaderTradeDelivery>",
    )
    accounts = b"".join(
        b"<ram:ReceivableSpecifiedTradeAccountingAccount><ram:ID>%s</ram:ID>"
        b"</ram:ReceivableSpecifiedTradeAccountingAccount>" % value
        for value in (b"1", b"2")
    )
    return put(data, accounts, after=b"</ram:SpecifiedTradeSettlementHeaderMonetarySummation>")


def twice_ubl() -> bytes:
    return head(
        *(
            element
            for value in ("1", "2")
            for element in (
                f"<cbc:AccountingCost>{value}</cbc:AccountingCost>".encode(),
                f"<cac:OrderReference><cbc:ID>{value}</cbc:ID><cbc:SalesOrderID>{value}"
                "</cbc:SalesOrderID></cac:OrderReference>".encode(),
                ubl_id("DespatchDocumentReference", value),
                ubl_id("ReceiptDocumentReference", value),
                ubl_id("OriginatorDocumentReference", value),
                ubl_id("ProjectReference", value),
            )
        )
    )


def line_terms(invoice: Invoice) -> object:
    line = invoice.lines[0]
    return line.purchase_order_line_reference, line.buyer_accounting_reference


def delivered_to(locations: bytes) -> bytes:
    return CII.replace(
        b"<ram:ApplicableHeaderTradeDelivery/>",
        b"<ram:ApplicableHeaderTradeDelivery><ram:ShipToTradeParty>"
        + locations
        + b"</ram:ShipToTradeParty></ram:ApplicableHeaderTradeDelivery>",
    )


GLN = Identifier(value="4000001000005", scheme="0088")
EMPTY_THEN_GST = (
    b'<cac:TaxSubtotal><cbc:TaxableAmount currencyID="EUR">1</cbc:TaxableAmount>'
    b"<cac:TaxCategory/><cac:TaxCategory><cbc:ID>S</cbc:ID>"
    + SCHEME % b"GST"
    + b"</cac:TaxCategory><cac:TaxCategory><cbc:ID>S</cbc:ID>"
    + SCHEME % b"VAT"
    + b"</cac:TaxCategory></cac:TaxSubtotal>"
)


@pytest.mark.parametrize(
    ("data", "get", "expected", "drops"),
    [
        # REQ-003-D052
        pytest.param(
            head(
                b"<cbc:TaxPointDate>2016-04-01</cbc:TaxPointDate>",
                ubl_id("InvoicePeriod", "35", "cbc:DescriptionCode"),
            ),
            field(lambda invoice: (invoice.vat_point_date, invoice.vat_point_date_code)),
            (date(2016, 4, 1), "35"),
            [],
            id="bt-7-beside-bt-8-ubl",
        ),
        # REQ-003-D075
        pytest.param(
            put(CII, b"<ram:ID>B2</ram:ID>", after=b"<ram:ID>[Buyer identifier]</ram:ID>"),
            buyer_ids,
            (Identifier(value="[Buyer identifier]"),),
            ["BT-46"],
            id="second-buyer-identifier-without-scheme-cii",
        ),
        # REQ-003-D075
        pytest.param(
            put(
                UBL,
                b"</cac:PartyIdentification><cac:PartyIdentification><cbc:ID>B2</cbc:ID>",
                after=b"[Buyer identifier]</cbc:ID>",
            ),
            buyer_ids,
            (Identifier(value="[Buyer identifier]"),),
            ["BT-46"],
            id="second-buyer-identifier-without-scheme-ubl",
        ),
        # REQ-003-D077
        pytest.param(
            settled(
                b"<ram:PayeeTradeParty><ram:ID>P</ram:ID>"
                b'<ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID></ram:PayeeTradeParty>'
            ),
            payee_id,
            GLN,
            ["BT-60"],
            id="payee-identifier-with-a-scheme-first-cii",
        ),
        # REQ-003-D077
        pytest.param(
            put(
                UBL,
                b"<cac:PayeeParty><cac:PartyIdentification><cbc:ID>P</cbc:ID>"
                b'</cac:PartyIdentification><cac:PartyIdentification><cbc:ID schemeID="0088">'
                b"4000001000005</cbc:ID></cac:PartyIdentification></cac:PayeeParty>",
                before=b"<cac:PaymentMeans>",
            ),
            payee_id,
            GLN,
            ["BT-60"],
            id="payee-identifier-with-a-scheme-first-ubl",
        ),
        # REQ-003-D104
        *(
            pytest.param(
                cii_other(term, code),
                field(lambda invoice: invoice.supporting_documents),
                (),
                ["BG-24"],
                id=f"cii-document-{name}-{which}",
            )
            for which, code in (("other-code", b"<ram:TypeCode>1</ram:TypeCode>"), ("no-code", b""))
            for name, term in (
                ("description", b"<ram:Name>n</ram:Name>"),
                ("location", b"<ram:URIID>u</ram:URIID>"),
            )
        ),
        # REQ-003-D105
        pytest.param(
            project(LOCATION), of_project, ("P-1", 0), ["BT-124"], id="project-document-location"
        ),
        # REQ-003-D105
        pytest.param(project(FILE), of_project, ("P-1", 0), ["BT-125"], id="project-document-file"),
        # REQ-003-D105
        pytest.param(
            project(LOCATION, b""),
            of_project,
            (None, 0),
            ["BT-124"],
            id="project-document-without-identifier",
        ),
        # REQ-003-D089
        *(
            pytest.param(
                refs(*held),
                field(lambda invoice: invoice.supporting_documents),
                (),
                drops,
                id=f"reference-document-location-{name}",
            )
            for name, held, drops in (
                (
                    "bt-17",
                    (
                        b"<ram:AdditionalReferencedDocument><ram:URIID>u</ram:URIID>"
                        b"<ram:TypeCode>50</ram:TypeCode></ram:AdditionalReferencedDocument>",
                    ),
                    ["BT-124"],
                ),
                (
                    "bt-18",
                    (
                        b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>O-18"
                        b"</ram:IssuerAssignedID><ram:URIID>u</ram:URIID><ram:TypeCode>130"
                        b"</ram:TypeCode></ram:AdditionalReferencedDocument>",
                    ),
                    ["BT-124"],
                ),
            )
        ),
        # REQ-003-D102
        pytest.param(
            twice_cii(),
            references,
            ("1",) * 7,
            ["BT-14", "BT-13", "BT-17", "BT-11", "BT-16", "BT-15", "BT-19"],
            id="references-given-twice-cii",
        ),
        # REQ-003-D102
        pytest.param(
            twice_ubl(),
            references,
            ("1",) * 7,
            ["BT-19", "BT-13", "BT-14", "BT-16", "BT-15", "BT-17", "BT-11"],
            id="references-given-twice-ubl",
        ),
        # REQ-003-D103
        pytest.param(
            head(
                b"<cac:OrderReference><cbc:ID>NA</cbc:ID><cbc:SalesOrderID>SO</cbc:SalesOrderID>"
                b"</cac:OrderReference>"
            ),
            field(
                lambda invoice: (invoice.purchase_order_reference, invoice.sales_order_reference)
            ),
            ("NA", "SO"),
            [],
            id="order-reference-na",
        ),
        # REQ-003-D107
        pytest.param(
            delivered_to(
                b'<ram:ID>L</ram:ID><ram:GlobalID schemeID="0088">4000001000005</ram:GlobalID>'
            ),
            location,
            GLN,
            ["BT-71"],
            id="delivery-location-with-a-scheme-first",
        ),
        # REQ-003-D118
        pytest.param(
            cii_means(*each(CII_CARD, b"1111", b"2222")),
            card,
            "1111",
            ["BG-18"],
            id="second-card-cii",
        ),
        # REQ-003-D118
        pytest.param(
            ubl_means(*each(UBL_CARD, b"1111", b"2222")),
            card,
            "1111",
            ["BG-18"],
            id="second-card-ubl",
        ),
        # REQ-003-D118
        pytest.param(
            ubl_means(*each(MANDATE, b"M1", b"M2")),
            debit("mandate_reference"),
            "M1",
            ["BG-19"],
            id="second-mandate-ubl",
        ),
        # REQ-003-D118
        pytest.param(
            cii_means(*each(DEBITED, b"DE1", b"DE2")),
            debit("debited_account_id"),
            "DE1",
            ["BT-91"],
            id="second-debited-account-cii",
        ),
        # REQ-003-D054
        *(
            pytest.param(data, allowances, (), ["BG-20/BG-21"], id=f"no-charge-indicator-{syntax}")
            for syntax, data in (
                ("cii", cii_allowance(indicator=None)),
                ("ubl", ubl_allowance(indicator=None)),
            )
        ),
        # REQ-003-D026, REQ-003-D055
        *(
            pytest.param(data, allowances, ALLOWANCE, [], id=f"allowances-vat-category-{name}")
            for name, data in (
                (
                    "after-an-empty-one-cii",
                    cii_allowance(
                        b"<ram:CategoryTradeTax/><ram:CategoryTradeTax>"
                        + VAT
                        + CII_RATE
                        + b"</ram:CategoryTradeTax>"
                    ),
                ),
                (
                    "after-an-empty-one-ubl",
                    ubl_allowance(
                        b"<cac:TaxCategory/><cac:TaxCategory>"
                        + UBL_RATE
                        + SCHEME % b"VAT"
                        + b"</cac:TaxCategory>"
                    ),
                ),
                (
                    "without-type-code",
                    cii_allowance(
                        b"<ram:CategoryTradeTax>" + CII_RATE + b"</ram:CategoryTradeTax>"
                    ),
                ),
                (
                    "without-tax-scheme",
                    ubl_allowance(b"<cac:TaxCategory>" + UBL_RATE + b"</cac:TaxCategory>"),
                ),
            )
        ),
        # REQ-003-D143
        pytest.param(
            put(
                put(
                    CII,
                    b"<ram:LineID>2</ram:LineID>",
                    after=b"<ram:LineID>6171175.1</ram:LineID>",
                ),
                b"<ram:ReceivableSpecifiedTradeAccountingAccount><ram:ID>1</ram:ID>"
                b"</ram:ReceivableSpecifiedTradeAccountingAccount>"
                b"<ram:ReceivableSpecifiedTradeAccountingAccount><ram:ID>2</ram:ID>"
                b"</ram:ReceivableSpecifiedTradeAccountingAccount>",
                after=b"</ram:SpecifiedTradeSettlementLineMonetarySummation>",
            ),
            line_terms,
            ("6171175.1", "1"),
            ["BT-132", "BT-133"],
            id="line-references-given-twice-cii",
        ),
        # REQ-003-D143
        pytest.param(
            put(
                UBL,
                ubl_id("OrderLineReference", "2", "cbc:LineID")
                + b"<cbc:AccountingCost>1</cbc:AccountingCost>"
                b"<cbc:AccountingCost>2</cbc:AccountingCost>",
                after=b"</cac:OrderLineReference>",
            ),
            line_terms,
            ("6171175.1", "1"),
            ["BT-132", "BT-133"],
            id="line-references-given-twice-ubl",
        ),
        # REQ-003-D145
        pytest.param(
            put(
                CII,
                b"<ram:BillingSpecifiedPeriod><ram:StartDateTime>"
                b'<udt:DateTimeString format="102">20200101</udt:DateTimeString>'
                b"</ram:StartDateTime></ram:BillingSpecifiedPeriod>",
                after=b"</ram:BillingSpecifiedPeriod>",
            ),
            field(lambda invoice: invoice.lines[0].period),
            read_invoice(CII).invoice.lines[0].period,
            ["BG-26"],
            id="second-line-period-cii",
        ),
        # REQ-003-D137
        pytest.param(
            put(
                UBL,
                ubl_price_allowance(b"", b"4.00")
                + ubl_price_allowance(None, b"1.00")
                + ubl_price_allowance(b"false", b"2.00"),
                after=b'<cbc:PriceAmount currencyID="EUR">288.79</cbc:PriceAmount>',
            ),
            field(lambda invoice: invoice.lines[0].price_discount),
            Decimal("1.00"),
            ["BT-147", "BT-147"],
            id="price-allowance-with-an-empty-and-without-an-indicator-ubl",
        ),
        # REQ-003-D133
        pytest.param(
            put(
                CII,
                cii_attribute(
                    b"<ram:Description>Farbe</ram:Description>"
                    b"<ram:Description>Ton</ram:Description>"
                ),
                after=b"<ram:Description>Zeitschrift Inland</ram:Description>",
            ),
            attributes,
            [("Farbe", "Rot")],
            ["BT-160"],
            id="attributes-second-name-cii",
        ),
        # REQ-003-D133
        pytest.param(
            put(
                UBL,
                b"<cac:AdditionalItemProperty><cbc:Name>Farbe</cbc:Name><cbc:Name>Ton</cbc:Name>"
                b"<cbc:Value>Rot</cbc:Value></cac:AdditionalItemProperty>",
                before=b"</cac:Item>",
            ),
            attributes,
            [("Farbe", "Rot")],
            ["BT-160"],
            id="attributes-second-name-ubl",
        ),
        # REQ-003-D028
        pytest.param(
            put(UBL, EMPTY_THEN_GST, before=b"<cac:TaxSubtotal>"),
            field(lambda invoice: invoice.vat_breakdown),
            read_invoice(UBL).invoice.vat_breakdown,
            ["BG-23", "BG-23"],
            id="subtotals-first-tax-category-with-a-value",
        ),
        # REQ-003-D027
        pytest.param(
            put(
                CII,
                b"<ram:ApplicableTradeTax><ram:TypeCode/><ram:TypeCode>AAA</ram:TypeCode>"
                b"<ram:CategoryCode>Z</ram:CategoryCode></ram:ApplicableTradeTax>",
                before=b"<ram:ApplicableTradeTax>",
            ),
            field(lambda invoice: invoice.lines[0].vat_category_code),
            "S",
            ["BG-30"],
            id="type-code-after-an-empty-one",
        ),
        # REQ-003-D157
        pytest.param(
            charges(logistics_tax(b"VAT", b"19"), logistics_tax(b"VAT", b"7")),
            logistics,
            [(Decimal("5.00"), Decimal(19))],
            ["BT-X-273-00"],
            id="logistics-charges-second-tax",
        ),
        # REQ-003-D151
        pytest.param(
            charges(logistics_tax(b"AAA", b"19")),
            logistics,
            [(Decimal("5.00"), None)],
            ["BT-X-273-00"],
            id="logistics-charges-other-tax-alone",
        ),
        # REQ-003-D161
        pytest.param(
            put(
                UBL,
                b"<cac:PaymentTerms><cbc:Note>Rate 2</cbc:Note></cac:PaymentTerms>",
                after=b"</cac:PaymentTerms>",
            ),
            schedule,
            (),
            ["BT-20"],
            id="no-schedule-ubl",
        ),
        # REQ-003-D159
        pytest.param(
            terms(b"<ram:PartialPaymentAmount>10.00</ram:PartialPaymentAmount>"),
            schedule,
            (PaymentTerm(partial_amount=Decimal("10.00")),),
            [],
            id="schedule-of-a-partial-amount",
        ),
        # REQ-003-D159
        pytest.param(
            terms(
                b"<ram:ApplicableTradePaymentDiscountTerms><ram:CalculationPercent>2"
                b"</ram:CalculationPercent></ram:ApplicableTradePaymentDiscountTerms>"
            ),
            schedule,
            (PaymentTerm(discount=PaymentDiscount(percent=Decimal(2))),),
            [],
            id="schedule-of-a-discount",
        ),
    ],
)
def test_which_value_is_read_and_which_left_out(
    data: bytes, get: Callable[[Invoice], object], expected: object, drops: list[str]
) -> None:
    assert get(read_invoice(data).invoice) == expected
    assert sorted(dropped(data)) == sorted(drops)
    assert {finding.rule for finding in read_invoice(data).findings} <= {"HAFL-DROPPED"}
