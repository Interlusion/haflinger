"""CII into the model and the model into CII, by the elements EN 16931-3-3 assigns
(REQ-003-PRS-F002, REQ-004-PRS-F003)."""

import base64
import re
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from typing import cast
from xml.etree.ElementTree import Element, SubElement, tostring

from haflinger._allowances import (
    ALLOWANCE,
    CHARGE,
    LINE_ALLOWANCE,
    LINE_CHARGE,
    AllowanceChargeTerms,
    allowances_and_charges,
    price_allowance,
)
from haflinger._attachments import attachment
from haflinger._errors import InvoiceWriteError
from haflinger._items import attributes, classifications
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
    TaxRepresentative,
    Totals,
    VatBreakdown,
)
from haflinger._parties import (
    BUYER,
    DELIVER_TO,
    LOCATION,
    PAYEE_IDENTIFIER,
    SELLER,
    TAX_REPRESENTATIVE_ADDRESS,
    Address,
    AddressTerms,
    PartyTerms,
    contact,
    identifier,
    identifiers,
    one_identifier,
)
from haflinger._payments import payment_means
from haflinger._periods import INVOICING_PERIOD, LINE_PERIOD, PeriodTerms
from haflinger._xml import (
    XML_WHITESPACE,
    Node,
    by_code,
    choose_vat_totals,
    first_group,
    first_of,
    first_reference,
    identifier_only,
    none_if_empty,
    of_code,
    one_value,
    quoted,
    vat_only,
)

NAMESPACE = "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
NAMESPACES = {
    "rsm": NAMESPACE,
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
    "qdt": "urn:un:unece:uncefact:data:standard:QualifiedDataType:100",
}
ROOT = "CrossIndustryInvoice"
TAG = f"{{{NAMESPACE}}}{ROOT}"

_DATE_102 = re.compile(r"([0-9]{4})([0-9]{2})([0-9]{2})")

_CONTEXT = "rsm:ExchangedDocumentContext"
_DOCUMENT = "rsm:ExchangedDocument"
_TRANSACTION = "rsm:SupplyChainTradeTransaction"
_AGREEMENT = f"{_TRANSACTION}/ram:ApplicableHeaderTradeAgreement"
_ISSUE_DATE = "ram:FormattedIssueDateTime/qdt:DateTimeString"
_SETTLEMENT = f"{_TRANSACTION}/ram:ApplicableHeaderTradeSettlement"
# A line's prices (BG-29), within its ram:SpecifiedLineTradeAgreement.
_GROSS_PRICE = "ram:GrossPriceProductTradePrice"
_NET_PRICE = "ram:NetPriceProductTradePrice"
_DELIVERY = f"{_TRANSACTION}/ram:ApplicableHeaderTradeDelivery"


SPECIFICATION = f"{_CONTEXT}/ram:GuidelineSpecifiedDocumentContextParameter/ram:ID"  # BT-24


def specification(root: Node) -> Node | None:
    """BT-24's element."""
    return root.first(SPECIFICATION, "BT-24")


def read(root: Node, specification_id: str | None) -> Invoice:
    currency_code = root.text(f"{_SETTLEMENT}/ram:InvoiceCurrencyCode", "BT-5")
    tax_currency_code = root.text(f"{_SETTLEMENT}/ram:TaxCurrencyCode", "BT-6")
    allowances, charges = allowances_and_charges(
        root.findall(f"{_SETTLEMENT}/ram:SpecifiedTradeAllowanceCharge"),
        "ram:ChargeIndicator/udt:Indicator",
        _allowance_charge,
    )
    # BT-17 and BT-18 are additional documents of the type codes 50 and 130; the others are
    # supporting documents (BG-24) or left out as such.
    documents = by_code(
        root.findall(f"{_AGREEMENT}/ram:AdditionalReferencedDocument"),
        "ram:TypeCode",
        "BG-24, BT-17, BT-18 (ram:TypeCode)",
    )
    tenders, invoiced_objects = documents.pop("50", []), documents.pop("130", [])
    identifier_only(tenders, _SUPPORTING_ONLY, "BT-17's additional document (type code 50)")
    identifier_only(
        invoiced_objects, _SUPPORTING_ONLY, "BT-18's additional document (type code 130)"
    )
    tender = first_reference(tenders, "ram:IssuerAssignedID", "BT-17")
    invoiced = first_reference(
        invoiced_objects, "ram:IssuerAssignedID", "BT-18", "ram:ReferenceTypeCode"
    )
    taxes = _vat_taxes(root, f"{_SETTLEMENT}/ram:ApplicableTradeTax", "BG-23")
    extended = specification_id in FACTUR_X_EXTENDED
    schedule_nodes = _schedule_terms(root)
    schedule = tuple(_payment_term(node) for node in schedule_nodes)
    return Invoice(
        syntax="cii",
        number=root.text(f"{_DOCUMENT}/ram:ID", "BT-1"),
        issue_date=_date(root, f"{_DOCUMENT}/ram:IssueDateTime/udt:DateTimeString", "BT-2"),
        type_code=root.text(f"{_DOCUMENT}/ram:TypeCode", "BT-3"),
        currency_code=currency_code,
        tax_currency_code=tax_currency_code,
        vat_point_date=_tax_point_date(taxes),
        vat_point_date_code=_tax_point_code(taxes),
        due_date=_due_date(root, schedule_nodes, schedule),
        buyer_reference=root.text(f"{_AGREEMENT}/ram:BuyerReference", "BT-10"),
        project_reference=root.text(f"{_AGREEMENT}/ram:SpecifiedProcuringProject/ram:ID", "BT-11"),
        contract_reference=_reference(
            root, f"{_AGREEMENT}/ram:ContractReferencedDocument", "BT-12"
        ),
        purchase_order_reference=_reference(
            root, f"{_AGREEMENT}/ram:BuyerOrderReferencedDocument", "BT-13"
        ),
        purchase_order_date=_order_date(
            root, f"{_AGREEMENT}/ram:BuyerOrderReferencedDocument", "BT-X-147"
        ),
        sales_order_reference=_reference(
            root, f"{_AGREEMENT}/ram:SellerOrderReferencedDocument", "BT-14"
        ),
        sales_order_date=_order_date(
            root, f"{_AGREEMENT}/ram:SellerOrderReferencedDocument", "BT-X-146"
        ),
        receiving_advice_reference=_reference(
            root, f"{_DELIVERY}/ram:ReceivingAdviceReferencedDocument", "BT-15"
        ),
        despatch_advice_reference=_reference(
            root, f"{_DELIVERY}/ram:DespatchAdviceReferencedDocument", "BT-16"
        ),
        tender_or_lot_reference=_text(tender, "ram:IssuerAssignedID", "BT-17"),
        invoiced_object_id=_object_identifier(invoiced, "BT-18"),
        buyer_accounting_reference=root.text(
            f"{_SETTLEMENT}/ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID", "BT-19"
        ),
        payment_terms=_payment_terms(root, schedule_nodes, schedule),
        payment_schedule=schedule,
        business_process=root.text(
            f"{_CONTEXT}/ram:BusinessProcessSpecifiedDocumentContextParameter/ram:ID", "BT-23"
        ),
        specification_id=specification_id,
        notes=tuple(
            note
            for node in root.findall(f"{_DOCUMENT}/ram:IncludedNote")
            if (note := _note(node)) is not None
        ),
        preceding_invoices=tuple(
            reference
            for node in root.findall(f"{_SETTLEMENT}/ram:InvoiceReferencedDocument")
            if (reference := _preceding_invoice_of(node)) is not None
        ),
        seller=_party(root.group(f"{_AGREEMENT}/ram:SellerTradeParty", "BG-4"), SELLER),
        buyer=_party(root.group(f"{_AGREEMENT}/ram:BuyerTradeParty", "BG-7"), BUYER),
        payee=_payee(root.group(f"{_SETTLEMENT}/ram:PayeeTradeParty", "BG-10")),
        tax_representative=_tax_representative(
            root.group(f"{_AGREEMENT}/ram:SellerTaxRepresentativeTradeParty", "BG-11")
        ),
        delivery=_delivery(root),
        invoicing_period=_period(
            root, f"{_SETTLEMENT}/ram:BillingSpecifiedPeriod", INVOICING_PERIOD
        ),
        payment_instructions=_payment_instructions(root),
        allowances=allowances,
        charges=charges,
        logistics_charges=_logistics_charges(root) if extended else (),
        totals=_totals(
            root.group(
                f"{_SETTLEMENT}/ram:SpecifiedTradeSettlementHeaderMonetarySummation", "BG-22"
            ),
            currency_code,
            tax_currency_code,
        ),
        supporting_documents=_supporting_documents(documents),
        vat_breakdown=tuple(_vat_breakdown(node) for node in taxes),
        lines=tuple(
            _line(node)
            for node in root.findall(f"{_TRANSACTION}/ram:IncludedSupplyChainTradeLineItem")
            if node.holds_value() and _counted(node, extended)
        ),
    )


# REQ-002-PRS-F003: the BT-24 that name Factur-X EXTENDED, whose rules `_validation` runs.
FACTUR_X_EXTENDED = (
    "urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended",
    "urn:cen.eu:en16931:2017#conformant#urn:zugferd.de:2p0:extended",
    "urn:cen.eu:en16931:2017:compliant:factur-x.eu:1p0:extended",
)


def _counted(line: Node, extended: bool) -> bool:
    """Whether the totals count the line. FeRD's EXTENDED rules count a line without a subtype
    (Factur-X's BT-X-8) or of the subtype `DETAIL`, compared as written (`BR-FXEXT-CO-13`);
    another, a group's or an information's, is left out with a finding. Other profiles' rules
    count every line (REQ-003-PRS-F015)."""
    document = "ram:AssociatedDocumentLineDocument"
    subtypes = line.findall(f"{document}/ram:LineStatusReasonCode")
    written = ["".join(subtype.element.itertext()) for subtype in subtypes]
    if not extended or not written or "DETAIL" in written:
        return True
    line_id = line.find(f"{document}/ram:LineID")
    named = (
        "" if line_id is None or line_id.content is None else f" (BT-126 {quoted(line_id.content)})"
    )
    line.drop(
        f"BG-25{named} of the subtype {quoted(written[0])}, which Factur-X EXTENDED doesn't "
        "count in the totals, is left out",
        "BG-25",
    )
    return False


