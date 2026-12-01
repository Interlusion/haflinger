"""Findings and refusals name their term, for every term of the KoSIT suite's standard cases
(REQ-001-PRS-F005): the terms are those REQ-001-PRS-F001's table gives the model's fields."""

import dataclasses
import re
import typing
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from lxml import etree

from haflinger import TARGET_PROFILES, Invoice, InvoiceWriteError, _model, read_invoice, write_cii
from haflinger._xml import XML_WHITESPACE

ROOT = Path(__file__).resolve().parents[2]
FILES = sorted((ROOT / "tests/data/kosit-testsuite/instances/standard").glob("*.xml"))
REQ_001 = ROOT / "docs/specs/req-001-core.md"
# A term by itself, so that `XXBT-147XX` names none.
TERM = re.compile(r"\bB[TG]-\d+(?:-\d+)?\b")
# A refusal of a line's term starts with the line: its position and its BT-126, where it has one.
LINE = re.compile(r"invoice line (\d+)(?: \(BT-126 .*?\))?: ")
# Codes that select VAT and give no term of the model; with an element inside, they still
# select it: `cac:TaxScheme/cbc:ID` and the type code of a tax.
SELECTING = {
    ("TaxScheme", "ID"),
    ("ApplicableTradeTax", "TypeCode"),
    ("CategoryTradeTax", "TypeCode"),
}

type Field = tuple[str, str]
# The fields from the invoice down to one, each of its class and its name.
type Chain = tuple[Field, ...]


def _group(cls: str, name: str) -> str | None:
    """The class of the group a field holds, alone or in a tuple."""
    hint = typing.get_type_hints(getattr(_model, cls))[name]
    for arg in (hint, *typing.get_args(hint)):
        for candidate in (arg, *typing.get_args(arg)):
            if isinstance(candidate, type) and dataclasses.is_dataclass(candidate):
                return candidate.__name__
    return None


def _table() -> tuple[dict[Field, set[str]], dict[tuple[Field, str], set[str]]]:
    """The terms REQ-001-PRS-F001's table gives each field of its rows, and those it gives
    inline, as `name` BT-59, each field of the group a row's field holds: by that field, so
    that a charge's amount is BT-99 and an allowance's BT-92. An inline field's terms are those
    before the prose about it, which may name a further group, as `(BG-12, …)`."""
    text = REQ_001.read_text(encoding="utf-8")
    start = text.index("#### REQ-001-PRS-F001")
    rows: dict[Field, set[str]] = {}
    inline: dict[tuple[Field, str], set[str]] = {}
    for row in text[start : text.index("\n#### ", start + 1)].splitlines():
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        match = re.fullmatch(r"`(\w+)\.(\w+)`", cells[0]) if len(cells) == 4 else None
        if match is None:
            continue
        field = cast(Field, match.groups())
        rows.setdefault(field, set()).update(TERM.findall(f"{cells[1]} {cells[2]}"))
        parts = re.split(r"`(\w+)`", cells[2])
        if _group(*field) is None:
            continue
        for name, segment in zip(parts[1::2], parts[2::2], strict=True):
            inline.setdefault((field, name), set()).update(TERM.findall(segment.split("(")[0]))
    return rows, inline


ROWS, INLINE = _table()


def _terms(chain: Chain) -> set[str]:
    """The terms of the nearest field, from the field itself up, that the table gives terms;
    an identifier's value and scheme are the term's that holds it."""
    for depth in range(len(chain), 0, -1):
        field = chain[depth - 1]
        if field[0] == "Identifier":
            continue
        terms = (
            INLINE.get((chain[depth - 2], field[1]), set[str]()) if depth > 1 else set[str]()
        ) or (ROWS.get(field, set[str]()))
        if terms:
            return terms
    return set()


def test_the_table_gives_the_terms() -> None:
    assert ROWS[("Invoice", "number")] == {"BT-1"}
    assert INLINE[(("Invoice", "charges"), "amount")] == {"BT-99"}
    assert INLINE[(("Invoice", "tax_representative"), "vat_id")] == {"BT-63"}
    assert _terms((("Invoice", "payee"), ("Payee", "identifier"), ("Identifier", "value"))) == {
        "BT-60",
        "BT-60-1",
    }


def _items(value: object) -> tuple[object, ...] | None:
    return cast(tuple[object, ...], value) if isinstance(value, tuple) else None


def _chains(value: object, chain: Chain) -> set[Chain]:
    """The chains of every field within a group, the groups within it too."""
    found: set[Chain] = set()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        for field in dataclasses.fields(value):
            here = (*chain, (type(value).__name__, field.name))
            found |= {here} | _chains(getattr(value, field.name), here)
    else:
        for item in _items(value) or ():
            found |= _chains(item, chain)
    return found


def _changed(before: object, after: object, chain: Chain = ()) -> set[Chain]:
    """The fields whose values differ, with every field within a group that differs as a
    whole."""
    changed: set[Chain] = set()
    assert dataclasses.is_dataclass(before)
    for field in dataclasses.fields(before):
        old: object = getattr(before, field.name)
        new: object = getattr(after, field.name)
        if old == new:
            continue
        here = (*chain, (type(before).__name__, field.name))
        if dataclasses.is_dataclass(old) and type(old) is type(new):
            changed |= _changed(old, new, here)
            continue
        olds, news = _items(old), _items(new)
        if olds is None or news is None or len(olds) != len(news):
            changed |= {here} | _chains(old, here) | _chains(new, here)
            continue
        for a, b in zip(olds, news, strict=True):
            if a == b:
                continue
            if dataclasses.is_dataclass(a) and type(a) is type(b):
                changed |= _changed(a, b, here)
            else:
                changed |= {here} | _chains(a, here) | _chains(b, here)
    return changed


