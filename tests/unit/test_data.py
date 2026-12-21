"""The model as data and back (REQ-001-PRS-F009)."""

import dataclasses
import decimal
import json
import types
import typing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from haflinger import (
    Attachment,
    Contact,
    Invoice,
    InvoiceLine,
    InvoiceReadError,
    InvoiceWriteError,
    Party,
    Period,
    SupportingDocument,
    Totals,
    _data,
    invoice_from_data,
    invoice_to_data,
    read_invoice,
)

ROOT = Path(__file__).resolve().parents[2]
KOSIT_SUITE = ROOT / "tests/data/kosit-testsuite/instances"


def through_json(data: dict[str, object]) -> object:
    return json.loads(json.dumps(data))


def assert_round_trip(invoice: Invoice) -> None:
    data = invoice_to_data(invoice)
    back = invoice_from_data(through_json(data))
    assert back == invoice
    assert back.syntax == invoice.syntax
    # Equality compares numbers by value; the data compares their digits.
    assert invoice_to_data(back) == data


# REQ-001-D015, REQ-001-D058
@pytest.mark.parametrize("path", sorted(KOSIT_SUITE.rglob("*.xml")), ids=lambda path: path.name)
def test_every_kosit_test_file_comes_back_the_same(path: Path) -> None:
    assert_round_trip(read_invoice(path.read_bytes()).invoice)


def sample(hint: object) -> object:
    """A present value of a field's type, with every field of a group present."""
    if isinstance(hint, typing.TypeAliasType):
        return sample(hint.__value__)
    if typing.get_origin(hint) is tuple:
        group = typing.get_args(hint)[0]
        return (sample(group), sample(group))
    if isinstance(hint, types.UnionType):
        (inner,) = (arg for arg in typing.get_args(hint) if arg is not type(None))
        return sample(inner)
    if typing.get_origin(hint) is typing.Literal:
        return typing.get_args(hint)[-1]
    if dataclasses.is_dataclass(hint) and isinstance(hint, type):
        hints = typing.get_type_hints(hint)
        return hint(**{field.name: sample(hints[field.name]) for field in dataclasses.fields(hint)})
    assert hint in (str, Decimal, date, bytes), hint
    return {str: "x", Decimal: Decimal("-1.50E+3"), date: date(2026, 2, 28), bytes: b"\0\xff"}[
        typing.cast(type, hint)
    ]


FULL = typing.cast(Invoice, sample(Invoice))


# REQ-001-D059
def test_a_model_with_every_field_present_comes_back_the_same() -> None:
    assert FULL.syntax == "ubl"
    assert_round_trip(FULL)


# REQ-001-D060
def test_numbers_are_written_alike_whatever_the_decimal_context() -> None:
    data = invoice_to_data(FULL)
    with decimal.localcontext() as context:
        context.capitals = 0
        assert invoice_to_data(FULL) == data
        assert invoice_from_data(data) == FULL


# REQ-001-D056, REQ-001-D057
def test_the_data_has_the_model_s_shape() -> None:
    invoice = Invoice(
        number="R-1",
        issue_date=date(2026, 12, 6),
        seller=Party(name="Example GmbH", contact=Contact(email="info@example.com")),
        totals=Totals(amount_due=Decimal("119.00")),
        lines=(InvoiceLine(id="1", net_amount=Decimal("1E+2")),),
        supporting_documents=(
            SupportingDocument(
                reference="A", attachment=Attachment(content=b"%PDF", filename="a.pdf")
            ),
        ),
        syntax="cii",
    )
    assert invoice_to_data(invoice) == {
        "number": "R-1",
        "issue_date": "2026-12-06",
        "seller": {"name": "Example GmbH", "contact": {"email": "info@example.com"}},
        "totals": {"amount_due": "119.00"},
        "lines": [{"id": "1", "net_amount": "1E+2"}],
        "supporting_documents": [
            {"reference": "A", "attachment": {"content": "JVBERg==", "filename": "a.pdf"}}
        ],
        "syntax": "cii",
    }
    assert "edition" not in invoice_to_data(Invoice(specification_id="urn:cen.eu:en16931:2017"))