def _logistics_charges(root: Node) -> tuple[LogisticsCharge, ...]:
    """Factur-X EXTENDED's logistics service charges (BG-X-42), which its totals and VAT
    breakdown count, each with its VAT category and rate (REQ-003-PRS-F015)."""
    charges: list[LogisticsCharge] = []
    for charge in root.findall(f"{_SETTLEMENT}/ram:SpecifiedLogisticsServiceCharge"):
        if not charge.holds_value():
            continue
        tax = first_group(_vat_taxes(charge, "ram:AppliedTradeTax", "BT-X-273-00"), "BT-X-273-00")
        charges.append(
            LogisticsCharge(
                description=charge.text("ram:Description", "BT-X-271"),
                amount=charge.decimal("ram:AppliedAmount", "BT-X-272"),
                vat_category_code=_text(tax, "ram:CategoryCode", "BT-X-273"),
                vat_rate=None
                if tax is None
                else tax.decimal("ram:RateApplicablePercent", "BT-X-274"),
            )
        )
    return tuple(charges)


# The elements of a payment term the payment schedule reads (REQ-003-PRS-F015).
_DUE_DATE = "ram:DueDateDateTime/udt:DateTimeString"
_SCHEDULED = (
    "ram:Description",
    _DUE_DATE,
    "ram:PartialPaymentAmount",
    "ram:ApplicableTradePaymentDiscountTerms",
)


def _schedule_terms(root: Node) -> list[Node]:
    """The payment terms holding a value of the schedule, where there is more than one or one
    holds a partial amount or discount terms, Factur-X EXTENDED's (REQ-003-PRS-F015); else none,
    and BT-9 and BT-20 are read as EN 16931 binds them."""
    terms = [
        node
        for node in root.findall(f"{_SETTLEMENT}/ram:SpecifiedTradePaymentTerms")
        if node.holds_value(*_SCHEDULED)
    ]
    if len(terms) < 2 and not any(node.holds_value(*_SCHEDULED[2:]) for node in terms):
        return []
    return terms


def _due_date(root: Node, nodes: list[Node], schedule: tuple[PaymentTerm, ...]) -> date | None:
    """BT-9: of a payment schedule, its first term's that holds one (REQ-003-PRS-F015)."""
    if not schedule:
        return _date(root, f"{_SETTLEMENT}/ram:SpecifiedTradePaymentTerms/{_DUE_DATE}", "BT-9")
    first = _first_holding(nodes, _DUE_DATE)
    return None if first is None else schedule[first].due_date


def _payment_terms(root: Node, nodes: list[Node], schedule: tuple[PaymentTerm, ...]) -> str | None:
    """BT-20: of a payment schedule, its first term's that holds one (REQ-003-PRS-F015)."""
    if not schedule:
        return root.text(f"{_SETTLEMENT}/ram:SpecifiedTradePaymentTerms/ram:Description", "BT-20")
    first = _first_holding(nodes, "ram:Description")
    return None if first is None else schedule[first].description


def _first_holding(nodes: list[Node], path: str) -> int | None:
    """BT-9's or BT-20's term in a payment schedule: the first whose element at `path` holds a
    value, also where it was malformed and read as missing."""
    return next((index for index, node in enumerate(nodes) if node.holds_value(path)), None)


def _payment_term(term: Node) -> PaymentTerm:
    discount = term.group("ram:ApplicableTradePaymentDiscountTerms", "BG-X-44")
    period = None if discount is None else discount.first("ram:BasisPeriodMeasure", "BT-X-283")
    return PaymentTerm(
        description=term.text("ram:Description", "BT-20"),
        due_date=_date(term, _DUE_DATE, "BT-9"),
        partial_amount=term.decimal("ram:PartialPaymentAmount", "BT-X-275"),
        discount=None
        if discount is None
        else none_if_empty(
            PaymentDiscount(
                basis_date=_date(discount, "ram:BasisDateTime/udt:DateTimeString", "BT-X-282"),
                basis_period=None if period is None else period.as_decimal("BT-X-283"),
                basis_period_unit=None
                if period is None
                else period.attribute("unitCode", "BT-X-284"),
                basis_amount=discount.decimal("ram:BasisAmount", "BT-X-285"),
                percent=discount.decimal("ram:CalculationPercent", "BT-X-286"),
                amount=discount.decimal("ram:ActualDiscountAmount", "BT-X-287"),
            )
        ),
    )


# The terms of a supporting document an additional document of BT-17 or BT-18 doesn't hold.
_SUPPORTING_ONLY = (
    ("ram:Name", "BT-123"),
    ("ram:URIID", "BT-124"),
    ("ram:AttachmentBinaryObject", "BT-125"),
)


def _supporting_documents(
    documents: dict[str | None, list[Node]],
) -> tuple[SupportingDocument, ...]:
    """BG-24: of the additional documents other than BT-17's and BT-18's, those of the type code
    916, to which EN 16931-3-3 binds the group; one of another type code, or without one, holding
    a term of the group is left out with a finding (REQ-003-PRS-F012)."""
    paths = ("ram:IssuerAssignedID", *(path for path, _ in _SUPPORTING_ONLY))
    return tuple(
        document
        for node in of_code(documents, "916", paths, "BG-24")
        if (
            document := none_if_empty(
                SupportingDocument(
                    reference=node.text("ram:IssuerAssignedID", "BT-122"),
                    description=node.text("ram:Name", "BT-123"),
                    external_location=node.text("ram:URIID", "BT-124"),
                    attachment=attachment(node.first("ram:AttachmentBinaryObject", "BT-125")),
                )
            )
        )
        is not None
    )


# The VAT point date codes (BT-8) of UNTDID 2475, which CII writes, by those of UNTDID 2005 that
# EN 16931 and the model use for the same dates, and back (REQ-001-URS-NF001).
_EN_TAX_POINT_CODES = {"5": "3", "29": "35", "72": "432"}
_CII_TAX_POINT_CODES = {en: cii for cii, en in _EN_TAX_POINT_CODES.items()}


def _tax_point_date(taxes: list[Node]) -> date | None:
    """BT-7: the VAT breakdown's ram:TaxPointDate, which CEN's CII-SR-461 allows in one
    ram:ApplicableTradeTax; a further one is left out with a finding (REQ-003-PRS-F010)."""
    dates = [
        node for tax in taxes for node in tax.holding("BT-7", "ram:TaxPointDate/udt:DateString")
    ]
    return _date_of(first_of(dates, "BT-7"), "BT-7")


def _tax_point_code(taxes: list[Node]) -> str | None:
    """BT-8: the VAT breakdown's ram:DueDateTypeCode, which CEN's CII-SR-462 allows in each
    ram:ApplicableTradeTax with the same code; one with another code is left out with a finding
    (REQ-003-PRS-F010)."""
    codes = [
        (node, node.value)
        for tax in taxes
        for node in tax.holding("BT-8", "ram:DueDateTypeCode")
        if node.value is not None
    ]
    code = one_value(codes, "BT-8")
    return None if code is None else _EN_TAX_POINT_CODES.get(code, code)


def _date(parent: Node, path: str, term: str) -> date | None:
    """A date as `udt:DateTimeString` with `format="102"`."""
    return _date_of(parent.first(path, term), term)


def _date_of(node: Node | None, term: str) -> date | None:
    """The date `node` holds with `format="102"`, a `DateTimeString` or a `DateString`."""
    if node is None or node.value is None:
        return None
    if node.attribute("format") != "102":
        node.malformed(term, 'a date with format="102"', node.value)
        return None
    return node.as_date(term, _DATE_102, "YYYYMMDD")


def _note(node: Node) -> Note | None:
    note = Note(
        subject_code=node.text("ram:SubjectCode", "BT-21"),
        text=node.text("ram:Content", "BT-22"),
    )
    return none_if_empty(note)


def _party(party: Node | None, terms: PartyTerms) -> Party | None:
    if party is None:
        return None
    # The terms of one legal organisation, one address and one contact come from one element
    # each.
    organization = party.group(
        "ram:SpecifiedLegalOrganization",
        f"{terms.legal_registration_id}, {terms.trading_name} (ram:SpecifiedLegalOrganization)",
    )
    address = party.group("ram:PostalTradeAddress", terms.address.group)
    contact_element = party.group("ram:DefinedTradeContact", terms.contact, *_CONTACT)
    if terms.tax_registration is None:
        registrations = _registrations(party, {"VA": terms.vat_id}, ignored="FC")
    else:
        registrations = _registrations(party, {"VA": terms.vat_id, "FC": terms.tax_registration})
    return Party(
        name=party.text("ram:Name", terms.name),
        trading_name=_text(organization, "ram:TradingBusinessName", terms.trading_name),
        identifiers=identifiers(
            _identifier_nodes(party, terms.identifier),
            terms.identifier,
            one=terms.one_identifier,
        ),
        legal_registration_id=_legal_registration(organization, terms.legal_registration_id),
        vat_id=registrations["VA"],
        tax_registration_id=registrations.get("FC"),
        additional_legal_information=None
        if terms.additional_legal_information is None
        else party.text("ram:Description", terms.additional_legal_information),
        electronic_address=identifier(
            party.first("ram:URIUniversalCommunication/ram:URIID", terms.electronic_address),
            terms.electronic_address,
        ),
        **_address(address, terms.address),
        contact=None if contact_element is None else _contact(contact_element, terms),
    )


def _payee(payee: Node | None) -> Payee | None:
    if payee is None:
        return None
    organization = payee.group(
        "ram:SpecifiedLegalOrganization", "BT-61 (ram:SpecifiedLegalOrganization)"
    )
    return none_if_empty(
        Payee(
            name=payee.text("ram:Name", "BT-59"),
            identifier=one_identifier(_identifier_nodes(payee, PAYEE_IDENTIFIER), PAYEE_IDENTIFIER),
            legal_registration_id=_legal_registration(organization, "BT-61"),
        )
    )


def _tax_representative(party: Node | None) -> TaxRepresentative | None:
    if party is None:
        return None
    address = party.group("ram:PostalTradeAddress", TAX_REPRESENTATIVE_ADDRESS.group)
    return none_if_empty(
        TaxRepresentative(
            name=party.text("ram:Name", "BT-62"),
            vat_id=_registrations(party, {"VA": "BT-63"})["VA"],
            **_address(address, TAX_REPRESENTATIVE_ADDRESS),
        )
    )


def _legal_registration(organization: Node | None, term: str) -> Identifier | None:
    """The legal registration identifier (BT-30, BT-47, BT-61) of a ram:SpecifiedLegalOrganization,
    with its scheme."""
    return None if organization is None else identifier(organization.first("ram:ID", term), term)


