"""Findings and refusals name their term, for every term of the KoSIT suite's standard cases
(REQ-001-PRS-F005): the terms are those REQ-001-PRS-F001's table gives the model's fields."""

import dataclasses
import functools
import re
import typing
from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path
from typing import cast

import pytest
from lxml import etree

from haflinger import (
    TARGET_PROFILES,
    Invoice,
    InvoiceReadError,
    InvoiceWriteError,
    _model,
    read_invoice,
    write_cii,
)
from haflinger._xml import XML_WHITESPACE

ROOT = Path(__file__).resolve().parents[2]
FILES = sorted((ROOT / "tests/data/kosit-testsuite/instances/standard").glob("*.xml"))
REQ_001 = ROOT / "docs/specs/req-001-core.md"
# A term by itself, so that `XXBT-147XX` names none.
TERM = re.compile(r"\bB[TG]-(?:X-)?\d+(?:-\d+)?\b")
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
    """The model read from the tree, the texts of its `HAFL-VALUE` findings, and every term any
    of its findings names."""
    result = read_invoice(etree.tostring(tree, xml_declaration=True, encoding="UTF-8"))
    values = {finding.text for finding in result.findings if finding.rule == "HAFL-VALUE"}
    return result.invoice, values, {term for f in result.findings for term in TERM.findall(f.text)}


def _selecting(element: etree._Element) -> bool:  # pyright: ignore[reportPrivateUsage]
    parent = element.getparent()
    return (
        parent is not None
        and (etree.QName(parent).localname, etree.QName(element).localname) in SELECTING
    )


@functools.cache
def _given(path: Path) -> tuple[tuple[int, frozenset[Chain], frozenset[str]], ...]:
    """Each element of the file holding a value that is read, as other text in it reads
    otherwise, by its position in the tree's order, with the fields the text gives and the terms
    the findings on the other text name, as for a second payment means, whose code (BT-81)
    decides where its account goes."""
    tree = etree.fromstring(path.read_bytes())
    before, _, mentioned_before = _read(tree)
    found: list[tuple[int, frozenset[Chain], frozenset[str]]] = []
    for position, element in enumerate(tree.iter()):
        text = element.text or ""
        if not isinstance(element.tag, str) or len(element) or not text.strip(XML_WHITESPACE):
            continue
        if _selecting(element):
            continue
        element.text = f"{text}1"
        other, _, mentioned = _read(tree)
        element.text = text
        if gives := _changed(before, other):
            found.append((position, frozenset(gives), frozenset(mentioned - mentioned_before)))
    return tuple(found)


def _values(
    path: Path,
    tree: etree._Element,  # pyright: ignore[reportPrivateUsage]
) -> Iterator[tuple[etree._Element, str, frozenset[Chain], frozenset[str]]]:  # pyright: ignore[reportPrivateUsage]
    """The elements of `_given` in the tree read from the file, each with its text."""
    elements = list(tree.iter())
    for position, gives, mentioned in _given(path):
        yield elements[position], elements[position].text or "", gives, mentioned


# REQ-001-D029
@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_a_value_holding_an_element_names_its_term(path: Path) -> None:
    """Each value that is read gets a `HAFL-VALUE` finding naming a term of the fields its text
    gives, once it holds an element after its text (REQ-003-PRS-F002); the same value may still
    come from another element."""
    tree = etree.fromstring(path.read_bytes())
    before, values_before, _ = _read(tree)
    checked = 0
    unnamed: list[str] = []
    for element, _, gives, mentioned in _values(path, tree):
        checked += 1
        element.append(etree.Element("b"))
        after, values, _ = _read(tree)
        element.remove(element[-1])
        named = {term for found in values - values_before for term in _named(found)}
        expected = {term for chain in gives | _changed(before, after) for term in _terms(chain)}
        if not named & (expected | mentioned):
            unnamed.append(f"{tree.getroottree().getpath(element)}: {sorted(values)}")
    assert checked > 0
    assert unnamed == []


