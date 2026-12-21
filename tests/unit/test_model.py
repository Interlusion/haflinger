"""The model of EN 16931 business terms.

REQ-001-PRS-F001, REQ-001-PRS-F002, REQ-001-PRS-F003, and credit notes (REQ-001-PRS-F007).
"""

import dataclasses
import re
import typing
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

import pytest

from haflinger import _model, is_credit_note, read_invoice
from haflinger._model import Attachment, Invoice, Party, SupportingDocument, Totals

ROOT = Path(__file__).resolve().parents[2]
REQ_001 = ROOT / "docs/specs/req-001-core.md"
REQ_002 = ROOT / "docs/specs/req-002-conformance.md"
KOSIT_SUITE = ROOT / "tests/data/kosit-testsuite/instances"

CII_BT_24 = (
    "{urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100}ExchangedDocumentContext/"
    "{urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100}"
    "GuidelineSpecifiedDocumentContextParameter/"
    "{urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100}ID"
)
UBL_BT_24 = "{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CustomizationID"


def spec_section(path: Path, heading: str) -> str:
    text = path.read_text(encoding="utf-8")
    start = text.index(f"#### {heading}")
    end = text.index("\n#### ", start + 1)
    return text[start:end]


def spec_fields() -> dict[str, set[str]]:
    """The model's fields by class, as REQ-001-PRS-F001's table names them."""
    fields: dict[str, set[str]] = {}
    for row in spec_section(REQ_001, "REQ-001-PRS-F001").splitlines():
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        match = re.fullmatch(r"`(\w+)\.(\w+)`", cells[0]) if len(cells) == 4 else None
        if match is None:
            continue
        cls, name = match.groups()
        fields.setdefault(cls, set()).add(name)
        # A group whose terms the row names inline, such as BG-1's.
        inline = re.findall(r"`(\w+)`", cells[2])
        if inline:
            element = typing.get_args(typing.get_type_hints(getattr(_model, cls))[name])[0]
            fields.setdefault(element.__name__, set()).update(inline)
    return fields


def specification_ids() -> list[str]:
    """Every BT-24 of REQ-002-PRS-F003's table, alternative spellings included."""
    ids: list[str] = []
    for row in spec_section(REQ_002, "REQ-002-PRS-F003").splitlines():
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        if len(cells) == 5 and cells[1].startswith("`"):
            ids += re.findall(r"`([^`]+)`", cells[1] + cells[2])
    return ids


# REQ-001-D001
def test_fields_match_req_001() -> None:
    expected = spec_fields()
    expected["Invoice"] |= {"syntax"}
    actual = {cls: {f.name for f in dataclasses.fields(getattr(_model, cls))} for cls in expected}
    assert actual == expected
    properties = {n for n, value in vars(Invoice).items() if isinstance(value, property)}
    assert properties == {"edition"}


@pytest.mark.parametrize("cls", sorted(spec_fields()))
def test_each_fields_type_can_be_inspected(cls: str) -> None:
    """A field named like a type, such as `Delivery.date`, doesn't hide that type."""
    hints = typing.get_type_hints(getattr(_model, cls))
    assert set(hints) >= {f.name for f in dataclasses.fields(getattr(_model, cls))}


# REQ-001-D002
@pytest.mark.parametrize("cls", sorted(spec_fields()))
def test_missing_terms_are_none_and_missing_groups_empty(cls: str) -> None:
    group = getattr(_model, cls)
    built = group()
    for name, hint in typing.get_type_hints(group).items():
        assert getattr(built, name) == (() if typing.get_origin(hint) is tuple else None), name


# REQ-001-D004
def test_invoices_compare_equal_whatever_their_syntax() -> None:
    cii = Invoice(number="1", seller=Party(name="Example GmbH"), syntax="cii")
    ubl = Invoice(number="1", seller=Party(name="Example GmbH"), syntax="ubl")
    assert cii == ubl
    assert hash(cii) == hash(ubl)
    assert cii.syntax != ubl.syntax


# REQ-001-D007, REQ-001-D008
def test_an_attachment_compares_by_its_bytes_and_shows_no_content() -> None:
    """Its `repr` gives its size, media type and file name, so that a model in a log or a failing
    test stays readable (ADR-011)."""
    pdf = b"%PDF-1.7\n" * 1000
    attachment = Attachment(content=pdf, mime_code="application/pdf", filename="a-1.pdf")
    assert attachment == Attachment(
        content=bytes(pdf), mime_code="application/pdf", filename="a-1.pdf"
    )
    assert attachment != dataclasses.replace(attachment, content=pdf + b"\n")
    assert repr(attachment) == (
        "Attachment(content=<9,000 bytes>, mime_code='application/pdf', filename='a-1.pdf')"
    )
    assert "%PDF" not in repr(SupportingDocument(reference="A-1", attachment=attachment))
    assert repr(Attachment()) == "Attachment(content=None, mime_code=None, filename=None)"
    # A caller's mistake, which writing refuses (REQ-004-PRS-F001): its type, not its content.
    text = Attachment(content="JVBERi0x")  # pyright: ignore[reportArgumentType]
    assert repr(text) == "Attachment(content=<str>, mime_code=None, filename=None)"