def _identifier_nodes(party: Node, term: str) -> list[Node]:
    """A party's identifiers: each ram:ID, and each ram:GlobalID with its scheme, without which it
    identifies nothing and is left out with a finding (REQ-003-PRS-F011)."""
    nodes = party.holding(term, "ram:ID")
    for node in party.holding(term, "ram:GlobalID"):
        if node.attribute("schemeID") is None:
            node.drop(
                f"{term} in a ram:GlobalID without schemeID is left out: {node.value!r}", term
            )
        else:
            nodes.append(node)
    return nodes


def _address(address: Node | None, terms: AddressTerms) -> Address:
    return Address(
        address_line_1=_text(address, "ram:LineOne", terms.address_line_1),
        address_line_2=_text(address, "ram:LineTwo", terms.address_line_2),
        address_line_3=_text(address, "ram:LineThree", terms.address_line_3),
        city=_text(address, "ram:CityName", terms.city),
        post_code=_text(address, "ram:PostcodeCode", terms.post_code),
        country_subdivision=_text(address, "ram:CountrySubDivisionName", terms.country_subdivision),
        country_code=_text(address, "ram:CountryID", terms.country_code),
    )


def _preceding_invoice_of(node: Node) -> PrecedingInvoice | None:
    return none_if_empty(
        PrecedingInvoice(
            number=node.text("ram:IssuerAssignedID", "BT-25"),
            issue_date=_date(node, "ram:FormattedIssueDateTime/qdt:DateTimeString", "BT-26"),
        )
    )


def _delivery(root: Node) -> Delivery | None:
    """BG-13 from the deliver to party and the delivery event (REQ-003-PRS-F012)."""
    ship_to = root.group(f"{_DELIVERY}/ram:ShipToTradeParty", "BT-70, BT-71, BG-15")
    address = None if ship_to is None else ship_to.group("ram:PostalTradeAddress", DELIVER_TO.group)
    return none_if_empty(
        Delivery(
            party_name=_text(ship_to, "ram:Name", "BT-70"),
            location=None
            if ship_to is None
            else one_identifier(_identifier_nodes(ship_to, LOCATION), LOCATION),
            date=_date(
                root,
                f"{_DELIVERY}/ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime/udt:DateTimeString",
                "BT-72",
            ),
            **_address(address, DELIVER_TO),
        )
    )


def _period(parent: Node, path: str, terms: PeriodTerms) -> Period | None:
    """BG-14 or BG-26, from the ram:BillingSpecifiedPeriod at `path`."""
    period = parent.group(path, terms.group)
    if period is None:
        return None
    return none_if_empty(
        Period(
            start=_date(period, "ram:StartDateTime/udt:DateTimeString", terms.start),
            end=_date(period, "ram:EndDateTime/udt:DateTimeString", terms.end),
        )
    )


# The elements of a contact's terms, which make a ram:DefinedTradeContact the contact.
_CONTACT = (
    "ram:PersonName",
    "ram:DepartmentName",
    "ram:TelephoneUniversalCommunication/ram:CompleteNumber",
    "ram:EmailURIUniversalCommunication/ram:URIID",
    "ram:FaxUniversalCommunication/ram:CompleteNumber",
)


def _registrations(
    party: Node, terms: dict[str, str], *, ignored: str | None = None
) -> dict[str, str | None]:
    """The first value of each tax registration scheme of `terms`, `VA` for the VAT identifier
    and, for the seller, `FC` for BT-32, as EN 16931-3-3 binds them; each further one is left
    out with a finding. One with another scheme or none is left out with a finding too, as the
    official rules count no other; among them is `VAT`, a tax type code some producers write for
    `VA`. One with the scheme `ignored`, the buyer's `FC`, is left out without one: EN 16931 has
    no tax registration identifier for the buyer (REQ-003-PRS-F011)."""
    label = " or ".join(terms.values())
    schemes = "not VA" if len(terms) == 1 else "neither VA nor FC"
    found: dict[str, list[Node]] = {scheme: [] for scheme in terms}
    for node in party.findall("ram:SpecifiedTaxRegistration/ram:ID"):
        scheme = node.attribute("schemeID")
        if scheme is not None and scheme in terms:
            if node.plain(terms[scheme]) is not None:
                found[scheme].append(node)
        elif (scheme is None or scheme != ignored) and (content := node.content) is not None:
            how = (
                "without schemeID"
                if scheme is None
                else f"with schemeID {quoted(scheme)}, {schemes},"
            )
            node.drop(
                f"{label} in a ram:SpecifiedTaxRegistration {how} is left out: {quoted(content)}",
                label,
            )
    first = {scheme: first_of(nodes, terms[scheme]) for scheme, nodes in found.items()}
    return {scheme: None if node is None else node.value for scheme, node in first.items()}


def _contact(element: Node, terms: PartyTerms) -> Contact | None:
    """A person name, or else a department name, is the contact point (REQ-003-PRS-F011)."""
    person, department, telephone, email, fax = _CONTACT
    return contact(
        point=element.text(person, terms.contact_point, department),
        telephone=element.text(telephone, terms.telephone),
        email=element.text(email, terms.email),
        fax=element.text(fax, terms.fax),
    )


def _payment_instructions(root: Node) -> PaymentInstructions | None:
    """BG-16 from the payment means, repeated for each account, and from the settlement and its
    payment terms (REQ-003-PRS-F013)."""
    means, code = payment_means(
        root.findall(f"{_SETTLEMENT}/ram:SpecifiedTradeSettlementPaymentMeans"),
        lambda node: node.text("ram:TypeCode", "BT-81"),
    )
    texts = [(n, n.value or "") for m in means for n in m.holding("BT-82", "ram:Information")]
    transfers: list[CreditTransfer] = []
    for node in means:
        accounts = [
            account
            for account in node.findall("ram:PayeePartyCreditorFinancialAccount")
            if account.holds_value()
        ]
        bic = node.first("ram:PayeeSpecifiedCreditorFinancialInstitution/ram:BICID", "BT-86")
        if bic is not None and not accounts:
            bic.drop(f"BT-86 without an account (BT-84) is left out: {bic.value!r}", "BT-86")
        transfers += [
            CreditTransfer(
                account_id=account.text("ram:IBANID", "BT-84", "ram:ProprietaryID"),
                account_name=account.text("ram:AccountName", "BT-85"),
                provider_id=None if bic is None else bic.value,
            )
            for account in accounts
        ]
    card = first_group(
        [
            card
            for node in means
            for card in node.findall("ram:ApplicableTradeSettlementFinancialCard")
        ],
        "BG-18",
    )
    debited = first_of(
        [
            account
            for node in means
            for account in node.holding("BT-91", "ram:PayerPartyDebtorFinancialAccount/ram:IBANID")
        ],
        "BT-91",
    )
    return none_if_empty(
        PaymentInstructions(
            means_code=code,
            means_text=one_value(texts, "BT-82"),
            remittance_information=root.text(f"{_SETTLEMENT}/ram:PaymentReference", "BT-83"),
            credit_transfers=tuple(transfers),
            card=None
            if card is None
            else PaymentCard(
                account_number=card.text("ram:ID", "BT-87"),
                holder_name=card.text("ram:CardholderName", "BT-88"),
            ),
            direct_debit=none_if_empty(
                DirectDebit(
                    mandate_reference=root.text(
                        f"{_SETTLEMENT}/ram:SpecifiedTradePaymentTerms/ram:DirectDebitMandateID",
                        "BT-89",
                    ),
                    creditor_id=root.text(f"{_SETTLEMENT}/ram:CreditorReferenceID", "BT-90"),
                    debited_account_id=None if debited is None else debited.value,
                )
            ),
        )
    )


def _totals(
    summation: Node | None, currency_code: str | None, tax_currency_code: str | None
) -> Totals | None:
    if summation is None:
        return None
    amounts = summation.findall("ram:TaxTotalAmount")
    vat_total, vat_total_in_tax_currency = choose_vat_totals(
        [(amount, amount) for amount in amounts], currency_code, tax_currency_code
    )
    return Totals(
        line_net_total=summation.decimal("ram:LineTotalAmount", "BT-106"),
        allowance_total=summation.decimal("ram:AllowanceTotalAmount", "BT-107"),
        charge_total=summation.decimal("ram:ChargeTotalAmount", "BT-108"),
        total_without_vat=summation.decimal("ram:TaxBasisTotalAmount", "BT-109"),
        vat_total=None if vat_total is None else vat_total.as_decimal("BT-110"),
        vat_total_in_tax_currency=(
            None
            if vat_total_in_tax_currency is None
            else vat_total_in_tax_currency.as_decimal("BT-111")
        ),
        total_with_vat=summation.decimal("ram:GrandTotalAmount", "BT-112"),
        prepaid_amount=summation.decimal("ram:TotalPrepaidAmount", "BT-113"),
        rounding_amount=summation.decimal("ram:RoundingAmount", "BT-114"),
        amount_due=summation.decimal("ram:DuePayableAmount", "BT-115"),
    )


def _allowance_charge(node: Node, terms: AllowanceChargeTerms) -> AllowanceCharge:
    """BG-20, BG-21, or of a line BG-27, BG-28, whose ram:CategoryTradeTax EN 16931 doesn't
    give it and isn't read (REQ-003-PRS-F014)."""
    vat_category_code = vat_rate = None
    if terms.vat is not None:
        label = f"{terms.vat} (ram:CategoryTradeTax)"
        tax = first_group(_vat_taxes(node, "ram:CategoryTradeTax", label), label)
        if tax is not None:
            vat_category_code = tax.text("ram:CategoryCode", terms.vat.category_code)
            vat_rate = tax.decimal("ram:RateApplicablePercent", terms.vat.rate)
    return AllowanceCharge(
        amount=node.decimal("ram:ActualAmount", terms.amount),
        base_amount=node.decimal("ram:BasisAmount", terms.base_amount),
        percentage=node.decimal("ram:CalculationPercent", terms.percentage),
        vat_category_code=vat_category_code,
        vat_rate=vat_rate,
        reason=node.text("ram:Reason", terms.reason),
        reason_code=node.text("ram:ReasonCode", terms.reason_code),
    )


def _vat_breakdown(tax: Node) -> VatBreakdown:
    return VatBreakdown(
        taxable_amount=tax.decimal("ram:BasisAmount", "BT-116"),
        tax_amount=tax.decimal("ram:CalculatedAmount", "BT-117"),
        category_code=tax.text("ram:CategoryCode", "BT-118"),
        rate=tax.decimal("ram:RateApplicablePercent", "BT-119"),
        exemption_reason=tax.text("ram:ExemptionReason", "BT-120"),
        exemption_reason_code=tax.text("ram:ExemptionReasonCode", "BT-121"),
    )


