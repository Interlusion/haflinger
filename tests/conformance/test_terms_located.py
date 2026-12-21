"""A finding's location gives the fields KoSIT's reading stylesheet reads from the element it
selects: for each field of each file the second reader reads, a finding at the element it names
as the source (`xr:src`), or at an attribute's element, names that field (REQ-002-PRS-F016)."""

import re
from pathlib import Path

import pytest
from lxml import etree
from test_second_reader import FILES

from haflinger import Finding, _kosit
from haflinger._input import open_invoice
from haflinger._validation import with_terms
from haflinger._xml import MAX_SIZE
from haflinger.pdf import extract_xml

XR = f"{{{_kosit.XR}}}"
# A step of KoSIT's source path: a name as written in the document, a position where the element
# has siblings of its name.
STEP = re.compile(r"/(?:([\w.-]+):)?([\w.-]+)(?:\[([0-9]+)\])?")
# Where KoSIT's stylesheet names another element than the one Haflinger reads the field from.
# BT-23 and BT-24 in UBL: KoSIT names the root, not `cbc:ProfileID` and `cbc:CustomizationID`.
# BT-9 in CII: KoSIT names `ram:DueDateDateTime`, Haflinger reads its `udt:DateTimeString`.
# BT-122 in UBL: KoSIT reads BT-18's additional document as a supporting document too (BG-24),
# a limit of its stylesheet (REQ-003-PRS-F005); Haflinger reads it as BT-18 alone.
ELSEWHERE = {("ubl", "BT-23"), ("ubl", "BT-24"), ("cii", "BT-9")}
SUPPORTING_TOO = "BT-122"
# EN 16931's fields alone: not the extension's `BT-DEX-…`.
FIELD = re.compile(r"BT-[0-9]+(?:-[0-9]+)?")
# The extension's sub-lines, which the model doesn't hold (REQ-001-PRS-F001).
SUB_LINE = "cac:SubInvoiceLine"


def _xml(path: Path) -> bytes:
    data = path.read_bytes()
    return extract_xml(data) if path.suffix == ".pdf" else data


def _location(root: etree._Element, source: str) -> str | None:  # pyright: ignore[reportPrivateUsage]
    """The location, in the form of a finding's, of the element KoSIT's source path names, or of
    the attribute's element, where the official rules locate a rule on an attribute; None for a
    union of paths."""
    if "|" in source:
        return None
    source = source.partition("/@")[0]
    element: etree._Element | None = None  # pyright: ignore[reportPrivateUsage]
    location = ""
    for prefix, name, position in STEP.findall(source):
        children = [root] if element is None else list(element)
        namespace = (children[0] if element is None else element).nsmap.get(prefix or None)
        tag = f"{{{namespace}}}{name}" if namespace else name
        named = [child for child in children if child.tag == tag]
        element = named[int(position or 1) - 1]
        location += f"/Q{{{namespace or ''}}}{name}[{int(position or 1)}]"
    return location


# REQ-002-D149
@pytest.mark.parametrize("path", FILES, ids=lambda path: path.name)
def test_a_location_names_the_field_kosit_reads_there(path: Path) -> None:
    data = _xml(path)
    semantic, syntax = _kosit.semantic_xml(data)
    root = etree.fromstring(data)
    expected: list[tuple[str, str, str]] = []
    for node in etree.fromstring(semantic).iter():
        term, source = node.get(f"{XR}id"), node.get(f"{XR}src")
        if term is None or source is None or not FIELD.fullmatch(term) or SUB_LINE in source:
            continue
        location = _location(root, source)
        if location is None or (syntax, term) in ELSEWHERE:
            continue
        expected.append((term, source, location))
    findings = [Finding(rule="", flag="error", location=each, text="") for _, _, each in expected]
    named = with_terms(open_invoice(data, MAX_SIZE, pdf=""), findings)
    missed = [
        (term, source, finding.terms)
        for (term, source, _), finding in zip(expected, named, strict=True)
        if term not in finding.terms
        and not (syntax == "ubl" and term == SUPPORTING_TOO and "BT-18" in finding.terms)
    ]
    assert missed == []