# REQ-001-D030
@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_a_value_not_of_its_type_names_its_term(path: Path) -> None:
    """Each value that is read, written as `x`, which is no number or date, and getting a
    `HAFL-VALUE` finding for it, gets one naming a term of the fields its text gives
    (REQ-003-PRS-F002)."""
    tree = etree.fromstring(path.read_bytes())
    before, values_before, _ = _read(tree)
    checked = 0
    unnamed: list[str] = []
    for element, text, gives, mentioned in _values(path, tree):
        element.text = "x"
        after, values, _ = _read(tree)
        element.text = text
        if not values - values_before:
            continue
        checked += 1
        named = {term for found in values - values_before for term in _named(found)}
        expected = {term for chain in gives | _changed(before, after) for term in _terms(chain)}
        if not named & (expected | mentioned):
            unnamed.append(f"{tree.getroottree().getpath(element)}: {sorted(values)}")
    assert checked > 0
    assert unnamed == []


# The terms the table gives fields; a group it gives none the model holds as fields of
# another, as the seller's postal address (BG-5) the seller's.
GIVEN = {term for terms in (*ROWS.values(), *INLINE.values()) for term in terms}


def _groups(chain: Chain) -> set[str]:
    """The groups the rows of the fields from the invoice down to one name, as BG-12 the
    tax representative's postal address."""
    return {term for field in chain for term in ROWS.get(field, ()) if term.startswith("BG-")}


def _left_out(tree: etree._Element) -> tuple[Invoice, set[str]]:  # pyright: ignore[reportPrivateUsage]
    """The model read from the tree, and the texts of its `HAFL-DROPPED` findings."""
    result = read_invoice(etree.tostring(tree))
    return result.invoice, {f.text for f in result.findings if f.rule == "HAFL-DROPPED"}


def _first_elements() -> dict[Path, set[int]]:
    """By file, the positions of the elements whose path, without the positions in it, no
    earlier file holds: the same element in another file gives the same terms."""
    seen: set[str] = set()
    first: dict[Path, set[int]] = {}
    for path in FILES:
        tree = etree.fromstring(path.read_bytes()).getroottree()
        for position, element in enumerate(tree.iter()):
            where = re.sub(r"\[\d+\]", "", tree.getpath(element))
            if isinstance(element.tag, str) and where not in seen:
                seen.add(where)
                first.setdefault(path, set()).add(position)
    return first


FIRST_ELEMENTS = _first_elements()


# REQ-003-D018, REQ-003-D062
# REQ-001-D031
@pytest.mark.parametrize("path", sorted(FIRST_ELEMENTS), ids=lambda path: path.name)
def test_a_further_value_left_out_names_its_term(path: Path) -> None:
    """Each element that gives a value, followed by a copy of it whose texts read otherwise,
    leaves the model as it was where the model holds the value once, with a `HAFL-DROPPED`
    finding naming a term of the fields the element gives, or the group the model holds as
    another's fields (REQ-003-PRS-F002). The codes within the copy stay, as they select what
    it is; each element is taken in the first file holding one at its path."""
    tree = etree.fromstring(path.read_bytes())
    before, dropped_before = _left_out(tree)
    checked = 0
    unnamed: list[str] = []
    for position, element in enumerate(list(tree.iter())):
        parent = element.getparent()
        if position not in FIRST_ELEMENTS[path] or parent is None or _selecting(element):
            continue
        index = parent.index(element)
        parent.remove(element)
        try:
            gives = _changed(before, read_invoice(etree.tostring(tree)).invoice)
        except InvoiceReadError:
            gives = set[Chain]()
        parent.insert(index, element)
        if not gives:
            continue
        copy = deepcopy(element)
        values = [
            node
            for node in copy.iter()
            if isinstance(node.tag, str)
            and (node.text or "").strip(XML_WHITESPACE)
            and (node is copy or not etree.QName(node).localname.endswith("Code"))
            and not _selecting(node)
        ]
        if not values:
            continue
        for node in values:
            node.text = f"{node.text}1"
        parent.insert(index + 1, copy)
        after, dropped = _left_out(tree)
        parent.remove(copy)
        if after != before:
            continue
        checked += 1
        named = {term for found in dropped - dropped_before for term in _named(found)}
        expected = {term for chain in gives for term in _terms(chain) | _groups(chain)}
        expected |= {term for term in named - GIVEN if term.startswith("BG-")}
        if not named & expected:
            unnamed.append(f"{tree.getroottree().getpath(element)}: {sorted(dropped)}")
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


# REQ-004-D017, REQ-004-D044
# REQ-001-D032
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