def _line(line: Node) -> InvoiceLine:
    quantity_path = "ram:SpecifiedLineTradeDelivery/ram:BilledQuantity"
    quantity = line.first(quantity_path, "BT-129")
    # BT-130 is an attribute: read also where the quantity's element is empty.
    unit = quantity or line.find(quantity_path)
    price = line.group("ram:SpecifiedLineTradeAgreement", "BG-29", _GROSS_PRICE, _NET_PRICE)
    base_quantity, base_unit = _base_quantity(price)
    discount = (
        None
        if price is None
        else price_allowance(
            price.findall(f"{_GROSS_PRICE}/ram:AppliedTradeAllowanceCharge"),
            "ram:ChargeIndicator/udt:Indicator",
            ("ram:ActualAmount",),
            "BT-147 (ram:AppliedTradeAllowanceCharge)",
        )
    )
    product = line.group("ram:SpecifiedTradeProduct", "BG-31")
    settlement = "ram:SpecifiedLineTradeSettlement"
    documents = by_code(
        line.findall(f"{settlement}/ram:AdditionalReferencedDocument"),
        "ram:TypeCode",
        "BT-128 (ram:TypeCode)",
    )
    line_object = first_reference(
        of_code(documents, "130", ("ram:IssuerAssignedID",), "BT-128"),
        "ram:IssuerAssignedID",
        "BT-128",
        "ram:ReferenceTypeCode",
    )
    allowances, charges = allowances_and_charges(
        line.findall(f"{settlement}/ram:SpecifiedTradeAllowanceCharge"),
        "ram:ChargeIndicator/udt:Indicator",
        _allowance_charge,
        (LINE_ALLOWANCE, LINE_CHARGE),
    )
    tax = first_group(_vat_taxes(line, f"{settlement}/ram:ApplicableTradeTax", "BG-30"), "BG-30")
    return InvoiceLine(
        id=line.text("ram:AssociatedDocumentLineDocument/ram:LineID", "BT-126"),
        note=line.text("ram:AssociatedDocumentLineDocument/ram:IncludedNote/ram:Content", "BT-127"),
        object_id=_object_identifier(line_object, "BT-128"),
        quantity=None if quantity is None else quantity.as_decimal("BT-129"),
        unit_code=None if unit is None else unit.attribute("unitCode", "BT-130"),
        net_amount=line.decimal(
            f"{settlement}/ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount",
            "BT-131",
        ),
        purchase_order_line_reference=line.text(
            "ram:SpecifiedLineTradeAgreement/ram:BuyerOrderReferencedDocument/ram:LineID", "BT-132"
        ),
        buyer_accounting_reference=line.text(
            f"{settlement}/ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID", "BT-133"
        ),
        period=_period(line, f"{settlement}/ram:BillingSpecifiedPeriod", LINE_PERIOD),
        delivery_note=_delivery_note(
            line.group(
                "ram:SpecifiedLineTradeDelivery/ram:DeliveryNoteReferencedDocument", "BG-X-83"
            )
        ),
        allowances=allowances,
        charges=charges,
        net_price=None
        if price is None
        else price.decimal(f"{_NET_PRICE}/ram:ChargeAmount", "BT-146"),
        price_discount=None if discount is None else discount.decimal("ram:ActualAmount", "BT-147"),
        gross_price=None
        if price is None
        else price.decimal(f"{_GROSS_PRICE}/ram:ChargeAmount", "BT-148"),
        base_quantity=base_quantity,
        base_quantity_unit_code=base_unit,
        vat_category_code=_text(tax, "ram:CategoryCode", "BT-151"),
        vat_rate=None if tax is None else tax.decimal("ram:RateApplicablePercent", "BT-152"),
        item_name=_text(product, "ram:Name", "BT-153"),
        item_description=_text(product, "ram:Description", "BT-154"),
        seller_item_id=_text(product, "ram:SellerAssignedID", "BT-155"),
        buyer_item_id=_text(product, "ram:BuyerAssignedID", "BT-156"),
        standard_item_id=None
        if product is None
        else identifier(product.first("ram:GlobalID", "BT-157"), "BT-157"),
        item_classifications=()
        if product is None
        else classifications(
            product.holding("BT-158", "ram:DesignatedProductClassification/ram:ClassCode")
        ),
        item_country_of_origin=_text(product, "ram:OriginTradeCountry/ram:ID", "BT-159"),
        item_attributes=()
        if product is None
        else attributes(
            product.findall("ram:ApplicableProductCharacteristic"),
            "ram:Description",
            "ram:Value",
            (("ram:TypeCode", "BT-160"), ("ram:ValueMeasure", "BT-161")),
        ),
    )


def _base_quantity(price: Node | None) -> tuple[Decimal | None, str | None]:
    """BT-149 and BT-150: the net price's ram:BasisQuantity, to which BT-146 applies, or else the
    gross price's; a unit that only one of them gives counts. Where both give a value or a unit,
    the gross price's is left out with a finding if it differs (REQ-003-PRS-F014)."""
    if price is None:
        return None, None
    _, net_value, net_unit = _basis_quantity(price, _NET_PRICE)
    gross, gross_value, gross_unit = _basis_quantity(price, _GROSS_PRICE)
    differs = "of the gross price differs from the net price's; it is left out"
    if gross is not None and net_value is not None and gross_value not in (None, net_value):
        gross.drop(f"BT-149 {differs}: {gross.value!r}", "BT-149")
    if gross is not None and net_unit is not None and gross_unit not in (None, net_unit):
        gross.drop(f"BT-150 {differs}: {gross_unit!r}", "BT-150")
    return (gross_value if net_value is None else net_value), net_unit or gross_unit


def _basis_quantity(price: Node, path: str) -> tuple[Node | None, Decimal | None, str | None]:
    """The ram:BasisQuantity of the price at `path`: its element, value and unit, the unit read
    also where the element is empty, as BT-130 is."""
    quantity = price.first(f"{path}/ram:BasisQuantity", "BT-149")
    element = quantity or price.find(f"{path}/ram:BasisQuantity")
    return (
        element,
        None if quantity is None else quantity.as_decimal("BT-149"),
        None if element is None else element.attribute("unitCode", "BT-150"),
    )


def _object_identifier(document: Node | None, term: str) -> Identifier | None:
    """BT-18 or BT-128 with its scheme, ram:ReferenceTypeCode or else the identifier's schemeID;
    a differing schemeID beside a ram:ReferenceTypeCode is left out with a finding."""
    if document is None:
        return None
    identifier = document.first("ram:IssuerAssignedID", term)
    code = document.first("ram:ReferenceTypeCode", f"{term}-1")
    attribute = None if identifier is None else identifier.attribute("schemeID", f"{term}-1")
    if identifier is not None and code is not None and attribute not in (None, code.value):
        identifier.drop(
            f"{term}-1 as the schemeID differs from the ram:ReferenceTypeCode; it is left out:"
            f" {attribute!r}",
            f"{term}-1",
        )
    return Identifier(
        value=None if identifier is None else identifier.value,
        scheme=attribute if code is None else code.value,
    )


def _order_date(root: Node, document: str, term: str) -> date | None:
    """The date of the order document BT-13 or BT-14 comes from, the first holding a
    reference, or else of the first holding a date; another one's date is left out with a
    finding (REQ-003-PRS-F015)."""
    documents = root.findall(document)
    chosen = next((node for node in documents if node.holds_value("ram:IssuerAssignedID")), None)
    chosen = chosen or next((node for node in documents if node.holds_value(_ISSUE_DATE)), None)
    for other in documents:
        for node in other.holding(term, _ISSUE_DATE) if other is not chosen else ():
            node.drop(f"{term} of another order document is left out: {node.value!r}", term)
    return None if chosen is None else _date(chosen, _ISSUE_DATE, term)


def _delivery_note(note: Node | None) -> DeliveryNote | None:
    """A line's delivery note, Factur-X EXTENDED's (REQ-003-PRS-F015)."""
    if note is None:
        return None
    return none_if_empty(
        DeliveryNote(
            reference=note.text("ram:IssuerAssignedID", "BT-X-92"),
            line_id=note.text("ram:LineID", "BT-X-93"),
            date=_date(note, _ISSUE_DATE, "BT-X-94"),
        )
    )


def _reference(root: Node, document: str, term: str) -> str | None:
    """The `ram:IssuerAssignedID` of the referenced document at the path `document`."""
    return root.text(f"{document}/ram:IssuerAssignedID", term)


def _vat_taxes(parent: Node, path: str, group: str) -> list[Node]:
    """The elements at `path` holding a value that are VAT: of type code `VAT` in any case, or of
    none."""
    return vat_only(parent.findall(path), "ram:TypeCode", group)


def _text(node: Node | None, path: str, term: str) -> str | None:
    return None if node is None else node.text(path, term)


# Writing (REQ-004-PRS-F003). Each value is checked as it is written, and refused naming its
# business term (REQ-004-PRS-F001). Elements are created in the order of the CII D16B XML Schema;
# those left empty are removed at the end, except the ones the schema requires.

_REQUIRED = frozenset(
    {
        "ram:ApplicableHeaderTradeAgreement",
        "ram:ApplicableHeaderTradeDelivery",
        "ram:ApplicableHeaderTradeSettlement",
        "ram:AssociatedDocumentLineDocument",
        "ram:SpecifiedLineTradeSettlement",
    }
)
# The longest number written, in digits of plain notation (REQ-004-PRS-F001).
_MAX_DIGITS = 1000
# The characters XML 1.0 allows.
_NOT_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
# The form of an IBAN, which a credit transfer's account is written as ram:IBANID with
# (REQ-004-PRS-F011).
_IBAN = re.compile("[A-Z]{2}[0-9]{2}[A-Za-z0-9]{1,30}")
# A `#…#` run within one line, as BR-DE-18 finds them.
_HASH_RUN = re.compile("#.+#")