# REQ-001-D005
def test_a_model_built_in_code_has_no_syntax() -> None:
    assert Invoice(number="1").syntax is None


# REQ-001-D006
def test_numbers_compare_by_value() -> None:
    a = Invoice(totals=Totals(amount_due=Decimal("10.50")))
    b = Invoice(totals=Totals(amount_due=Decimal("10.5")))
    assert a == b


# REQ-001-D009
@pytest.mark.parametrize("specification_id", specification_ids())
def test_every_supported_profile_names_2017(specification_id: str) -> None:
    assert Invoice(specification_id=specification_id).edition == "2017"


# REQ-001-D011, REQ-001-D012, REQ-001-D013
@pytest.mark.parametrize(
    ("specification_id", "edition"),
    [
        ("urn:cen.eu:en16931:2026", "2026"),
        ("urn:cen.eu:en16931:2017#compliant#urn:fdc:peppol.eu:2017:poacc:billing:3.0", "2017"),
        (None, None),
        ("urn:example:other", None),
        ("urn:cen.eu:en16931:", None),
        ("urn:cen.eu:en16931:20171", None),
        ("urn:cen.eu:en16931:٢٠١٧", None),
    ],
)
def test_edition_follows_from_bt_24(specification_id: str | None, edition: str | None) -> None:
    assert Invoice(specification_id=specification_id).edition == edition


# REQ-001-D014
def test_edition_is_not_set_on_its_own() -> None:
    invoice = Invoice()
    with pytest.raises(AttributeError):
        invoice.edition = "2017"  # pyright: ignore[reportAttributeAccessIssue]
    assert "edition" not in {f.name for f in dataclasses.fields(Invoice)}


# REQ-001-D010
@pytest.mark.parametrize("path", sorted(KOSIT_SUITE.rglob("*.xml")), ids=lambda path: path.name)
def test_every_kosit_test_file_names_2017(path: Path) -> None:
    root = ET.parse(path).getroot()  # noqa: S314 (a vendored official file, not outside input)
    element = root.find(CII_BT_24 if path.stem.endswith("uncefact") else UBL_BT_24)
    assert element is not None
    assert Invoice(specification_id=(element.text or "").strip()).edition == "2017"


# REQ-001-PRS-F007: credit notes, by the type code

CREDIT_NOTE_CODES = (
    *("81", "83", "261", "262", "296", "308", "381"),
    *("396", "420", "458", "502", "503", "532"),
)
CEN_UBL_RULES = (
    ROOT / "src/haflinger/artefacts/kosit-validator-xrechnung/resources/ubl/2.1/xsl"
    "/EN16931-UBL-validation.xsl"
)


# REQ-001-D038
@pytest.mark.parametrize("code", CREDIT_NOTE_CODES)
def test_a_credit_notes_type_code_is_one(code: str) -> None:
    assert is_credit_note(code)


# REQ-001-D039
@pytest.mark.parametrize("code", ["380", "384", "389", " 381", "", None])
def test_any_other_type_code_is_none(code: str | None) -> None:
    assert not is_credit_note(code)


# REQ-001-D040
def test_the_codes_are_the_bundled_rules() -> None:
    """BR-CL-01's list for a UBL credit note's type code is the one `is_credit_note` uses and
    this test's, in any order, so that an update of CEN's rules that changes it fails here."""
    listed = re.findall(
        r"self::cbc:CreditNoteTypeCode and \(\(not\(contains\(normalize-space\(\.\), ' '\)\)"
        r" and contains\('([ 0-9]+)'",
        CEN_UBL_RULES.read_text(encoding="utf-8"),
    )
    assert listed
    assert {frozenset(codes.split()) for codes in listed} == {_model.CREDIT_NOTE_CODES}
    assert frozenset(CREDIT_NOTE_CODES) == _model.CREDIT_NOTE_CODES


# REQ-001-D041
def test_a_credit_note_read_is_one_and_an_invoice_isnt() -> None:
    note = ROOT / "tests/data/cen-en16931/ubl/examples/ubl-tc434-creditnote1.xml"
    invoice = KOSIT_SUITE / "standard/01.01a-INVOICE_uncefact.xml"
    assert is_credit_note(read_invoice(note.read_bytes()).invoice.type_code)
    assert not is_credit_note(read_invoice(invoice.read_bytes()).invoice.type_code)