def _named(text: str) -> set[str]:
    """The terms a finding's text or a reason names before what it says of them, after the
    line a reason starts with."""
    return set(TERM.findall(LINE.sub("", text, count=1).split(" is ")[0]))


def _read(tree: etree._Element) -> tuple[Invoice, set[str], set[str]]:  # pyright: ignore[reportPrivateUsage]
    """The model read from the tree, the terms its `HAFL-VALUE` findings name, and every term
    any of its findings names."""
    result = read_invoice(etree.tostring(tree, xml_declaration=True, encoding="UTF-8"))
    named = {
        term
        for finding in result.findings
        if finding.rule == "HAFL-VALUE"
        for term in _named(finding.text)
    }
    return result.invoice, named, {term for f in result.findings for term in TERM.findall(f.text)}


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_a_value_holding_an_element_names_its_term(path: Path) -> None:
    """Each value that is read, as other text in its element reads otherwise, gets a
    `HAFL-VALUE` finding naming a term of the fields its text gives, once it holds an element
    after its text (REQ-003-PRS-F002); the same value may still come from another element."""
    tree = etree.fromstring(path.read_bytes())
    before, named_before, mentioned_before = _read(tree)
    checked = 0
    unnamed: list[str] = []
    for element in tree.iter():
        text = element.text or ""
        if not isinstance(element.tag, str) or len(element) or not text.strip(XML_WHITESPACE):
            continue
        parent = element.getparent()
        assert parent is not None
        if (etree.QName(parent).localname, etree.QName(element).localname) in SELECTING:
            continue
        element.text = f"{text}1"
        other, _, mentioned = _read(tree)
        element.text = text
        gives = _changed(before, other)
        if not gives:
            continue
        checked += 1
        element.append(etree.Element("b"))
        after, named, _ = _read(tree)
        element.remove(element[-1])
        # The terms of the fields the text gives, and those the findings on the other text
        # name, as for a second payment means, whose code (BT-81) decides where its account goes.
        expected = {term for chain in gives | _changed(before, after) for term in _terms(chain)}
        expected |= mentioned - mentioned_before
        if not (named - named_before) & expected:
            unnamed.append(f"{tree.getroottree().getpath(element)}: {sorted(named)}")
    assert checked > 0
    assert unnamed == []


def _set(group: object, path: tuple[str | int, ...], value: object) -> object:
    """`group` with the field at `path`, of names and positions in tuples, set to `value`."""
    name, *rest = path
    assert isinstance(name, str)
    assert dataclasses.is_dataclass(group)
    assert not isinstance(group, type)
    if not rest:
        return dataclasses.replace(group, **{name: value})
    child = _items(getattr(group, name))
    if child is None:
        return dataclasses.replace(group, **{name: _set(getattr(group, name), tuple(rest), value)})
    index, *below = rest
    assert isinstance(index, int)
    item = _set(child[index], tuple(below), value) if below else value
    return dataclasses.replace(group, **{name: (*child[:index], item, *child[index + 1 :])})


def _paths(
    group: object, path: tuple[str | int, ...] = (), chain: Chain = ()
) -> Iterator[tuple[tuple[str | int, ...], Chain]]:
    """Each field of the groups that hold a value, and each entry of a tuple, by its path and
    its chain."""
    assert dataclasses.is_dataclass(group)
    for field in dataclasses.fields(group):
        value: object = getattr(group, field.name)
        here, linked = (*path, field.name), (*chain, (type(group).__name__, field.name))
        yield here, linked
        if dataclasses.is_dataclass(value):
            yield from _paths(value, here, linked)
        for index, item in enumerate(_items(value) or ()):
            yield (*here, index), linked
            if dataclasses.is_dataclass(item):
                yield from _paths(item, (*here, index), linked)


class _Wrong:
    """A value of no type the model takes."""


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_a_value_of_the_wrong_type_is_refused_naming_its_term(path: Path) -> None:
    """Each field, and each entry of a tuple, given a value of no type the model takes, is
    refused (REQ-004-PRS-F001), the reason naming its term, or for an identifier's value or
    scheme the term holding it, and for a line's term starting with the line."""
    invoice = read_invoice(path.read_bytes()).invoice
    model = dataclasses.replace(invoice, specification_id=TARGET_PROFILES[0])
    checked = 0
    unnamed: list[str] = []
    for field_path, chain in _paths(model):
        expected = _terms(chain)
        if not expected:
            continue
        checked += 1
        try:
            write_cii(cast(Invoice, _set(model, field_path, _Wrong())))
        except InvoiceWriteError as error:
            reason = str(error)
            line = field_path[1] if field_path[0] == "lines" and len(field_path) > 2 else None
            at_line = line is None or reason.startswith(f"invoice line {cast(int, line) + 1}")
            if at_line and _named(reason) & expected:
                continue
            unnamed.append(f"{field_path}: {reason}")
        else:
            unnamed.append(f"{field_path}: written")
    assert checked > 0
    assert unnamed == []