def write(invoice: Invoice) -> bytes:
    """The model as CII D16B, UTF-8 with an XML declaration; Factur-X EXTENDED's terms only
    for an invoice of that profile (REQ-004-PRS-F013)."""
    extended = invoice.specification_id in FACTUR_X_EXTENDED
    contacts = [getattr(party, "contact", None) for party in (invoice.seller, invoice.buyer)]
    if not extended:
        _refuse_extended(
            {
                "BT-20-00, the payment schedule": invoice.payment_schedule,
                "BT-X-147, the purchase order date": invoice.purchase_order_date,
                "BT-X-146, the sales order date": invoice.sales_order_date,
                "BT-X-107, the seller contact's fax number": getattr(contacts[0], "fax", None),
                "BT-X-115, the buyer contact's fax number": getattr(contacts[1], "fax", None),
                "BG-X-42, the logistics service charges": invoice.logistics_charges,
            }
        )
    root = Element(f"rsm:{ROOT}", {f"xmlns:{prefix}": uri for prefix, uri in NAMESPACES.items()})
    context = SubElement(root, "rsm:ExchangedDocumentContext")
    _put_text(
        context,
        "ram:BusinessProcessSpecifiedDocumentContextParameter/ram:ID",
        invoice.business_process,
        "BT-23",
    )
    _put_text(
        context,
        "ram:GuidelineSpecifiedDocumentContextParameter/ram:ID",
        invoice.specification_id,
        "BT-24",
    )

    document = SubElement(root, "rsm:ExchangedDocument")
    _put_text(document, "ram:ID", invoice.number, "BT-1")
    _put_text(document, "ram:TypeCode", invoice.type_code, "BT-3")
    _put_date(document, "ram:IssueDateTime", invoice.issue_date, "BT-2")
    for note in _group(invoice.notes, Note, "BG-1"):
        if note.text is None and note.subject_code is None:
            raise InvoiceWriteError("BG-1 holds a note with neither subject code nor text")
        included = SubElement(document, "ram:IncludedNote")
        _put_text(included, "ram:Content", note.text, "BT-22")
        _put_text(included, "ram:SubjectCode", note.subject_code, "BT-21")

    transaction = SubElement(root, "rsm:SupplyChainTradeTransaction")
    for position, line in enumerate(_group(invoice.lines, InvoiceLine, "BG-25"), start=1):
        try:
            item = SubElement(transaction, "ram:IncludedSupplyChainTradeLineItem")
            _write_line(item, line, extended=extended)
        except InvoiceWriteError as error:
            # REQ-001-PRS-F005: the line too, so that a caller with many needn't search them.
            named = "without BT-126" if line.id is None else f"BT-126 {quoted(line.id)}"
            raise InvoiceWriteError(
                f"invoice line {position} ({named}): {error}",
                findings=error.findings,
                document=error.document,
            ) from error
    agreement = SubElement(transaction, "ram:ApplicableHeaderTradeAgreement")
    _put_text(agreement, "ram:BuyerReference", invoice.buyer_reference, "BT-10")
    _write_party(agreement, "ram:SellerTradeParty", invoice.seller, SELLER)
    _write_party(agreement, "ram:BuyerTradeParty", invoice.buyer, BUYER)
    _write_tax_representative(agreement, invoice.tax_representative)
    _write_references(agreement, invoice)
    delivery = SubElement(transaction, "ram:ApplicableHeaderTradeDelivery")
    _write_delivery(delivery, invoice.delivery)
    _put_text(
        delivery,
        "ram:DespatchAdviceReferencedDocument/ram:IssuerAssignedID",
        invoice.despatch_advice_reference,
        "BT-16",
    )
    _put_text(
        delivery,
        "ram:ReceivingAdviceReferencedDocument/ram:IssuerAssignedID",
        invoice.receiving_advice_reference,
        "BT-15",
    )
    payment = _checked_instructions(invoice.payment_instructions)
    preceding = _preceding_invoice(invoice)
    debit = None if payment is None else payment.direct_debit
    settlement = SubElement(transaction, "ram:ApplicableHeaderTradeSettlement")
    _put_text(
        settlement,
        "ram:CreditorReferenceID",
        None if debit is None else debit.creditor_id,
        "BT-90",
    )
    _put_text(
        settlement,
        "ram:PaymentReference",
        None if payment is None else payment.remittance_information,
        "BT-83",
    )
    _put_text(settlement, "ram:TaxCurrencyCode", invoice.tax_currency_code, "BT-6")
    _put_text(settlement, "ram:InvoiceCurrencyCode", invoice.currency_code, "BT-5")
    _write_payee(settlement, invoice.payee)
    if payment is not None:
        _write_payment_means(settlement, payment)
    breakdown = _group(invoice.vat_breakdown, VatBreakdown, "BG-23")
    tax_point_date = _checked_date(invoice.vat_point_date, "BT-7")
    tax_point_code = _checked_text(invoice.vat_point_date_code, "BT-8")
    if tax_point_code in _EN_TAX_POINT_CODES:
        raise InvoiceWriteError(
            f"BT-8 holds CII's code {tax_point_code!r}; the model holds EN 16931's,"
            f" {_EN_TAX_POINT_CODES[tax_point_code]!r}"
        )
    for value, term in ((tax_point_date, "BT-7"), (tax_point_code, "BT-8")):
        if value is not None and not breakdown:
            raise InvoiceWriteError(f"{term} needs a VAT breakdown (BG-23), which is missing")
    for index, vat in enumerate(breakdown):
        tax = SubElement(settlement, "ram:ApplicableTradeTax")
        _put_amount(tax, "ram:CalculatedAmount", vat.tax_amount, "BT-117")
        SubElement(tax, "ram:TypeCode").text = "VAT"
        _put_text(tax, "ram:ExemptionReason", vat.exemption_reason, "BT-120")
        _put_amount(tax, "ram:BasisAmount", vat.taxable_amount, "BT-116")
        _put_text(tax, "ram:CategoryCode", vat.category_code, "BT-118")
        _put_text(tax, "ram:ExemptionReasonCode", vat.exemption_reason_code, "BT-121")
        if index == 0:
            # BT-7 and BT-8 are the invoice's; CEN's CII-SR-461 allows BT-7 once.
            _put_date(tax, "ram:TaxPointDate", invoice.vat_point_date, "BT-7", "udt", "DateString")
            if tax_point_code is not None:
                code = _CII_TAX_POINT_CODES.get(tax_point_code, tax_point_code)
                SubElement(tax, "ram:DueDateTypeCode").text = code
        _put_amount(tax, "ram:RateApplicablePercent", vat.rate, "BT-119")
    _write_period(settlement, invoice.invoicing_period, INVOICING_PERIOD)
    _write_allowance_charges(settlement, invoice.allowances, ALLOWANCE)
    _write_allowance_charges(settlement, invoice.charges, CHARGE)
    _write_logistics_charges(settlement, invoice.logistics_charges)
    mandate = None if debit is None else debit.mandate_reference
    schedule = _group(invoice.payment_schedule, PaymentTerm, "BT-20-00", "a payment term")
    if schedule:
        _write_payment_schedule(settlement, invoice, schedule, mandate)
    else:
        terms = SubElement(settlement, "ram:SpecifiedTradePaymentTerms")
        _put_payment_terms(terms, invoice.payment_terms)
        _put_date(terms, "ram:DueDateDateTime", invoice.due_date, "BT-9")
        _put_text(terms, "ram:DirectDebitMandateID", mandate, "BT-89")
    _write_totals(settlement, invoice)
    if preceding is not None:
        reference = SubElement(settlement, "ram:InvoiceReferencedDocument")
        _put_text(reference, "ram:IssuerAssignedID", preceding.number, "BT-25")
        _put_date(reference, "ram:FormattedIssueDateTime", preceding.issue_date, "BT-26", "qdt")
    _put_text(
        settlement,
        "ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID",
        invoice.buyer_accounting_reference,
        "BT-19",
    )

    _remove_empty(root)
    # ElementTree writes a carriage return in text as it is, and XML parsers turn it into a line
    # feed; as a character reference it reads back unchanged. Text is the only place one can be.
    body = tostring(root, encoding="UTF-8", xml_declaration=False).replace(b"\r", b"&#13;")
    return b'<?xml version="1.0" encoding="UTF-8"?>\n' + body


def _put_payment_terms(terms: Element, value: object) -> None:
    """BT-20, with a line feed after XRechnung's discount terms (REQ-004-PRS-F011)."""
    payment_terms = _checked_text(value, "BT-20")
    if payment_terms is not None and _ends_with_discount_terms(payment_terms):
        payment_terms += "\n"
    _leaf(terms, "ram:Description", payment_terms, {})


def _write_payment_schedule(
    settlement: Element, invoice: Invoice, schedule: list[PaymentTerm], mandate: object
) -> None:
    """Factur-X EXTENDED's payment schedule, one payment term each, in place of BT-9 and BT-20,
    which are missing or the schedule's (REQ-004-PRS-F013); the direct debit mandate (BT-89) in
    the first. A schedule reading wouldn't give back is refused."""
    if len(schedule) == 1 and schedule[0].partial_amount is None and schedule[0].discount is None:
        raise InvoiceWriteError(
            "BT-20-00 of one payment term without a partial amount (BT-X-275) or discount terms"
            " (BG-X-44) is no payment schedule; give it as BT-9 and BT-20"
        )
    for name, term, value in (
        ("due_date", "BT-9", _checked_date(invoice.due_date, "BT-9")),
        ("description", "BT-20", _checked_text(invoice.payment_terms, "BT-20")),
    ):
        held = [getattr(each, name) for each in schedule if getattr(each, name) is not None]
        if value is None:
            continue
        if not held:
            raise InvoiceWriteError(
                f"{term} {quoted(value)} is given, but no payment term of the schedule (BT-20-00)"
                " holds one"
            )
        if value != held[0]:
            raise InvoiceWriteError(
                f"{term} {quoted(value)} differs from the payment schedule's (BT-20-00), "
                f"{quoted(held[0])}, its first payment term's holding one"
            )
    for index, scheduled in enumerate(schedule):
        terms = SubElement(settlement, "ram:SpecifiedTradePaymentTerms")
        _put_payment_terms(terms, scheduled.description)
        _put_date(terms, "ram:DueDateDateTime", scheduled.due_date, "BT-9")
        if index == 0:
            _put_text(terms, "ram:DirectDebitMandateID", mandate, "BT-89")
        _put_amount(terms, "ram:PartialPaymentAmount", scheduled.partial_amount, "BT-X-275")
        discount = _checked_group(scheduled.discount, PaymentDiscount, "BG-X-44", "a discount term")
        if discount is not None:
            if discount.basis_period_unit is not None and discount.basis_period is None:
                raise InvoiceWriteError(
                    "BT-X-284 needs the basis period (BT-X-283), which is missing"
                )
            element = SubElement(terms, "ram:ApplicableTradePaymentDiscountTerms")
            _put_date(element, "ram:BasisDateTime", discount.basis_date, "BT-X-282")
            _put_amount(
                element,
                "ram:BasisPeriodMeasure",
                discount.basis_period,
                "BT-X-283",
                unitCode=_checked_text(discount.basis_period_unit, "BT-X-284"),
            )
            _put_amount(element, "ram:BasisAmount", discount.basis_amount, "BT-X-285")
            _put_amount(element, "ram:CalculationPercent", discount.percent, "BT-X-286")
            _put_amount(element, "ram:ActualDiscountAmount", discount.amount, "BT-X-287")