# REQ-001-D061
def test_contents_can_be_left_out() -> None:
    data = invoice_to_data(FULL, contents="omit")
    back = invoice_from_data(through_json(data))
    documents = back.supporting_documents
    assert [document.attachment for document in documents] == [
        dataclasses.replace(attachment, content=None)
        for attachment in (document.attachment for document in FULL.supporting_documents)
        if attachment is not None
    ]
    assert back == dataclasses.replace(FULL, supporting_documents=documents)


# REQ-001-D062, REQ-001-D063
def test_a_group_without_a_present_term_comes_back_as_none() -> None:
    invoice = Invoice(
        seller=Party(contact=Contact()),
        buyer=Party(),
        invoicing_period=Period(),
        supporting_documents=(
            SupportingDocument(reference="A", attachment=Attachment(content=b"x")),
        ),
        lines=(InvoiceLine(), InvoiceLine(period=Period())),
    )
    data = invoice_to_data(invoice, contents="omit")
    assert data == {"supporting_documents": [{"reference": "A"}], "lines": [{}, {}]}
    assert invoice_from_data(data) == Invoice(
        supporting_documents=(SupportingDocument(reference="A"),),
        lines=(InvoiceLine(), InvoiceLine()),
    )


class SubDecimal(Decimal):
    def __str__(self) -> str:
        return "x"


class SubStr(str):
    __slots__ = ()


@dataclasses.dataclass(frozen=True, kw_only=True)
class SubParty(Party):
    crm_id: str | None = None


# REQ-001-D064, REQ-001-D065
@pytest.mark.parametrize(
    ("invoice", "path"),
    [
        (Invoice(totals=Totals(amount_due=1.5)), "totals.amount_due"),  # pyright: ignore[reportArgumentType]
        (Invoice(totals=Totals(amount_due=Decimal("NaN"))), "totals.amount_due"),
        (Invoice(totals=Totals(amount_due=Decimal("-Infinity"))), "totals.amount_due"),
        (Invoice(issue_date=datetime(2026, 12, 6)), "issue_date"),
        (Invoice(lines=[InvoiceLine()]), "lines"),  # pyright: ignore[reportArgumentType]
        (Invoice(lines=(InvoiceLine(id=1),)), "lines[0].id"),  # pyright: ignore[reportArgumentType]
        (Invoice(seller=Contact()), "seller"),  # pyright: ignore[reportArgumentType]
        (Invoice(seller=SubParty(crm_id="7")), "seller"),
        (Invoice(totals=Totals(amount_due=SubDecimal("1"))), "totals.amount_due"),
        (Invoice(number=SubStr("R-1")), "number"),
        (Invoice(syntax="xml"), "syntax"),  # pyright: ignore[reportArgumentType]
    ],
)
def test_writing_refuses_a_value_of_another_type(invoice: Invoice, path: str) -> None:
    with pytest.raises(InvoiceWriteError, match=rf"^{path.replace('[', r'\[')}: "):
        invoice_to_data(invoice)


@dataclasses.dataclass(frozen=True, kw_only=True)
class SubInvoice(Invoice):
    pass


# REQ-001-D066, REQ-001-D067
def test_writing_refuses_what_isn_t_an_invoice_or_an_unknown_contents() -> None:
    for invoice in (Party(), SubInvoice()):
        with pytest.raises(InvoiceWriteError, match=r"^the invoice: .*, not Invoice$"):
            invoice_to_data(invoice)  # pyright: ignore[reportArgumentType]
    with pytest.raises(InvoiceWriteError, match="contents"):
        invoice_to_data(Invoice(), contents="size")  # pyright: ignore[reportArgumentType]


LINES = [{"id": "1"}, {"id": "2", "net_amount": "1.50"}]