def _write_logistics_charges(settlement: Element, charges: object) -> None:
    """Factur-X EXTENDED's logistics service charges (BG-X-42), after the document's charges,
    each with its VAT (REQ-004-PRS-F013)."""
    for charge in _group(charges, LogisticsCharge, "BG-X-42", "a logistics service charge"):
        element = SubElement(settlement, "ram:SpecifiedLogisticsServiceCharge")
        _put_text(element, "ram:Description", charge.description, "BT-X-271")
        _put_amount(element, "ram:AppliedAmount", charge.amount, "BT-X-272")
        tax = SubElement(element, "ram:AppliedTradeTax")
        SubElement(tax, "ram:TypeCode").text = "VAT"
        _put_text(tax, "ram:CategoryCode", charge.vat_category_code, "BT-X-273")
        _put_amount(tax, "ram:RateApplicablePercent", charge.vat_rate, "BT-X-274")


def _write_references(agreement: Element, invoice: Invoice) -> None:
    """BT-14, BT-13, BT-12, BT-17, BT-18, BG-24 and BT-11 after the buyer, in the XML Schema's
    order (REQ-004-PRS-F010)."""
    for path, value, term, (day, day_term) in (
        (
            "ram:SellerOrderReferencedDocument",
            invoice.sales_order_reference,
            "BT-14",
            (invoice.sales_order_date, "BT-X-146"),
        ),
        (
            "ram:BuyerOrderReferencedDocument",
            invoice.purchase_order_reference,
            "BT-13",
            (invoice.purchase_order_date, "BT-X-147"),
        ),
        ("ram:ContractReferencedDocument", invoice.contract_reference, "BT-12", (None, "")),
    ):
        document = SubElement(agreement, path)
        _put_text(document, "ram:IssuerAssignedID", value, term)
        _put_date(document, "ram:FormattedIssueDateTime", day, day_term, "qdt")
    tender = _checked_text(invoice.tender_or_lot_reference, "BT-17")
    if tender is not None:
        _write_additional_document(agreement, tender, "50")
    invoiced = _checked_identifier(invoice.invoiced_object_id, "BT-18")
    if invoiced is not None:
        value, scheme = _identifier_parts(
            invoiced, "the invoice", "an invoiced object identifier", "BT-18"
        )
        _write_additional_document(agreement, value, "130", scheme)
    for document in _group(
        invoice.supporting_documents, SupportingDocument, "BG-24", "a supporting document"
    ):
        element = SubElement(agreement, "ram:AdditionalReferencedDocument")
        _put_text(element, "ram:IssuerAssignedID", document.reference, "BT-122")
        _put_text(element, "ram:URIID", document.external_location, "BT-124")
        _leaf(element, "ram:TypeCode", "916", {})
        _put_text(element, "ram:Name", document.description, "BT-123")
        _write_attachment(element, document.attachment)
    project = _checked_text(invoice.project_reference, "BT-11")
    if project is not None:
        element = SubElement(agreement, "ram:SpecifiedProcuringProject")
        _leaf(element, "ram:ID", project, {})
        # The XML Schema requires a name, which is no business term; KoSIT's test files write
        # this one.
        _leaf(element, "ram:Name", "Project reference", {})


def _write_attachment(document: Element, attachment: object) -> None:
    """BT-125 as `ram:AttachmentBinaryObject`, its bytes as Base64 without line breaks, with its
    media type and file name; a reason never shows its content (ADR-011)."""
    if attachment is None:
        return
    if not isinstance(attachment, Attachment):
        raise InvoiceWriteError(f"BT-125 is not an Attachment but {type(attachment).__name__}")
    content = cast(object, attachment.content)
    if content is not None and not isinstance(content, bytes):
        raise InvoiceWriteError(f"BT-125 is not bytes but {type(content).__name__}")
    if not content:
        raise InvoiceWriteError("BG-24 holds an attachment without its content (BT-125)")
    mime_code = _checked_text(attachment.mime_code, "BT-125-1")
    filename = _checked_text(attachment.filename, "BT-125-2")
    # EN 16931 requires both in BT-125; Factur-X's XML Schema checks them for the EN 16931
    # target, but no official rule does in CII D16B, which XRechnung's is checked against.
    if mime_code is None:
        raise InvoiceWriteError("BG-24 holds an attachment without its media type (BT-125-1)")
    if filename is None:
        raise InvoiceWriteError("BG-24 holds an attachment without its file name (BT-125-2)")
    _leaf(
        document,
        "ram:AttachmentBinaryObject",
        base64.b64encode(content).decode("ascii"),
        {"mimeCode": mime_code, "filename": filename},
    )


def _write_additional_document(
    parent: Element, issuer_id: str, type_code: str, reference_type: str | None = None
) -> None:
    """BT-17, BT-18 or BT-128, with its scheme as ram:ReferenceTypeCode."""
    document = SubElement(parent, "ram:AdditionalReferencedDocument")
    _leaf(document, "ram:IssuerAssignedID", issuer_id, {})
    _leaf(document, "ram:TypeCode", type_code, {})
    _leaf(document, "ram:ReferenceTypeCode", reference_type, {})


def _write_party(parent: Element, tag: str, party: object, terms: PartyTerms) -> None:
    if party is None:
        return
    if not isinstance(party, Party):
        raise InvoiceWriteError(f"{terms.party} is not a Party: {quoted(party)}")
    ids = _group(party.identifiers, Identifier, terms.identifier)
    if terms.one_identifier and len(ids) > 1:
        raise InvoiceWriteError(
            f"{terms.party} holds more than one identifier ({terms.identifier})"
        )
    if terms is not SELLER:
        for term, value in (
            (SELLER.tax_registration, party.tax_registration_id),
            (SELLER.additional_legal_information, party.additional_legal_information),
        ):
            if value is not None:
                raise InvoiceWriteError(
                    f"{term} is the seller's alone; the buyer ({terms.party}) has none"
                )
    element = SubElement(parent, tag)
    _write_identifiers(element, ids, terms.party, terms.identifier)
    _put_text(element, "ram:Name", party.name, terms.name)
    if terms.additional_legal_information is not None:
        _put_text(
            element,
            "ram:Description",
            party.additional_legal_information,
            terms.additional_legal_information,
        )
    organization = SubElement(element, "ram:SpecifiedLegalOrganization")
    _write_legal_registration(
        organization, party.legal_registration_id, terms.party, terms.legal_registration_id
    )
    _put_text(organization, "ram:TradingBusinessName", party.trading_name, terms.trading_name)
    _write_contact(element, party.contact, terms)
    _write_address(element, party, terms.address)
    electronic_address = _checked_identifier(party.electronic_address, terms.electronic_address)
    if electronic_address is not None:
        value, scheme = _identifier_parts(
            electronic_address,
            terms.party,
            "an electronic address",
            terms.electronic_address,
            scheme_required=True,
        )
        _put_text(
            element,
            "ram:URIUniversalCommunication/ram:URIID",
            value,
            terms.electronic_address,
            schemeID=scheme,
        )
    _put_text(
        element, "ram:SpecifiedTaxRegistration/ram:ID", party.vat_id, terms.vat_id, schemeID="VA"
    )
    if terms.tax_registration is not None:
        _put_text(
            element,
            "ram:SpecifiedTaxRegistration/ram:ID",
            party.tax_registration_id,
            terms.tax_registration,
            schemeID="FC",
        )


def _write_tax_representative(agreement: Element, representative: object) -> None:
    """BG-11 with its postal address (BG-12), after the buyer (REQ-004-PRS-F009)."""
    representative = _checked_group(
        representative, TaxRepresentative, "BG-11", "a tax representative"
    )
    if representative is None:
        return
    element = SubElement(agreement, "ram:SellerTaxRepresentativeTradeParty")
    _put_text(element, "ram:Name", representative.name, "BT-62")
    _write_address(element, representative, TAX_REPRESENTATIVE_ADDRESS)
    _put_text(
        element,
        "ram:SpecifiedTaxRegistration/ram:ID",
        representative.vat_id,
        "BT-63",
        schemeID="VA",
    )


def _write_payee(settlement: Element, payee: object) -> None:
    """BG-10, after the invoice currency code (REQ-004-PRS-F009)."""
    payee = _checked_group(payee, Payee, "BG-10", "a payee")
    if payee is None:
        return
    element = SubElement(settlement, "ram:PayeeTradeParty")
    payee_id = _checked_identifier(payee.identifier, PAYEE_IDENTIFIER)
    _write_identifiers(element, [] if payee_id is None else [payee_id], "BG-10", PAYEE_IDENTIFIER)
    _put_text(element, "ram:Name", payee.name, "BT-59")
    _write_legal_registration(
        SubElement(element, "ram:SpecifiedLegalOrganization"),
        payee.legal_registration_id,
        "BG-10",
        "BT-61",
    )


def _write_legal_registration(
    organization: Element, legal_registration: object, group: str, term: str
) -> None:
    """A legal registration identifier (BT-30, BT-47, BT-61) with its scheme as schemeID."""
    checked = _checked_identifier(legal_registration, term)
    if checked is None:
        return
    value, scheme = _identifier_parts(checked, group, "a legal registration identifier", term)
    _put_text(organization, "ram:ID", value, term, schemeID=scheme)


def _checked_identifier(value: object, term: str) -> Identifier | None:
    """An identifier of the model, which may hold anything, as its static types aren't checked
    at run time."""
    if value is not None and not isinstance(value, Identifier):
        raise InvoiceWriteError(f"{term} is not an Identifier: {quoted(value)}")
    return value


def _identifier_parts(
    identifier: Identifier | ItemClassification,
    group: str,
    kind: str,
    term: str,
    *,
    scheme_required: bool = False,
) -> tuple[str, str | None]:
    """The identifier's value and scheme, checked as texts; refused without a value, or without
    a scheme where the group requires one (REQ-001-PRS-F001)."""
    value = _checked_text(identifier.value, term)
    if value is None:
        raise InvoiceWriteError(f"{group} holds {kind} without its value ({term})")
    scheme = _checked_text(identifier.scheme, f"{term}-1")
    if scheme is None and scheme_required:
        raise InvoiceWriteError(f"{group} holds {kind} without its scheme ({term}-1)")
    return value, scheme


def _write_identifiers(
    element: Element, identifiers: list[Identifier], group: str, term: str
) -> None:
    """Each identifier with a scheme as ram:GlobalID, one without as ram:ID; the XML Schema wants
    every ram:ID before the first ram:GlobalID (REQ-004-PRS-F009)."""
    for each in sorted(identifiers, key=lambda each: each.scheme is not None):
        value, scheme = _identifier_parts(each, group, "an identifier", term)
        _put_text(
            element, "ram:ID" if scheme is None else "ram:GlobalID", value, term, schemeID=scheme
        )


def _write_address(
    element: Element, holder: Party | TaxRepresentative | Delivery, terms: AddressTerms
) -> None:
    address = SubElement(element, "ram:PostalTradeAddress")
    _put_text(address, "ram:PostcodeCode", holder.post_code, terms.post_code)
    _put_text(address, "ram:LineOne", holder.address_line_1, terms.address_line_1)
    _put_text(address, "ram:LineTwo", holder.address_line_2, terms.address_line_2)
    _put_text(address, "ram:LineThree", holder.address_line_3, terms.address_line_3)
    _put_text(address, "ram:CityName", holder.city, terms.city)
    _put_text(address, "ram:CountryID", holder.country_code, terms.country_code)
    _put_text(
        address, "ram:CountrySubDivisionName", holder.country_subdivision, terms.country_subdivision
    )


def _write_delivery(element: Element, delivery: object) -> None:
    """BG-13 in ram:ApplicableHeaderTradeDelivery (REQ-004-PRS-F010)."""
    delivery = _checked_group(delivery, Delivery, "BG-13", "delivery information")
    if delivery is None:
        return
    location = _checked_identifier(delivery.location, LOCATION)
    ship_to = SubElement(element, "ram:ShipToTradeParty")
    if location is not None:
        _write_identifiers(ship_to, [location], "BG-13", LOCATION)
    _put_text(ship_to, "ram:Name", delivery.party_name, "BT-70")
    _write_address(ship_to, delivery, DELIVER_TO)
    _put_date(
        element, "ram:ActualDeliverySupplyChainEvent/ram:OccurrenceDateTime", delivery.date, "BT-72"
    )


def _write_period(settlement: Element, period: object, terms: PeriodTerms) -> None:
    """BG-14 or BG-26."""
    period = _checked_group(period, Period, terms.group, "a period")
    if period is None:
        return
    element = SubElement(settlement, "ram:BillingSpecifiedPeriod")
    _put_date(element, "ram:StartDateTime", period.start, terms.start)
    _put_date(element, "ram:EndDateTime", period.end, terms.end)


def _write_allowance_charges(
    settlement: Element, values: object, terms: AllowanceChargeTerms
) -> None:
    """BG-20 or BG-21, or a line's BG-27 or BG-28 without VAT category, each as a
    ram:SpecifiedTradeAllowanceCharge (REQ-004-PRS-F008)."""
    for each in _group(values, AllowanceCharge, terms.group, terms.kind):
        vat = each.vat_category_code is not None or each.vat_rate is not None
        if vat and terms.vat is None:
            raise InvoiceWriteError(
                f"{terms.group} holds a VAT category code or rate, which {terms.kind} hasn't"
            )
        element = SubElement(settlement, "ram:SpecifiedTradeAllowanceCharge")
        _leaf(element, "ram:ChargeIndicator/udt:Indicator", terms.indicator, {})
        _put_amount(element, "ram:CalculationPercent", each.percentage, terms.percentage)
        _put_amount(element, "ram:BasisAmount", each.base_amount, terms.base_amount)
        _put_amount(element, "ram:ActualAmount", each.amount, terms.amount)
        _put_text(element, "ram:ReasonCode", each.reason_code, terms.reason_code)
        _put_text(element, "ram:Reason", each.reason, terms.reason)
        if vat and terms.vat is not None:
            tax = SubElement(element, "ram:CategoryTradeTax")
            SubElement(tax, "ram:TypeCode").text = "VAT"
            _put_text(tax, "ram:CategoryCode", each.vat_category_code, terms.vat.category_code)
            _put_amount(tax, "ram:RateApplicablePercent", each.vat_rate, terms.vat.rate)


def _preceding_invoice(invoice: Invoice) -> PrecedingInvoice | None:
    """BG-3, of which CII D16B holds one (REQ-004-PRS-F001)."""
    references = _group(invoice.preceding_invoices, PrecedingInvoice, "BG-3")
    if len(references) > 1:
        raise InvoiceWriteError(
            "BG-3 holds more preceding invoices than CII D16B can, which is one"
        )
    if references and references[0] == PrecedingInvoice():
        raise InvoiceWriteError("BG-3 holds a preceding invoice without any term")
    return references[0] if references else None


def with_one_preceding_invoice(invoice: Invoice) -> Invoice:
    """The model with its first preceding invoice where it holds more than CII D16B can, as the
    round trip and the benchmark write a model read from UBL (REQ-004-PRS-F006)."""
    return replace(invoice, preceding_invoices=invoice.preceding_invoices[:1])


def _write_contact(party: Element, contact: object, terms: PartyTerms) -> None:
    contact = _checked_group(contact, Contact, terms.contact, "a contact")
    if contact is None:
        return
    element = SubElement(party, "ram:DefinedTradeContact")
    _put_text(element, "ram:PersonName", contact.point, terms.contact_point)
    _put_text(
        element,
        "ram:TelephoneUniversalCommunication/ram:CompleteNumber",
        contact.telephone,
        terms.telephone,
    )
    _put_text(element, "ram:FaxUniversalCommunication/ram:CompleteNumber", contact.fax, terms.fax)
    _put_text(element, "ram:EmailURIUniversalCommunication/ram:URIID", contact.email, terms.email)


def _ends_with_discount_terms(payment_terms: str) -> bool:
    """Whether a line starts with `#`, as XRechnung's discount terms do, and the text ends with a
    `#…#` run, after which BR-DE-18 then wants a line feed (REQ-004-PRS-F011)."""
    lines = payment_terms.split("\n")
    if not any(line.lstrip(XML_WHITESPACE).startswith("#") for line in lines):
        return False
    runs = list(_HASH_RUN.finditer(payment_terms))
    return bool(runs) and runs[-1].end() == len(payment_terms)


def _checked_instructions(payment: object) -> PaymentInstructions | None:
    """BG-16, with the groups in it of their classes, none of them empty, and the card with its
    number (BT-87)."""
    payment = _checked_group(payment, PaymentInstructions, "BG-16", "payment instructions")
    if payment is None:
        return None
    _group(payment.credit_transfers, CreditTransfer, "BG-17", "a credit transfer")
    # EN 16931 requires BT-84 in BG-17, which CEN's BR-50 checks only under the means codes 30
    # and 58; without an account, BT-86 alone reads back as no credit transfer.
    for transfer in payment.credit_transfers:
        account = (transfer.account_id, transfer.account_name)
        if transfer.provider_id is not None and account == (None, None):
            raise InvoiceWriteError(
                "BG-17 holds a credit transfer whose provider (BT-86) has no account (BT-84, BT-85)"
            )
    card = cast(object, payment.card)
    if card is not None:
        if not isinstance(card, PaymentCard):
            raise InvoiceWriteError(f"BG-18 is not a PaymentCard: {quoted(card)}")
        # EN 16931 requires BT-87 in BG-18, and no official rule checks it in CII D16B.
        if card.account_number is None:
            raise InvoiceWriteError("BG-18 holds a card without its account number (BT-87)")
    _checked_group(cast(object, payment.direct_debit), DirectDebit, "BG-19", "a direct debit")
    return payment


def _write_payment_means(settlement: Element, payment: PaymentInstructions) -> None:
    """One payment means for each credit transfer, or one without any; the card and the
    debited account in the first (REQ-004-PRS-F011)."""
    transfers: tuple[CreditTransfer | None, ...] = payment.credit_transfers or (None,)
    for index, transfer in enumerate(transfers):
        means = SubElement(settlement, "ram:SpecifiedTradeSettlementPaymentMeans")
        _put_text(means, "ram:TypeCode", payment.means_code, "BT-81")
        _put_text(means, "ram:Information", payment.means_text, "BT-82")
        if index == 0:
            card = payment.card
            if card is not None:
                element = SubElement(means, "ram:ApplicableTradeSettlementFinancialCard")
                _put_text(element, "ram:ID", card.account_number, "BT-87")
                _put_text(element, "ram:CardholderName", card.holder_name, "BT-88")
            debit = payment.direct_debit
            _put_text(
                means,
                "ram:PayerPartyDebtorFinancialAccount/ram:IBANID",
                None if debit is None else debit.debited_account_id,
                "BT-91",
            )
        if transfer is not None:
            account = SubElement(means, "ram:PayeePartyCreditorFinancialAccount")
            account_id = _checked_text(transfer.account_id, "BT-84")
            iban = account_id is not None and _IBAN.fullmatch(account_id) is not None
            if iban:
                _put_text(account, "ram:IBANID", account_id, "BT-84")
            _put_text(account, "ram:AccountName", transfer.account_name, "BT-85")
            if not iban:
                _put_text(account, "ram:ProprietaryID", account_id, "BT-84")
            _put_text(
                means,
                "ram:PayeeSpecifiedCreditorFinancialInstitution/ram:BICID",
                transfer.provider_id,
                "BT-86",
            )


def _write_totals(settlement: Element, invoice: Invoice) -> None:
    totals = cast(object, invoice.totals)
    if totals is None:
        return
    if not isinstance(totals, Totals):
        raise InvoiceWriteError(f"BG-22 is not a Totals: {quoted(totals)}")
    if totals.vat_total_in_tax_currency is not None and invoice.tax_currency_code is None:
        raise InvoiceWriteError(
            "BT-111 needs the VAT accounting currency code (BT-6), which is missing"
        )
    summation = SubElement(settlement, "ram:SpecifiedTradeSettlementHeaderMonetarySummation")
    _put_amount(summation, "ram:LineTotalAmount", totals.line_net_total, "BT-106")
    _put_amount(summation, "ram:ChargeTotalAmount", totals.charge_total, "BT-108")
    _put_amount(summation, "ram:AllowanceTotalAmount", totals.allowance_total, "BT-107")
    _put_amount(summation, "ram:TaxBasisTotalAmount", totals.total_without_vat, "BT-109")
    _put_amount(
        summation,
        "ram:TaxTotalAmount",
        totals.vat_total,
        "BT-110",
        currencyID=invoice.currency_code,
    )
    _put_amount(
        summation,
        "ram:TaxTotalAmount",
        totals.vat_total_in_tax_currency,
        "BT-111",
        currencyID=invoice.tax_currency_code,
    )
    _put_amount(summation, "ram:RoundingAmount", totals.rounding_amount, "BT-114")
    _put_amount(summation, "ram:GrandTotalAmount", totals.total_with_vat, "BT-112")
    _put_amount(summation, "ram:TotalPrepaidAmount", totals.prepaid_amount, "BT-113")
    _put_amount(summation, "ram:DuePayableAmount", totals.amount_due, "BT-115")