def with_line_amount(value: object) -> dict[str, object]:
    return {"lines": [LINES[0], {"id": "2", "net_amount": value}]}


# REQ-001-D069, REQ-001-D070, REQ-001-D071, REQ-001-D072, REQ-001-D073, REQ-001-D074, REQ-001-D075,
# REQ-001-D076, REQ-001-D077
@pytest.mark.parametrize(
    ("data", "path"),
    [
        *(
            (with_line_amount(value), "lines[1].net_amount")
            for value in (
                1.5,
                2,
                "1e2",
                "1_000",
                " 1",
                "1 ",
                "+1",
                ".5",
                "1.",
                "NaN",
                "Infinity",
                "01",
                "-0.5E-7",
                "1.0E+00",
            )
        ),
        ({"totals": {"amount_due": "1E+99999999999999999999"}}, "totals.amount_due"),
        *(({"issue_date": value}, "issue_date") for value in ("2026-02-30", "20260101")),
        ({"issue_date": "2026-12-06T10:00:00"}, "issue_date"),
        ({"issue_date": "2026-W49-7"}, "issue_date"),
        ({"number": None}, "number"),
        ({"number": 1}, "number"),
        ({"number": SubStr("R-1")}, "number"),
        ({"syntax": SubStr("cii")}, "syntax"),
        ({"seller": None}, "seller"),
        ({"payment_instructions": {}}, "payment_instructions"),
        ({"seller": {"identifiers": []}}, "seller.identifiers"),
        ({"lines": []}, "lines"),
        ({"seller": "Example GmbH"}, "seller"),
        ({"seller": {"contact": {"email": ["a"]}}}, "seller.contact.email"),
        ({"seller": {"nmae": "Example GmbH"}}, "seller.nmae"),
        ({"edition": "2017"}, "edition"),
        ({"lines": {"id": "1"}}, "lines"),
        ({"lines": None}, "lines"),
        ({"lines": [LINES[0], "2"]}, "lines[1]"),
        ({"syntax": "xml"}, "syntax"),
        *(
            (
                {"supporting_documents": [{"attachment": {"content": value}}]},
                "supporting_documents[0].attachment.content",
            )
            for value in ("ä", "QR==", "JVBER g==", "JVBERg", "JVBERg=\n=", "%PDF", b"%PDF")
        ),
    ],
)
def test_reading_refuses_another_form_naming_the_path(data: object, path: str) -> None:
    with pytest.raises(InvoiceReadError, match=rf"^{path.replace('[', r'\[')}: "):
        invoice_from_data(data)


# REQ-001-D068
@pytest.mark.parametrize("data", [None, [], "{}", {1: "x"}])
def test_reading_refuses_what_isn_t_an_object_of_terms(data: object) -> None:
    with pytest.raises(InvoiceReadError):
        invoice_from_data(data)


def test_reading_takes_what_writing_gives() -> None:
    invoice = invoice_from_data(with_line_amount("-5E-8"))
    assert str(invoice.lines[1].net_amount) == "-5E-8"
    assert invoice_from_data({"issue_date": "2026-02-28"}).issue_date == date(2026, 2, 28)


def test_a_field_of_a_type_without_a_data_form_is_named() -> None:
    @dataclasses.dataclass(frozen=True)
    class Codes:
        codes: tuple[str, ...] = ()

    @dataclasses.dataclass(frozen=True)
    class Count:
        count: int = 0

    for group, name in ((Codes, "codes"), (Count, "count")):
        with pytest.raises(TypeError, match=rf"^{name}: no data form"):
            _data._fields(group)  # pyright: ignore[reportPrivateUsage]


# REQ-001-D072
def test_an_exponent_beyond_decimal_is_refused_without_its_trap() -> None:
    with decimal.localcontext() as context:
        context.traps[decimal.InvalidOperation] = False
        with pytest.raises(InvoiceReadError, match=r"^totals\.amount_due: "):
            invoice_from_data({"totals": {"amount_due": "1E+99999999999999999999"}})