def _refuse_extended(terms: dict[str, object]) -> None:
    """Refuse the first of `terms` that holds a value: a Factur-X EXTENDED term, which only the
    target profile EXTENDED has (REQ-004-PRS-F013)."""
    for name, value in terms.items():
        if value is not None and value != ():  # a list, an empty one too, is a value here
            raise InvoiceWriteError(
                f"{name}, is Factur-X EXTENDED's, which only the target profile EXTENDED has"
            )


def _write_line(item: Element, line: InvoiceLine, *, extended: bool) -> None:
    if not extended:
        _refuse_extended({"BG-X-83, the line's delivery note": line.delivery_note})
    document = SubElement(item, "ram:AssociatedDocumentLineDocument")
    _put_text(document, "ram:LineID", line.id, "BT-126")
    _put_text(document, "ram:IncludedNote/ram:Content", line.note, "BT-127")
    _write_product(SubElement(item, "ram:SpecifiedTradeProduct"), line)
    agreement = SubElement(item, "ram:SpecifiedLineTradeAgreement")
    _put_text(
        agreement,
        "ram:BuyerOrderReferencedDocument/ram:LineID",
        line.purchase_order_line_reference,
        "BT-132",
    )
    _write_price(agreement, line)
    if line.unit_code is not None and line.quantity is None:
        raise InvoiceWriteError("BT-130 needs the invoiced quantity (BT-129), which is missing")
    delivery = SubElement(item, "ram:SpecifiedLineTradeDelivery")
    _put_amount(
        delivery,
        "ram:BilledQuantity",
        line.quantity,
        "BT-129",
        unitCode=_checked_text(line.unit_code, "BT-130"),
    )
    note = _checked_group(line.delivery_note, DeliveryNote, "BG-X-83", "a delivery note")
    if note is not None:
        document = SubElement(delivery, "ram:DeliveryNoteReferencedDocument")
        _put_text(document, "ram:IssuerAssignedID", note.reference, "BT-X-92")
        _put_text(document, "ram:LineID", note.line_id, "BT-X-93")
        _put_date(document, "ram:FormattedIssueDateTime", note.date, "BT-X-94", "qdt")
    settlement = SubElement(item, "ram:SpecifiedLineTradeSettlement")
    if line.vat_category_code is not None or line.vat_rate is not None:
        tax = SubElement(settlement, "ram:ApplicableTradeTax")
        SubElement(tax, "ram:TypeCode").text = "VAT"
        _put_text(tax, "ram:CategoryCode", line.vat_category_code, "BT-151")
        _put_amount(tax, "ram:RateApplicablePercent", line.vat_rate, "BT-152")
    _write_period(settlement, line.period, LINE_PERIOD)
    _write_allowance_charges(settlement, line.allowances, LINE_ALLOWANCE)
    _write_allowance_charges(settlement, line.charges, LINE_CHARGE)
    _put_amount(
        settlement,
        "ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount",
        line.net_amount,
        "BT-131",
    )
    line_object = _checked_identifier(line.object_id, "BT-128")
    if line_object is not None:
        value, scheme = _identifier_parts(line_object, "BG-25", "an object identifier", "BT-128")
        _write_additional_document(settlement, value, "130", scheme)
    _put_text(
        settlement,
        "ram:ReceivableSpecifiedTradeAccountingAccount/ram:ID",
        line.buyer_accounting_reference,
        "BT-133",
    )


def _write_product(product: Element, line: InvoiceLine) -> None:
    """BG-31, in the XML Schema's order."""
    standard = _checked_identifier(line.standard_item_id, "BT-157")
    if standard is not None:
        value, scheme = _identifier_parts(standard, "BG-31", "a standard identifier", "BT-157")
        _put_text(product, "ram:GlobalID", value, "BT-157", schemeID=scheme)
    _put_text(product, "ram:SellerAssignedID", line.seller_item_id, "BT-155")
    _put_text(product, "ram:BuyerAssignedID", line.buyer_item_id, "BT-156")
    _put_text(product, "ram:Name", line.item_name, "BT-153")
    _put_text(product, "ram:Description", line.item_description, "BT-154")
    for attribute in _group(line.item_attributes, ItemAttribute, "BG-32", "an item attribute"):
        characteristic = SubElement(product, "ram:ApplicableProductCharacteristic")
        _put_text(characteristic, "ram:Description", attribute.name, "BT-160")
        _put_text(characteristic, "ram:Value", attribute.value, "BT-161")
    for classification in _group(line.item_classifications, ItemClassification, "BT-158"):
        value, scheme = _identifier_parts(
            classification, "BG-31", "an item classification", "BT-158"
        )
        _put_text(
            SubElement(product, "ram:DesignatedProductClassification"),
            "ram:ClassCode",
            value,
            "BT-158",
            listID=scheme,
            listVersionID=_checked_text(classification.scheme_version, "BT-158-2"),
        )
    _put_text(product, "ram:OriginTradeCountry/ram:ID", line.item_country_of_origin, "BT-159")


def _write_price(agreement: Element, line: InvoiceLine) -> None:
    """BG-29: the gross price with its discount, then the net price, the base quantity in both,
    so that both prices are for the same quantity (REQ-004-PRS-F012)."""
    if line.price_discount is not None and line.gross_price is None:
        raise InvoiceWriteError("BT-147 needs the item gross price (BT-148), which is missing")
    if line.base_quantity_unit_code is not None and line.base_quantity is None:
        raise InvoiceWriteError(
            "BT-150 needs the item price base quantity (BT-149), which is missing"
        )
    unit = _checked_text(line.base_quantity_unit_code, "BT-150")
    if line.gross_price is not None:
        gross = SubElement(agreement, "ram:GrossPriceProductTradePrice")
        _put_amount(gross, "ram:ChargeAmount", line.gross_price, "BT-148")
        _put_amount(gross, "ram:BasisQuantity", line.base_quantity, "BT-149", unitCode=unit)
        if line.price_discount is not None:
            allowance = SubElement(gross, "ram:AppliedTradeAllowanceCharge")
            _leaf(allowance, "ram:ChargeIndicator/udt:Indicator", ALLOWANCE.indicator, {})
            _put_amount(allowance, "ram:ActualAmount", line.price_discount, "BT-147")
    net = SubElement(agreement, "ram:NetPriceProductTradePrice")
    _put_amount(net, "ram:ChargeAmount", line.net_price, "BT-146")
    _put_amount(net, "ram:BasisQuantity", line.base_quantity, "BT-149", unitCode=unit)


def _checked_group[T](value: object, kind: type[T], group: str, holds: str) -> T | None:
    """A group the model holds once, of its class and holding a term; the model's static types
    aren't checked at run time."""
    if value is None:
        return None
    if not isinstance(value, kind):
        raise InvoiceWriteError(f"{group} is not a {kind.__name__}: {quoted(value)}")
    if value == kind():
        raise InvoiceWriteError(f"{group} holds {holds} without any term")
    return value


def _group[T](values: object, kind: type[T], group: str, holds: str | None = None) -> list[T]:
    """A group the model holds any number of, a tuple of its class; the model's static types
    aren't checked at run time, so a caller may pass anything. With `holds`, each must hold a
    term."""
    if not isinstance(values, tuple):
        raise InvoiceWriteError(f"{group} is not a tuple of {kind.__name__}: {quoted(values)}")
    items: list[T] = []
    for entry, value in enumerate(cast(tuple[object, ...], values), start=1):
        if not isinstance(value, kind):
            raise InvoiceWriteError(
                f"{group} holds something other than {kind.__name__} as its entry {entry}:"
                f" {quoted(value)}"
            )
        if holds is not None and value == kind():
            raise InvoiceWriteError(f"{group} holds {holds} without any term as its entry {entry}")
        items.append(value)
    return items


def _checked_date(value: object, term: str) -> date | None:
    if value is not None and (not isinstance(value, date) or isinstance(value, datetime)):
        raise InvoiceWriteError(f"{term} is not a date: {quoted(value)}")
    return value


def _checked_text(value: object, term: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvoiceWriteError(f"{term} is not a str: {quoted(value)}")
    if not value:
        raise InvoiceWriteError(f"{term} is empty; a missing term is None")
    if value != value.strip(XML_WHITESPACE):
        raise InvoiceWriteError(f"{term} has whitespace around it: {quoted(value)}")
    if (character := _NOT_XML.search(value)) is not None:
        raise InvoiceWriteError(
            f"{term} holds a character XML doesn't allow, {character[0]!r}: {quoted(value)}"
        )
    return value


def _put_text(
    parent: Element, path: str, value: object, term: str, **attributes: str | None
) -> None:
    _leaf(parent, path, _checked_text(value, term), attributes)


def _put_amount(
    parent: Element, path: str, value: object, term: str, **attributes: str | None
) -> None:
    """A number in plain notation with the digits the model holds: 1E+2 is 100, 10.50 stays
    10.50."""
    if value is None:
        return
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InvoiceWriteError(f"{term} is not a finite Decimal: {quoted(value)}")
    digits, exponent = len(value.as_tuple().digits), int(value.as_tuple().exponent)
    if value.is_zero():
        digits, exponent = 1, min(exponent, 0)  # 0E+2000 is written 0
    if max(digits + exponent, digits, 1 - exponent) > _MAX_DIGITS:  # 0.5 is written with its 0
        raise InvoiceWriteError(
            f"{term} has more than {_MAX_DIGITS:,} digits in plain notation: {quoted(value)}"
        )
    _leaf(parent, path, format(value, "f"), attributes)


def _put_date(
    parent: Element,
    path: str,
    value: object,
    term: str,
    data_type: str = "udt",
    element: str = "DateTimeString",
) -> None:
    """A date as `DateTimeString`, or `DateString` where the XML Schema wants a date without a
    time, with `format="102"`, of the unqualified data type or, where the XML Schema wants it,
    the qualified one (`qdt`)."""
    value = _checked_date(value, term)
    if value is None:
        return
    text = f"{value.year:04}{value.month:02}{value.day:02}"
    _leaf(parent, f"{path}/{data_type}:{element}", text, {"format": "102"})


def _leaf(parent: Element, path: str, text: str | None, attributes: dict[str, str | None]) -> None:
    if text is None:
        return
    element = parent
    for tag in path.split("/"):
        element = SubElement(element, tag)
    element.text = text
    for name, value in attributes.items():
        if value is not None:
            element.set(name, value)


def _remove_empty(element: Element) -> None:
    for child in list(element):
        _remove_empty(child)
        if child.tag not in _REQUIRED and len(child) == 0 and child.text is None:
            element.remove(child)
