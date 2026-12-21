"""ZUGFeRD PDFs: extracting, reading and embedding (REQ-003-PRS-F006, REQ-003-PRS-F007,
REQ-003-PRS-NF001, REQ-003-PRS-NF003, REQ-004-PRS-F007)."""

import builtins
import contextlib
import ctypes
import io
import os
import random
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import tracemalloc
import zlib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import defusedxml.ElementTree
import facturx
import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    StreamObject,
    TextStringObject,
)

from haflinger import (
    InputTooLargeError,
    InvoiceReadError,
    InvoiceWriteError,
    NoInvoiceError,
    ReadResult,
    TimeLimitError,
    read_invoice,
    write_cii,
)
from haflinger.pdf import embed, extract_xml

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "tests/data/zugferd-corpus"
MUSTANG = CORPUS / "ZUGFeRDv2/correct/Mustangproject"
FAIL = CORPUS / "ZUGFeRDv2/fail"
PDFA = next((ROOT / "tests/data/verapdf-corpus").rglob("*.pdf")).read_bytes()
SUITE = ROOT / "tests/data/kosit-testsuite/instances/standard"
CII = (SUITE / "01.01a-INVOICE_uncefact.xml").read_bytes()
UBL = (SUITE / "01.01a-INVOICE_ubl.xml").read_bytes()
EN16931 = "urn:cen.eu:en16931:2017"
INVOICE = replace(read_invoice(CII).invoice, specification_id=EN16931)
XML = write_cii(INVOICE)

VALID = sorted(MUSTANG.glob("*.pdf"))
EXTENDED_PDF = FAIL / "Mustangproject/MustangGnuaccountingBeispielRE-20171118_506.pdf"


def attached(name: str, data: bytes, base: bytes = PDFA) -> bytes:
    """`base` with `data` embedded as `name`, by pypdf."""
    writer = PdfWriter(clone_from=io.BytesIO(base))
    writer.add_attachment(name, data)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def raw_pdf(*objects: bytes) -> bytes:
    """A PDF of the given objects, numbered from 1; object 1 is the catalogue."""
    body = b"%PDF-1.7\n"
    offsets: list[int] = []
    for number, content in enumerate(objects, start=1):
        offsets.append(len(body))
        body += b"%d 0 obj\n" % number + content + b"\nendobj\n"
    xref = len(body)
    body += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    body += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    body += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )
    return body


def with_embedded_stream(name: bytes, stream: bytes, dictionary: bytes = b"") -> bytes:
    """A PDF whose only embedded file is `name`, with the given stream data and entries."""
    return raw_pdf(
        b"<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles 3 0 R >> >>",
        b"<< /Type /Pages /Kids [] /Count 0 >>",
        b"<< /Names [(" + name + b") 4 0 R] >>",
        b"<< /Type /Filespec /F (" + name + b") /UF (" + name + b") /EF << /F 5 0 R >> >>",
        b"<< /Type /EmbeddedFile /Length %d " % len(stream)
        + dictionary
        + b">>\nstream\n"
        + stream
        + b"\nendstream",
    )


# REQ-003-PRS-F007: extracting and reading


# REQ-003-D185, REQ-003-D188
@pytest.mark.parametrize("path", [*VALID, EXTENDED_PDF], ids=lambda path: path.name)
def test_extracts_the_embedded_invoice_byte_for_byte(path: Path) -> None:
    data = path.read_bytes()
    (embedded,) = [
        content
        for name, contents in PdfReader(path).attachments.items()
        for content in contents
        if name in ("factur-x.xml", "zugferd-invoice.xml")
    ]
    assert extract_xml(data) == embedded
    assert read_invoice(data) == read_invoice(embedded)


def test_keeps_a_byte_order_mark() -> None:
    data = (MUSTANG / "MustangGnuaccountingBeispielRE-20201121_508_withBOM.pdf").read_bytes()
    assert extract_xml(data).startswith(b"\xef\xbb\xbf<?xml")


# REQ-003-D187
def test_reads_ubl_embedded_as_xrechnung() -> None:
    result = read_invoice(attached("xrechnung.xml", UBL))
    assert result.invoice.syntax == "ubl"
    assert result == read_invoice(UBL)


def assert_no_proof_of_no_invoice(refusal: InvoiceReadError) -> None:
    """A refusal that doesn't say the PDF holds no invoice, nor that time ran out."""
    assert not isinstance(refusal, (NoInvoiceError, TimeLimitError)), refusal


# REQ-003-D192, REQ-003-D223
@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"%PDF-1.7\nnot a PDF", "the input isn't a readable PDF"),
        (
            (FAIL / "Mustangproject/wrongFilename.pdf").read_bytes(),
            "its embedded files: factur-y.xml",
        ),
        (
            (FAIL / "MustangRE-20171118_506_ZUGFeRD1and2.pdf").read_bytes(),
            "more than one invoice: ZUGFeRD-invoice.xml, factur-x.xml",
        ),
        (
            with_embedded_stream(b"factur-x.xml", XML.hex().encode(), b"/Filter /ASCIIHexDecode "),
            "encoded with /ASCIIHexDecode",
        ),
        (
            with_embedded_stream(
                b"factur-x.xml", zlib.compress(XML)[:-20], b"/Filter /FlateDecode "
            ),
            "cut off",
        ),
    ],
    ids=["unreadable", "no-invoice", "two-invoices", "other-filter", "cut-off"],
)
def test_extract_refusals(data: bytes, reason: str) -> None:
    with pytest.raises(InvoiceReadError, match=re.escape(reason)) as refused:
        extract_xml(data)
    # REQ-003-PRS-F007: only a readable PDF without an invoice is no invoice
    no_invoice = reason.startswith("its embedded files")
    assert isinstance(refused.value, NoInvoiceError) is no_invoice
    assert not isinstance(refused.value, InputTooLargeError)
    assert not isinstance(refused.value, TimeLimitError)


# REQ-003-D223, REQ-003-D225
# REQ-001-D091
def test_extract_refuses_more_than_max_size() -> None:
    data = VALID[0].read_bytes()
    limit = rf"larger than max_size .*{len(data) - 1:,} bytes"
    with pytest.raises(InputTooLargeError, match=limit) as refused:
        extract_xml(data, max_size=len(data) - 1)
    assert_no_proof_of_no_invoice(refused.value)
    with pytest.raises(InputTooLargeError, match="larger than max_size"):
        read_invoice(data, max_size=len(data) - 1)


# REQ-003-PRS-F006: refusals of read_invoice for PDFs


# REQ-003-D175
@pytest.mark.parametrize(
    ("path", "reason"),
    [
        (
            CORPUS
            / "ZUGFeRDv1/correct/Mustangproject/MustangGnuaccountingBeispielRE-20170509_505.pdf",
            "the PDF's embedded invoice: the input is a ZUGFeRD 1.0 invoice",
        ),
        (
            FAIL / "Mustangproject/factur-x-invalid-xml-encoding-attribute.pdf",
            "the PDF's embedded invoice: the input is not well-formed XML",
        ),
    ],
    ids=["zugferd-1.0", "not-xml"],
)
def test_read_refusals(path: Path, reason: str) -> None:
    with pytest.raises(InvoiceReadError, match=re.escape(reason)):
        read_invoice(path.read_bytes())


# REQ-003-D177, REQ-003-D203
def test_without_the_extra() -> None:
    """`read_invoice` refuses a PDF, naming the extra; importing `haflinger.pdf` fails, naming
    it too."""
    script = f"""
import sys
sys.modules["pypdf"] = None
sys.modules["facturx"] = None
import haflinger
try:
    haflinger.read_invoice(open({str(VALID[0])!r}, "rb").read())
except haflinger.InvoiceReadError as error:
    assert "needs the extra 'pdf'" in str(error), error
else:
    raise AssertionError("read")
try:
    import haflinger.pdf
except ImportError as error:
    assert "needs the extra 'pdf'" in str(error), error
else:
    raise AssertionError("imported")
"""
    subprocess.run([sys.executable, "-c", script], check=True)  # noqa: S603


# REQ-003-PRS-NF001


# REQ-003-D214, REQ-003-D223
# REQ-001-D095
def test_an_embedded_file_counts_against_max_size_as_it_is_inflated() -> None:
    """A PDF of a few kB whose embedded file inflates to 64 MiB is refused with max_size 1 MiB,
    without inflating more than that."""
    bomb = zlib.compressobj(9)
    stream = b"".join(bomb.compress(bytes(1024 * 1024)) for _ in range(64)) + bomb.flush()
    data = with_embedded_stream(b"factur-x.xml", stream, b"/Filter /FlateDecode ")
    assert len(data) < 1024 * 1024
    tracemalloc.start()
    try:
        with pytest.raises(InputTooLargeError, match="larger than max_size") as refused:
            extract_xml(data, max_size=1024 * 1024)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 8 * 1024 * 1024
    assert_no_proof_of_no_invoice(refused.value)


# REQ-003-PRS-NF003


# REQ-003-D216
@pytest.mark.parametrize("path", sorted(CORPUS.rglob("*.pdf")), ids=lambda path: path.name)
def test_every_corpus_pdf_reads_or_is_refused(path: Path) -> None:
    with contextlib.suppress(InvoiceReadError):
        read_invoice(path.read_bytes())


# REQ-003-D216
@pytest.mark.parametrize("cut", [0.1, 0.5, 0.99])
def test_a_truncated_pdf_is_refused(cut: float) -> None:
    data = VALID[0].read_bytes()
    with pytest.raises(InvoiceReadError):
        read_invoice(data[: int(len(data) * cut)])


def refused_in_bounds(data: bytes, match: str | None = None) -> None:
    """Refused within the 5 s and 200 MB of REQ-003-PRS-NF003."""
    tracemalloc.start()
    start = time.monotonic()
    try:
        with pytest.raises(InvoiceReadError, match=match):
            read_invoice(data)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert time.monotonic() - start < 5
    assert peak < 200 * 1024 * 1024


# REQ-003-D207, REQ-003-D216
def test_an_embedded_file_that_isnt_xml_is_refused() -> None:
    data = attached("factur-x.xml", b"%%not XML")
    assert extract_xml(data) == b"%%not XML"
    with pytest.raises(InvoiceReadError, match="not well-formed XML"):
        read_invoice(data)


# REQ-003-D217
@pytest.mark.parametrize(
    "data",
    [
        raw_pdf(
            b"<< /Type /Catalog /Names << /EmbeddedFiles 2 0 R >> >>",
            b"<< /Kids [" + b"[" * 100_000 + b"]" * 100_000 + b"] >>",
        ),
        raw_pdf(
            b"<< /Type /Catalog /Names << /EmbeddedFiles 2 0 R >> >>",
            *(b"<< /Kids [%d 0 R] >>" % (number + 1) for number in range(2, 200)),
            b"<< /Names [] >>",
        ),
    ],
    ids=["nested-arrays", "nested-name-tree"],
)
def test_deeply_nested_objects_are_refused(data: bytes) -> None:
    refused_in_bounds(data)


def name_tree_of_depth(depth: int) -> bytes:
    """A PDF whose only embedded file, the invoice, lies `depth` kids below the tree's root."""
    first = 3  # the tree's root; its kids follow, the file's leaf last
    nodes = [b"<< /Kids [%d 0 R] >>" % (first + level + 1) for level in range(depth)]
    leaf = first + depth
    return raw_pdf(
        b"<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles 3 0 R >> >>",
        b"<< /Type /Pages /Kids [] /Count 0 >>",
        *nodes,
        b"<< /Names [(factur-x.xml) %d 0 R] >>" % (leaf + 1),
        b"<< /Type /Filespec /F (factur-x.xml) /EF << /F %d 0 R >> >>" % (leaf + 2),
        b"<< /Type /EmbeddedFile /Length %d >>\nstream\n" % len(XML) + XML + b"\nendstream",
    )


# REQ-003-D200, REQ-003-D223
def test_a_tree_of_embedded_files_32_levels_deep_is_read_and_33_refused() -> None:
    """The limit of REQ-003-PRS-F007 on its own, far below the limit on entries."""
    assert extract_xml(name_tree_of_depth(32)) == XML
    with pytest.raises(InvoiceReadError, match="nested too deeply") as refused:
        extract_xml(name_tree_of_depth(33))
    assert_no_proof_of_no_invoice(refused.value)


CATALOGUE = b"<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles 3 0 R >> >>"
PAGES = b"<< /Type /Pages /Kids [] /Count 0 >>"
FILESPEC = b"<< /Type /Filespec /F (factur-x.xml) /EF << /F %d 0 R >> >>"
STREAM = b"<< /Type /EmbeddedFile /Length %d >>\nstream\n" % len(XML) + XML + b"\nendstream"
DEFLATED = zlib.compress(XML)


def deflated(entries: bytes) -> bytes:
    return (
        b"<< /Type /EmbeddedFile /Length %d " % len(DEFLATED)
        + entries
        + b" >>\nstream\n"
        + DEFLATED
        + b"\nendstream"
    )


LEAF = b"<< /Names [(factur-x.xml) 4 0 R] >>"


# REQ-003-D188
@pytest.mark.parametrize(
    "objects",
    [
        pytest.param(
            (b"<< /Names 4 0 R >>", b"[(factur-x.xml) 5 0 R]", FILESPEC % 6, STREAM),
            id="names",
        ),
        pytest.param(
            (
                b"<< /Kids 4 0 R >>",
                b"[5 0 R]",
                b"<< /Names [(factur-x.xml) 6 0 R] >>",
                FILESPEC % 7,
                STREAM,
            ),
            id="kids",
        ),
        pytest.param(
            (
                LEAF,
                b"<< /Type /Filespec /F 5 0 R /UF 5 0 R /EF << /F 6 0 R >> >>",
                b"(factur-x.xml)",
                STREAM,
            ),
            id="file name",
        ),
        pytest.param(
            (LEAF, FILESPEC % 5, deflated(b"/Filter 6 0 R"), b"[/FlateDecode]"),
            id="filter",
        ),
        pytest.param(
            (
                LEAF,
                FILESPEC % 5,
                deflated(b"/Filter [/FlateDecode] /DecodeParms 6 0 R"),
                b"[<< /Predictor 1 >>]",
            ),
            id="decode parameters",
        ),
        pytest.param(
            (
                LEAF,
                FILESPEC % 5,
                deflated(b"/Filter /FlateDecode /DecodeParms << /Predictor 6 0 R >>"),
                b"1",
            ),
            id="predictor",
        ),
    ],
)
def test_values_given_as_references_are_read(objects: tuple[bytes, ...]) -> None:
    """REQ-003-PRS-F007: the PDF format lets any value be an indirect object."""
    data = raw_pdf(CATALOGUE, PAGES, *objects)
    assert extract_xml(data) == XML
    assert read_invoice(data) == read_invoice(XML)


# REQ-003-D218
def test_mutated_pdfs_read_or_are_refused_in_time() -> None:
    """Random bytes changed in copies of the test PDFs: each read gives a result or
    `InvoiceReadError`, within 5 s."""
    generator = random.Random(20261031)  # noqa: S311 - a reproducible fuzz test
    bases = [path.read_bytes() for path in VALID] + [embed(PDFA, XML)]
    for _ in range(1000):
        data = bytearray(generator.choice(bases))
        for _ in range(generator.randint(1, 20)):
            data[generator.randrange(len(data))] = generator.randrange(256)
        start = time.monotonic()
        with contextlib.suppress(InvoiceReadError):
            assert isinstance(read_invoice(bytes(data)), ReadResult)
        assert time.monotonic() - start < 5


# REQ-004-PRS-F007: embedding


# The namespaces of the XMP metadata's RDF, of PDF/A's identification and of Factur-X's properties.
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
PDFA_ID = "http://www.aiim.org/pdfa/ns/id/"
FACTUR_X = "urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#"


def xmp_values(pdf: bytes, namespace: str) -> dict[str, list[str]]:
    """The properties of `namespace` in the XMP metadata of `pdf`, by local name, each with every
    value it has, as an element or an attribute of an `rdf:Description`, whatever its prefix."""
    xmp = PdfReader(io.BytesIO(pdf)).xmp_metadata
    assert xmp is not None
    values: dict[str, list[str]] = {}
    root = defusedxml.ElementTree.fromstring(xmp.stream.get_data())
    for description in root.iter(f"{{{RDF}}}Description"):
        properties = [
            *description.attrib.items(),
            *((child.tag, child.text) for child in description),
        ]
        for name, value in properties:
            if name.startswith(f"{{{namespace}}}"):
                values.setdefault(name.removeprefix(f"{{{namespace}}}"), []).append(value or "")
    return values


EXTENDED_INVOICE = replace(
    INVOICE, specification_id="urn:cen.eu:en16931:2017#conformant#urn:factur-x.eu:1p0:extended"
)
EXTENDED_XML = write_cii(EXTENDED_INVOICE)


# REQ-004-D108, REQ-004-D109, REQ-004-D111, REQ-004-D113
@pytest.mark.parametrize("incremental", [False, True], ids=["pdfa", "incrementally updated"])
def test_embeds_an_extended_invoice(incremental: bool) -> None:
    """REQ-004-PRS-F007: EXTENDED is the second profile embed writes."""
    result = embed(incrementally_updated(PDFA) if incremental else PDFA, EXTENDED_XML)
    assert extract_xml(result) == EXTENDED_XML
    assert read_invoice(result).invoice == EXTENDED_INVOICE
    assert xmp_values(result, FACTUR_X) == {
        "ConformanceLevel": ["EXTENDED"],
        "DocumentFileName": ["factur-x.xml"],
        "DocumentType": ["INVOICE"],
        "Version": ["1.0"],
    }
    pages, before = PdfReader(io.BytesIO(result)).pages, PdfReader(io.BytesIO(PDFA)).pages
    contents, original = pages[0].get_contents(), before[0].get_contents()
    assert contents is not None
    assert original is not None
    assert contents.get_data() == original.get_data()


# REQ-004-D108, REQ-004-D109, REQ-004-D111, REQ-004-D113, REQ-004-D124
@pytest.mark.parametrize("incremental", [False, True], ids=["pdfa", "incrementally updated"])
def test_embeds_an_invoice_into_a_pdfa_file(incremental: bool) -> None:
    result = embed(incrementally_updated(PDFA) if incremental else PDFA, XML)
    assert extract_xml(result) == XML
    assert read_invoice(result).invoice == INVOICE
    reader, original = PdfReader(io.BytesIO(result)), PdfReader(io.BytesIO(PDFA))
    assert reader.root_object["/PageMode"] == "/UseAttachments"
    assert len(reader.pages) == len(original.pages)
    for page, before in zip(reader.pages, original.pages, strict=True):
        contents, original_contents = page.get_contents(), before.get_contents()
        assert contents is not None
        assert original_contents is not None
        assert contents.get_data() == original_contents.get_data()
    assert xmp_values(result, PDFA_ID)["part"] == ["3"]
    assert xmp_values(result, FACTUR_X) == {
        "ConformanceLevel": ["EN 16931"],
        "DocumentFileName": ["factur-x.xml"],
        "DocumentType": ["INVOICE"],
        "Version": ["1.0"],
    }


def verapdf() -> str | None:
    return os.environ.get("HAFLINGER_VERAPDF") or shutil.which("verapdf")


def pdfa_3(pdf: bytes) -> tuple[int, str]:
    """veraPDF's exit status and verdict on `pdf`, given on its standard input, as PDF/A-3b;
    within the tests' time limit, which leaves room for a first download of its image."""
    command = [str(verapdf()), "--flavour", "3b", "--format", "text"]
    result = subprocess.run(command, input=pdf, capture_output=True, check=False, timeout=240)  # noqa: S603
    return result.returncode, (result.stdout + result.stderr).decode(errors="replace")


# REQ-004-D114
@pytest.mark.skipif(verapdf() is None, reason="veraPDF isn't installed")
@pytest.mark.parametrize("incremental", [False, True], ids=["pdfa", "incrementally updated"])
@pytest.mark.parametrize("extended", [False, True], ids=["en16931", "extended"])
def test_verapdf_finds_the_result_pdfa_3(incremental: bool, extended: bool) -> None:
    """veraPDF, the reference PDF/A validator, as the oracle; it runs where it is installed (on
    PATH, or named by HAFLINGER_VERAPDF), and in CI (`scripts/verapdf.sh`)."""
    pdf = incrementally_updated(PDFA) if incremental else PDFA
    status, output = pdfa_3(embed(pdf, EXTENDED_XML if extended else XML))
    assert (status, output.split()[:1]) == (0, ["PASS"]), output


# REQ-004-D114
@pytest.mark.skipif(verapdf() is None, reason="veraPDF isn't installed")
def test_verapdf_finds_the_pdfa_2_input_not_pdfa_3() -> None:
    """The oracle tells the two apart, so its PASS above is veraPDF's verdict."""
    status, output = pdfa_3(PDFA)
    assert (status, output.split()[:1]) == (1, ["FAIL"]), output


# REQ-004-D127, REQ-004-D128, REQ-004-D132, REQ-004-D133, REQ-004-D134
@pytest.mark.parametrize(
    ("pdf", "xml", "reason"),
    [
        (b"%PDF-1.7\nnot a PDF", XML, "the PDF isn't readable"),
        (
            attached(
                "readme.txt",
                b"x",
                base=raw_pdf(
                    b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [] /Count 0 >>"
                ),
            ),
            XML,
            "the input must be PDF/A",
        ),
        (PDFA, CII, "embed writes only CII invoices with BT-24 urn:cen.eu:en16931:2017"),
        (PDFA, UBL, "this is ubl-invoice"),
        (PDFA, b"<Invoice", "the XML can't be read"),
        (
            PDFA,
            XML.replace(
                b"<ram:GuidelineSpecifiedDocumentContextParameter><ram:ID>urn:cen.eu:en16931:2017"
                b"</ram:ID></ram:GuidelineSpecifiedDocumentContextParameter>",
                b"",
            ),
            "this is cii without BT-24: BT-24 is missing",
        ),
    ],
    ids=["unreadable-pdf", "not-pdfa", "xrechnung", "ubl", "not-xml", "no-bt-24"],
)
def test_embed_refusals(pdf: bytes, xml: bytes, reason: str) -> None:
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)):
        embed(pdf, xml)


# REQ-004-D140
# REQ-002-D153
def test_embed_refuses_an_invalid_invoice_with_its_findings() -> None:
    xml = XML.replace(b"<ram:GrandTotalAmount>336.9<", b"<ram:GrandTotalAmount>336.91<")
    with pytest.raises(InvoiceWriteError, match="BR-CO-15") as refusal:
        embed(PDFA, xml)
    terms = {f.terms for f in refusal.value.findings if f.rule == "BR-CO-15"}
    assert terms == {("BT-112", "BT-109", "BT-110")}
    assert refusal.value.document == xml


# REQ-003-D192, REQ-003-D223
def test_two_embedded_files_of_one_name_are_two_invoices() -> None:
    writer = PdfWriter(clone_from=io.BytesIO(PDFA))
    writer.add_attachment("factur-x.xml", XML)
    writer.add_attachment("factur-x.xml", b"<other/>")
    output = io.BytesIO()
    writer.write(output)
    with pytest.raises(
        InvoiceReadError, match=re.escape("more than one invoice: factur-x.xml, factur-x.xml")
    ) as refused:
        extract_xml(output.getvalue())
    assert_no_proof_of_no_invoice(refused.value)


# REQ-004-D139
def test_embed_refuses_xml_the_schema_check_cant_parse() -> None:
    """lxml knows no encoding `latin_1`, which defusedxml accepts: a finding, not lxml's error."""
    xml = XML.replace(b'encoding="UTF-8"', b'encoding="latin_1"', 1)
    with pytest.raises(InvoiceWriteError) as refusal:
        embed(PDFA, xml)
    assert "HAFL-XSD" in {finding.rule for finding in refusal.value.findings}


# REQ-004-D128
def test_embed_checks_the_pdf_before_the_invoice() -> None:
    """A PDF that isn't PDF/A is refused without the seconds a validation can take."""
    plain = raw_pdf(b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [] /Count 0 >>")
    invalid = XML.replace(b"<ram:GrandTotalAmount>336.9<", b"<ram:GrandTotalAmount>336.91<")
    with pytest.raises(InvoiceWriteError, match="the input must be PDF/A"):
        embed(plain, invalid)


# The second review of 2026-11-01


def incrementally_updated(base: bytes) -> bytes:
    """`base` with two incremental updates: a 200 kB stream added to the catalogue, then removed."""
    writer = PdfWriter(io.BytesIO(base), incremental=True)
    stream = DecodedStreamObject()
    stream.set_data(bytes(range(256)) * 800)
    writer._root_object[NameObject("/Junk")] = writer._add_object(stream)  # pyright: ignore[reportPrivateUsage]
    first = io.BytesIO()
    writer.write(first)
    writer = PdfWriter(io.BytesIO(first.getvalue()), incremental=True)
    del writer._root_object["/Junk"]  # pyright: ignore[reportPrivateUsage]
    second = io.BytesIO()
    writer.write(second)
    return second.getvalue()


# REQ-004-D122
def test_embed_replaces_the_document_information() -> None:
    """REQ-004-PRS-F007: none of the input's document information is left, neither its producer
    nor a key of its own; the title, subject, keywords and author are the invoice's."""
    writer = PdfWriter(io.BytesIO(PDFA), incremental=True)
    writer.add_metadata({"/Producer": "Example ERP", "/ExampleKey": "internal"})
    pdf = io.BytesIO()
    writer.write(pdf)
    info = PdfReader(io.BytesIO(embed(pdf.getvalue(), XML))).metadata
    assert info is not None
    assert "/ExampleKey" not in info
    assert info.get("/Producer") != "Example ERP"
    assert info["/Title"] == "[Seller name]: Invoice 123456XX"
    assert info["/Subject"] == "Invoice 123456XX dated 2016-04-04 issued by [Seller name]"
    assert info["/Keywords"] == "Invoice, Factur-X"
    assert info["/Author"] == "[Seller name]"


# REQ-004-D110
def test_embed_into_an_incrementally_updated_pdf() -> None:
    """REQ-004-PRS-F007: the result is one PDF that a strict reader reads."""
    result = embed(incrementally_updated(PDFA), XML)
    assert result.count(b"%PDF-") == 1
    reader = PdfReader(io.BytesIO(result), strict=True)
    assert list(reader.attachments) == ["factur-x.xml"]
    assert extract_xml(result) == XML


# REQ-004-D128, REQ-004-D130
@pytest.mark.parametrize(
    ("pdf", "reason"),
    [
        (attached("timesheet.csv", b"a;b"), "/Names /EmbeddedFiles, which embedding would drop"),
        (PDFA.replace(b'pdfaid:part="2"', b'pdfaid:part="4"'), "PDF/A-1, -2 or -3"),
    ],
    ids=["other-attachment", "pdfa-4"],
)
def test_embed_refuses_what_it_would_damage(pdf: bytes, reason: str) -> None:
    assert b'pdfaid:part="2"' in PDFA
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)):
        embed(pdf, XML)


# REQ-004-D125
@pytest.mark.parametrize(
    ("pdf", "xml"), [(PDFA, None), (PDFA, XML.decode()), (None, XML), (bytearray(PDFA), XML)]
)
def test_embed_refuses_arguments_that_arent_bytes(pdf: object, xml: object) -> None:
    with pytest.raises(InvoiceWriteError, match="bytes"):
        embed(pdf, xml)  # type: ignore[arg-type]


# REQ-003-D192, REQ-003-D223
@pytest.mark.parametrize("data", [None, "%PDF-1.7", bytearray(b"%PDF-1.7")])
def test_extract_refuses_arguments_that_arent_bytes(data: object) -> None:
    with pytest.raises(InvoiceReadError, match="bytes") as refused:
        extract_xml(data)  # type: ignore[arg-type]
    assert_no_proof_of_no_invoice(refused.value)


# REQ-003-D201
@pytest.mark.parametrize("parameters", [b"/DecodeParms null ", b"/DecodeParms << >> "])
def test_extract_takes_flate_with_empty_parameters(parameters: bytes) -> None:
    data = with_embedded_stream(
        b"factur-x.xml", zlib.compress(XML), b"/Filter /FlateDecode " + parameters
    )
    assert extract_xml(data) == XML


# REQ-003-D221
@pytest.mark.parametrize("nothing", [b"null", b"99 0 R"], ids=["null", "missing-object"])
@pytest.mark.parametrize(
    ("specification", "stream"),
    [
        (b"/UF %s /F (factur-x.xml) /EF << /F 5 0 R >>", STREAM),
        (b"/UF %s /F %s /EF << /F 5 0 R >>", STREAM),
        (b"/F (factur-x.xml) /EF << /UF %s /F 5 0 R >>", STREAM),
        (
            b"/F (factur-x.xml) /EF << /F 5 0 R >>",
            STREAM.replace(b"/Length", b"/Filter %s /Length"),
        ),
        (
            b"/F (factur-x.xml) /EF << /F 5 0 R >>",
            deflated(b"/Filter /FlateDecode /DecodeParms << /Predictor %s >>"),
        ),
        (
            b"/UF %s /F (factur-x.xml) /EF << /F 5 0 R >>",
            STREAM.replace(b"/Type /EmbeddedFile ", b""),
        ),
    ],
    ids=["file-name", "no-file-name", "embedded-file", "filter", "predictor", "bare-stream"],
)
def test_a_null_or_a_missing_object_in_the_file_is_not_given(
    specification: bytes, stream: bytes, nothing: bytes
) -> None:
    """REQ-003-PRS-F007: the next value that names the invoice or its stream counts, for a file
    specification without a name the tree's key."""
    data = raw_pdf(
        CATALOGUE,
        PAGES,
        LEAF,
        b"<< /Type /Filespec " + specification.replace(b"%s", nothing) + b" >>",
        stream.replace(b"%s", nothing, 1),
    )
    assert extract_xml(data) == XML


# REQ-003-D221
def test_a_name_or_a_stream_of_another_type_leaves_it_to_the_next() -> None:
    """An empty array as /UF, for the file's name and for its stream."""
    specification = b"<< /Type /Filespec /UF [] /F (factur-x.xml) /EF << /UF [] /F 5 0 R >> >>"
    leaf = b"<< /Names [(Attachment 1) 4 0 R] >>"
    assert extract_xml(raw_pdf(CATALOGUE, PAGES, leaf, specification, STREAM)) == XML


def object_stream_bomb(entries: int, size: int, listed: int = 1, filler: bytes = b"7 0 ") -> bytes:
    """A PDF whose tree of embedded files has `entries` kids, each in an object stream of its own
    that inflates to `size` bytes and lists `listed` objects, all but one the `filler`."""
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Names 2 0 R >>",
        2: b"<< /EmbeddedFiles 3 0 R >>",
        3: b"<< /Kids [" + b" ".join(b"%d 0 R" % (100 + i) for i in range(entries)) + b"] >>",
    }
    in_streams: dict[int, int] = {}
    for i in range(entries):
        header = filler * (listed - 1) + b"%d 2 " % (100 + i)
        payload = header + b"0 << /Names [] >>"
        packed = zlib.compress(payload + b" " * (size - len(payload)), 9)
        objects[1000 + i] = (
            b"<< /Type /ObjStm /N %d /First %d /Filter /FlateDecode /Length %d >>\nstream\n"
            % (listed, len(header), len(packed))
            + packed
            + b"\nendstream"
        )
        in_streams[100 + i] = 1000 + i
    body = bytearray(b"%PDF-1.7\n")
    offsets: dict[int, int] = {}
    for number, content in objects.items():
        offsets[number] = len(body)
        body += b"%d 0 obj\n" % number + content + b"\nendobj\n"
    xref = 1000 + entries
    offsets[xref] = len(body)
    rows = {0: (0, 0, 65535)} | {n: (1, o, 0) for n, o in offsets.items()}
    rows |= {n: (2, s, 0) for n, s in in_streams.items()}
    numbers = sorted(rows)
    table = zlib.compress(b"".join(struct.pack(">BIH", *rows[n]) for n in numbers))
    index = b" ".join(b"%d 1" % n for n in numbers)
    body += (
        b"%d 0 obj\n<< /Type /XRef /Size %d /Root 1 0 R /W [1 4 2] /Index [%s] /Filter"
        b" /FlateDecode /Length %d >>\nstream\n"
        % (xref, max(numbers) + 1, index, len(table))
        + table
        + b"\nendstream\nendobj\nstartxref\n%d\n%%%%EOF\n" % offsets[xref]
    )
    return bytes(body)


# REQ-003-D220
def test_a_wide_tree_of_embedded_files_is_refused_in_bounds() -> None:
    """REQ-003-PRS-NF003: ten object streams of 20 MB each, behind a PDF of a few kB."""
    data = object_stream_bomb(10, 20_000_000)
    assert len(data) < 1024 * 1024
    tracemalloc.start()
    start = time.monotonic()
    try:
        with pytest.raises(InvoiceReadError):
            extract_xml(data)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert time.monotonic() - start < 5
    assert peak < 100 * 1024 * 1024


# REQ-003-D217
def test_a_tree_with_thousands_of_entries_is_refused() -> None:
    data = raw_pdf(
        b"<< /Type /Catalog /Names << /EmbeddedFiles 2 0 R >> >>",
        b"<< /Names ["
        + b" ".join(b"(f%d.txt) << /F (f%d.txt) >>" % (i, i) for i in range(5000))
        + b"] >>",
    )
    refused_in_bounds(data, "entries")


# REQ-003-D177
# REQ-001-D096
def test_read_invoice_hands_max_size_to_the_pdf() -> None:
    """REQ-001-PRS-NF003: a PDF read with a lower max_size limits its embedded file to it."""
    bomb = zlib.compressobj(9)
    stream = b"".join(bomb.compress(bytes(1024 * 1024)) for _ in range(8)) + bomb.flush()
    data = with_embedded_stream(b"factur-x.xml", stream, b"/Filter /FlateDecode ")
    with pytest.raises(
        InputTooLargeError, match=re.escape("the PDF's factur-x.xml is larger than max_size")
    ):
        read_invoice(data, max_size=1024 * 1024)


# REQ-003-D175
def test_fatturapa_inside_a_pdf_is_named() -> None:
    fattura = b'<?xml version="1.0"?><p:FatturaElettronica xmlns:p="http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2"/>'
    with pytest.raises(InvoiceReadError, match="FatturaPA"):
        read_invoice(attached("factur-x.xml", fattura))


# REQ-001-D079
def test_an_external_entity_inside_a_pdf_is_refused() -> None:
    """REQ-001-PRS-NF001: the embedded XML is checked before anything parses it."""
    xml = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/hostname">]><x>&e;</x>'
    with pytest.raises(InvoiceReadError, match="document type declaration"):
        read_invoice(attached("factur-x.xml", xml))


# REQ-003-D199, REQ-003-D223
# REQ-001-D081
def test_a_file_specification_pointing_outside_isnt_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file specification naming a file outside the PDF, without an embedded stream."""
    outside = tmp_path / "factur-x.xml"
    outside.write_bytes(XML)
    data = raw_pdf(
        b"<< /Type /Catalog /Names << /EmbeddedFiles 2 0 R >> >>",
        b"<< /Names [(factur-x.xml) 3 0 R] >>",
        b"<< /Type /Filespec /F (" + str(outside).encode() + b") /UF (factur-x.xml) >>",
    )
    opened: list[str] = []

    def spy(real: Callable[..., Any]) -> Callable[..., Any]:
        def call(path: Any, *args: Any, **kwargs: Any) -> Any:
            opened.append(str(path))
            return real(path, *args, **kwargs)

        return call

    for module, name in ((builtins, "open"), (io, "open"), (os, "open")):
        monkeypatch.setattr(module, name, spy(getattr(module, name)))
    outside.read_bytes()
    assert opened.pop() == str(outside)  # the spies see what is opened
    opened.clear()
    with pytest.raises(InvoiceReadError, match="no embedded file stream") as refused:
        extract_xml(data)
    assert str(outside) not in opened
    assert_no_proof_of_no_invoice(refused.value)


# The third review of 2026-11-01

DESCRIPTION = (
    b'<dc:description><rdf:Alt><rdf:li xml:lang="x-default">%s</rdf:li></rdf:Alt></dc:description>'
)


# REQ-003-D217
@pytest.mark.parametrize(
    ("entries", "listed", "filler"),
    [(8, 490_000, b"7 0 "), (1, 4_000, b"7 2 ")],
    ids=["many-objects", "long-whitespace"],
)
def test_object_streams_just_under_the_limits_are_refused_in_time(
    entries: int, listed: int, filler: bytes
) -> None:
    """REQ-003-PRS-NF003: each stream under 2 MB, listing one object thousands of times; pypdf
    parses every object a stream lists, and skips the whitespace after each one byte by byte.
    pypdf refuses such offsets itself from 7.0 on, which aren't strictly increasing; before, the
    time limit refuses the PDF."""
    data = object_stream_bomb(entries, 1_990_000, listed=listed, filler=filler)
    assert len(data) < 100 * 1024
    refused_in_bounds(data, r"takes more than|isn't a readable PDF")


# REQ-003-D177, REQ-003-D196
def test_the_time_limit_refuses_a_pdf(monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-003-PRS-NF003: the time limit, whatever shapes pypdf itself refuses."""
    monkeypatch.setattr("haflinger.pdf._TIME_LIMIT", 0.0)
    data = attached("factur-x.xml", XML)
    with pytest.raises(TimeLimitError, match="takes more than 0 s"):
        extract_xml(data)
    # REQ-003-PRS-F007: read_invoice keeps the class
    with pytest.raises(TimeLimitError, match="takes more than 0 s"):
        read_invoice(data)


# A profile function in C, as profilers such as pyinstrument set one: `int (*)(PyObject *obj,
# PyFrameObject *frame, int what, PyObject *arg)`, counting its calls.
C_PROFILE_CALLS: list[int] = []
C_PROFILE = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.py_object, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p
)(lambda *_: C_PROFILE_CALLS.append(1) or 0)


class ProfilerState:
    """What `sys.getprofile()` gives while a C profiler is set: its own object, no function."""


# REQ-003-D195
def test_extracts_while_a_c_profiler_is_set_and_leaves_it_set() -> None:
    """REQ-003-PRS-F007: the time limit isn't applied while a profiler is set."""
    data = attached("factur-x.xml", XML)
    state = ProfilerState()
    set_profile = ctypes.pythonapi.PyEval_SetProfile
    set_profile.argtypes = [type(C_PROFILE), ctypes.py_object]
    C_PROFILE_CALLS.clear()
    set_profile(C_PROFILE, state)
    try:
        extracted = extract_xml(data)
        calls = len(C_PROFILE_CALLS)
        profiler = sys.getprofile()
    finally:
        sys.setprofile(None)
    assert extracted == XML
    assert profiler is state
    assert calls > 0


# REQ-003-D202
def test_extracts_while_a_profile_function_is_set_and_leaves_it_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """REQ-003-PRS-F007: the profile function keeps being called meanwhile, in pypdf too; the
    time limit, passed at once here, isn't applied."""
    monkeypatch.setattr("haflinger.pdf._TIME_LIMIT", 0.0)
    data = attached("factur-x.xml", XML)
    files: set[str] = set()
    sys.setprofile(lambda frame, _event, _arg: files.add(frame.f_code.co_filename))
    try:
        extracted = extract_xml(data)
        profiler = sys.getprofile()
    finally:
        sys.setprofile(None)
    assert extracted == XML
    assert profiler is not None
    assert any(file.endswith(f"{os.sep}pypdf{os.sep}_reader.py") for file in files)


# REQ-003-D201
@pytest.mark.parametrize(
    "dictionary",
    [
        b"/Filter [/FlateDecode] /DecodeParms [null] ",
        b"/Filter [/FlateDecode] /DecodeParms [<< >>] ",
        b"/Filter /FlateDecode /DecodeParms << /Predictor 1 >> ",
    ],
    ids=["array-null", "array-empty", "predictor-1"],
)
def test_extract_takes_flate_with_parameters_that_change_nothing(dictionary: bytes) -> None:
    data = with_embedded_stream(b"factur-x.xml", zlib.compress(XML), dictionary)
    assert extract_xml(data) == XML


# REQ-003-D223, REQ-003-D224
@pytest.mark.parametrize(
    "parameters",
    [b"<< /Predictor 12 /Columns 5 >>", b"<< /Columns 4 >>", b"[<< /Predictor 2 >>]"],
    ids=["png-predictor", "columns-alone", "array-tiff-predictor"],
)
def test_extract_refuses_flate_with_other_parameters(parameters: bytes) -> None:
    """REQ-003-PRS-F007: any but none or a predictor of 1, also /Columns alone, which changes
    nothing; the reason names the parameters, not FlateDecode, which Haflinger decodes."""
    dictionary = b"/Filter /FlateDecode /DecodeParms " + parameters + b" "
    data = with_embedded_stream(b"factur-x.xml", zlib.compress(XML), dictionary)
    with pytest.raises(InvoiceReadError) as refused:
        extract_xml(data)
    assert "decode parameters" in str(refused.value)
    assert "which Haflinger doesn't decode" not in str(refused.value)
    assert_no_proof_of_no_invoice(refused.value)


def embedded_relationship(pdf: bytes) -> object:
    reader = PdfReader(io.BytesIO(pdf))
    root = cast(DictionaryObject, reader.trailer["/Root"])
    names = cast(DictionaryObject, root["/Names"])
    files = cast(DictionaryObject, names["/EmbeddedFiles"])
    specification = cast(DictionaryObject, cast(ArrayObject, files["/Names"])[1].get_object())
    return specification["/AFRelationship"]


# REQ-004-D112
def test_embed_relates_the_invoice_as_alternative() -> None:
    """REQ-004-PRS-F007: ZUGFeRD 2.5.2 allows only /Alternative for EN 16931 in Germany."""
    assert embedded_relationship(embed(PDFA, XML)) == "/Alternative"


def with_page_content(base: bytes, prefix: bytes) -> bytes:
    writer = PdfWriter(clone_from=io.BytesIO(base))
    page = writer.pages[0]
    contents = page.get_contents()
    assert contents is not None
    stream = DecodedStreamObject()
    stream.set_data(prefix + contents.get_data())
    page[NameObject("/Contents")] = writer._add_object(stream)  # pyright: ignore[reportPrivateUsage]
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def with_catalogue_entry(base: bytes, key: str, value: object) -> bytes:
    writer = PdfWriter(clone_from=io.BytesIO(base))
    writer._root_object[NameObject(key)] = value  # pyright: ignore[reportPrivateUsage]
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


# REQ-004-D116
def test_embed_into_a_pdf_whose_content_holds_a_pdf_header() -> None:
    pdf = with_page_content(PDFA, b"% a comment naming %PDF-1.7\n")
    assert extract_xml(embed(pdf, XML)) == XML


# REQ-004-D117
def test_embed_into_a_pdfa_with_another_namespace_prefix() -> None:
    pdf = PDFA.replace(b"pdfaid", b"pdfaix")
    assert b'pdfaix:part="2"' in pdf
    assert extract_xml(embed(pdf, XML)) == XML


# REQ-004-D118
def test_embed_keeps_a_catalogues_named_destinations() -> None:
    page = PdfReader(io.BytesIO(PDFA)).pages[0].indirect_reference
    destinations = DictionaryObject(
        {NameObject("/chapter1"): ArrayObject([page, NameObject("/Fit")])}
    )
    result = embed(with_catalogue_entry(PDFA, "/Dests", destinations), XML)
    root = cast(DictionaryObject, PdfReader(io.BytesIO(result)).trailer["/Root"])
    assert "/chapter1" in cast(DictionaryObject, root["/Dests"])


# REQ-004-D129
def test_embed_refuses_a_description_that_only_mentions_pdfa() -> None:
    xmp = (
        b'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF'
        b' xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        b'<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
        + DESCRIPTION % b"pdfaid:part='2'"
        + b'</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
    )
    pdf = raw_pdf(
        b"<< /Type /Catalog /Pages 2 0 R /Metadata 3 0 R >>",
        b"<< /Type /Pages /Kids [] /Count 0 >>",
        b"<< /Type /Metadata /Subtype /XML /Length %d >>\nstream\n" % len(xmp)
        + xmp
        + b"\nendstream",
    )
    with pytest.raises(InvoiceWriteError, match="the input must be PDF/A"):
        embed(pdf, XML)


# REQ-004-D130, REQ-004-D131
@pytest.mark.parametrize(
    ("key", "reason"),
    [("/Names", "/Names /JavaScript"), ("/AF", "/AF")],
    ids=["name-tree", "associated-files"],
)
def test_embed_refuses_what_factur_x_drops(key: str, reason: str) -> None:
    value = (
        DictionaryObject(
            {NameObject("/JavaScript"): DictionaryObject({NameObject("/Names"): ArrayObject()})}
        )
        if key == "/Names"
        else ArrayObject()
    )
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)):
        embed(with_catalogue_entry(PDFA, key, value), XML)


# REQ-004-D135
def test_embed_takes_bt_24_exactly_as_written() -> None:
    xml = XML.replace(b">urn:cen.eu:en16931:2017<", b"> urn:cen.eu:en16931:2017\n<", 1)
    with pytest.raises(InvoiceWriteError, match="BT-24"):
        embed(PDFA, xml)


# REQ-004-D137
def test_embed_quotes_a_long_bt_24_shortened() -> None:
    """REQ-004-PRS-F007: as findings quote values."""
    xml = XML.replace(b">urn:cen.eu:en16931:2017<", b">urn:" + b"x" * 1_000_000 + b"<", 1)
    with pytest.raises(InvoiceWriteError, match="BT-24") as refusal:
        embed(PDFA, xml)
    assert len(str(refusal.value)) < 1_000
    assert "urn:xxx" in str(refusal.value)
    assert "xxx'" in str(refusal.value)


# REQ-004-D138
def test_embed_refuses_an_xml_above_the_size_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("haflinger.pdf.MAX_SIZE", len(XML) - 1)
    with pytest.raises(InvoiceWriteError, match="larger than"):
        embed(PDFA, XML)


# REQ-004-D150
def test_embed_refuses_a_result_haflinger_cant_read_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """Such as one above 100 MiB."""

    def refuse(data: bytes) -> bytes:
        raise InputTooLargeError("the input is larger than max_size")

    monkeypatch.setattr("haflinger.pdf.extract_xml", refuse)
    with pytest.raises(InvoiceWriteError, match="larger than max_size"):
        embed(PDFA, XML)


# REQ-004-D136
@pytest.mark.parametrize("split", [b"<!--x-->", b"<?x y?>"], ids=["comment", "instruction"])
def test_embed_takes_bt_24_as_kosits_scenarios_compare_it(split: bytes) -> None:
    """REQ-004-PRS-F007: in pieces, as KoSIT's validator, which then chooses no scenario."""
    xml = XML.replace(b">urn:cen.eu:en16931:2017<", b">urn:cen.eu:en16931" + split + b":2017<", 1)
    with pytest.raises(InvoiceWriteError, match="names no profile"):
        embed(PDFA, xml)


# REQ-004-D141
def test_embed_runs_ferds_rules_of_the_profile() -> None:
    """REQ-004-PRS-F005: valid by CEN's rules, but Factur-X EN 16931 doesn't use a line's VAT
    exemption reason."""
    xml = (SUITE / "01.21a-INVOICE_uncefact.xml").read_bytes()
    xml = xml.replace(
        b">urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0<",
        b">urn:cen.eu:en16931:2017<",
        1,
    )
    with pytest.raises(InvoiceWriteError) as refusal:
        embed(PDFA, xml)
    assert any("ExemptionReason" in finding.text for finding in refusal.value.findings)


# REQ-004-D139
def test_embed_refuses_xml_breaking_factur_xs_schema() -> None:
    xml = XML.replace(
        b"<ram:ID>123456XX</ram:ID>", b"<ram:ID>123456XX</ram:ID><ram:Name>Rechnung</ram:Name>", 1
    )
    with pytest.raises(InvoiceWriteError) as refusal:
        embed(PDFA, xml)
    assert any(
        f.rule == "HAFL-XSD" and f.text.startswith("Factur-X EN 16931 XML Schema: ")
        for f in refusal.value.findings
    )


ZUGFERD_2 = "urn:zugferd:pdfa:CrossIndustryDocument:invoice:2p0#"
SCHEMA = f"no PDF/A extension schema of {FACTUR_X} naming"


@pytest.fixture(scope="module")
def embedded_xmp() -> str:
    """The XMP metadata of the PDF embed writes with the release of factur-x the tests run with."""
    xmp = PdfReader(io.BytesIO(embed(PDFA, XML))).xmp_metadata
    assert xmp is not None
    return xmp.stream.get_data().decode()


def with_xmp(pdf: bytes, *replacements: tuple[str, str]) -> bytes:
    """`pdf` with the first `old` of each `(old, new)` in its XMP metadata replaced by `new`."""
    writer = PdfWriter(clone_from=io.BytesIO(pdf))
    stream = cast(StreamObject, writer._root_object["/Metadata"].get_object())  # pyright: ignore[reportPrivateUsage]
    xmp = stream.get_data().decode()
    for old, new in replacements:
        xmp = xmp.replace(old, new, 1)
    stream.set_data(xmp.encode())
    result = io.BytesIO()
    writer.write(result)
    return result.getvalue()


def with_relationship(pdf: bytes, relationship: str, *, associated: bool) -> bytes:
    """`pdf` with its embedded file related as `relationship`, and without the catalogue's
    associated files (`/AF`) unless `associated`."""
    writer = PdfWriter(clone_from=io.BytesIO(pdf))
    root = writer._root_object  # pyright: ignore[reportPrivateUsage]
    files = cast(DictionaryObject, cast(DictionaryObject, root["/Names"])["/EmbeddedFiles"])
    specification = cast(DictionaryObject, cast(ArrayObject, files["/Names"])[1].get_object())
    specification[NameObject("/AFRelationship")] = NameObject(relationship)
    if not associated:
        del root["/AF"]
    result = io.BytesIO()
    writer.write(result)
    return result.getvalue()


def factur_x_writing(monkeypatch: pytest.MonkeyPatch, change: Callable[[bytes], bytes]) -> None:
    """factur-x as another release might write: the PDF the tests' release writes, changed by
    `change`."""
    generate = facturx.generate_from_file

    def other_release(pdf_file: str, xml: bytes, **kwargs: Any) -> None:
        generate(pdf_file, xml, **kwargs)
        target = Path(cast(str, kwargs["output_pdf_file"]))
        target.write_bytes(change(target.read_bytes()))

    monkeypatch.setattr(facturx, "generate_from_file", other_release)


# REQ-004-D143, REQ-004-D144, REQ-004-D145, REQ-004-D146
@pytest.mark.parametrize(
    ("replacements", "reason"),
    [
        (
            [("<fx:ConformanceLevel>EN 16931<", "<fx:ConformanceLevel>BASIC<")],
            "fx:ConformanceLevel ['BASIC'] instead of 'EN 16931'",
        ),
        (
            [("<fx:DocumentFileName>factur-x.xml<", "<fx:DocumentFileName>invoice.xml<")],
            "fx:DocumentFileName ['invoice.xml'] instead of 'factur-x.xml'",
        ),
        ([("<fx:Version>1.0<", "<fx:Version>1p0<")], "fx:Version ['1p0'] instead of '1.0'"),
        (
            [("<fx:DocumentType>INVOICE<", "<fx:DocumentType>ORDER<")],
            "fx:DocumentType ['ORDER'] instead of 'INVOICE'",
        ),
        ([("<fx:Version>1.0</fx:Version>", "")], "fx:Version [] instead of '1.0'"),
        (
            [
                (
                    "<fx:Version>1.0</fx:Version>",
                    "<fx:Version>1.0</fx:Version><fx:Version>2.0</fx:Version>",
                )
            ],
            "fx:Version ['1.0', '2.0'] instead of '1.0'",
        ),
        (
            [(f'xmlns:fx="{FACTUR_X}"', f'xmlns:fx="{ZUGFERD_2}"')],
            "fx:ConformanceLevel [] instead of 'EN 16931'",
        ),
        ([("<pdfaid:part>3<", "<pdfaid:part>2<")], "pdfaid:part ['2'] instead of '3'"),
        (
            [
                (
                    "<pdfaid:part>3</pdfaid:part>",
                    "<pdfaid:part>3</pdfaid:part><pdfaid:part>2</pdfaid:part>",
                )
            ],
            "pdfaid:part ['3', '2'] instead of '3'",
        ),
        (
            [("<pdfaid:conformance>B<", "<pdfaid:conformance>A<")],
            "pdfaid:conformance ['A'] instead of 'B'",
        ),
        (
            [("<pdfaid:conformance>B</pdfaid:conformance>", "")],
            "pdfaid:conformance [] instead of 'B'",
        ),
        (
            [(f"<pdfaSchema:namespaceURI>{FACTUR_X}<", "<pdfaSchema:namespaceURI>urn:example<")],
            SCHEMA,
        ),
        ([("<pdfaProperty:name>Version<", "<pdfaProperty:name>Release<")], SCHEMA),
        ([("</x:xmpmeta>", "")], "the written PDF's XMP metadata isn't readable"),
    ],
    ids=[
        "profile",
        "file-name",
        "version",
        "document-type",
        "no-version",
        "two-versions",
        "zugferd-2-namespace",
        "pdfa-2",
        "two-pdfa-parts",
        "pdfa-3a",
        "no-pdfa-conformance",
        "schema-of-another-namespace",
        "schema-without-version",
        "unreadable",
    ],
)
def test_embed_refuses_a_result_whose_xmp_differs(
    monkeypatch: pytest.MonkeyPatch,
    embedded_xmp: str,
    replacements: list[tuple[str, str]],
    reason: str,
) -> None:
    for old, _ in replacements:
        assert embedded_xmp.count(old) == 1, old
    factur_x_writing(monkeypatch, lambda pdf: with_xmp(pdf, *replacements))
    with pytest.raises(InvoiceWriteError, match=re.escape(reason)):
        embed(PDFA, XML)


# REQ-004-D120
@pytest.mark.parametrize(
    "replacements",
    [
        [
            (
                "<rdf:Description>\n      <fx:DocumentType>INVOICE</fx:DocumentType>",
                '<rdf:Description fx:DocumentType="INVOICE">',
            )
        ],
        [
            (f'xmlns:fx="{FACTUR_X}"', f'xmlns:fx="{FACTUR_X}" xmlns:zf="{FACTUR_X}"'),
            ("<fx:Version>1.0</fx:Version>", "<zf:Version>1.0</zf:Version>"),
        ],
    ],
    ids=["as-an-attribute", "another-prefix"],
)
def test_embed_takes_a_result_whose_xmp_says_the_same_otherwise(
    monkeypatch: pytest.MonkeyPatch, embedded_xmp: str, replacements: list[tuple[str, str]]
) -> None:
    for old, _ in replacements:
        assert embedded_xmp.count(old) == 1, old
    factur_x_writing(monkeypatch, lambda pdf: with_xmp(pdf, *replacements))
    assert xmp_values(embed(PDFA, XML), FACTUR_X) == {
        "ConformanceLevel": ["EN 16931"],
        "DocumentFileName": ["factur-x.xml"],
        "DocumentType": ["INVOICE"],
        "Version": ["1.0"],
    }


# REQ-004-D121
def test_embed_replaces_the_xmp_metadata() -> None:
    marker = "<!-- the input's own -->"
    pdf = with_xmp(PDFA, ("</rdf:RDF>", f"{marker}</rdf:RDF>"))

    def xmp(data: bytes) -> str:
        metadata = PdfReader(io.BytesIO(data)).xmp_metadata
        assert metadata is not None
        return metadata.stream.get_data().decode()

    assert marker in xmp(pdf)
    assert marker not in xmp(embed(pdf, XML))


# REQ-004-D147
@pytest.mark.parametrize(
    ("relationship", "associated"),
    [("/Data", True), ("/Alternative", False)],
    ids=["data", "no-associated-files"],
)
def test_embed_refuses_a_result_that_doesnt_relate_the_invoice_as_alternative(
    monkeypatch: pytest.MonkeyPatch, relationship: str, associated: bool
) -> None:
    factur_x_writing(
        monkeypatch, lambda pdf: with_relationship(pdf, relationship, associated=associated)
    )
    with pytest.raises(InvoiceWriteError, match="doesn't relate the invoice as /Alternative"):
        embed(PDFA, XML)


# REQ-004-D119
def test_embed_takes_an_attachment_over_ten_megabytes() -> None:
    """factur-x would parse the XML with libxml2's limit on a text; embed gives it the metadata."""
    attachment = (
        b"<ram:AdditionalReferencedDocument><ram:IssuerAssignedID>A1</ram:IssuerAssignedID>"
        b"<ram:TypeCode>916</ram:TypeCode>"
        b'<ram:AttachmentBinaryObject mimeCode="application/pdf" filename="a.pdf">'
        + b"QUFB" * 2_750_000
        + b"</ram:AttachmentBinaryObject></ram:AdditionalReferencedDocument>"
    )
    xml = XML.replace(
        b"</ram:ApplicableHeaderTradeAgreement>",
        attachment + b"</ram:ApplicableHeaderTradeAgreement>",
        1,
    )
    assert extract_xml(embed(PDFA, xml), max_size=len(xml)) == xml


# REQ-001-D092
def test_extract_reads_input_as_large_as_max_size() -> None:
    """REQ-001-PRS-NF003: just below the limit, for extract_xml."""
    pdf = with_embedded_stream(b"factur-x.xml", zlib.compress(XML), b"/Filter /FlateDecode ")
    assert extract_xml(pdf, max_size=len(XML)) == XML
    assert extract_xml(attached("factur-x.xml", XML), max_size=len(XML) + 10**6) == XML


# The mutation run of 2026-12-01


# REQ-003-D177, REQ-003-D191
@pytest.mark.parametrize(
    ("data", "found"),
    [
        (PDFA, "none"),
        (
            with_catalogue_entry(
                PDFA,
                "/Names",
                DictionaryObject(
                    {
                        NameObject("/JavaScript"): DictionaryObject(
                            {NameObject("/Names"): ArrayObject()}
                        )
                    }
                ),
            ),
            "none",
        ),
        (attached("b.pdf", b"b", base=attached("a.pdf", b"a")), "a.pdf, b.pdf"),
    ],
    ids=["no-names", "no-embedded-files", "other-files"],
)
def test_extract_names_the_embedded_files_when_none_is_the_invoice(data: bytes, found: str) -> None:
    """REQ-003-PRS-F007: a PDF without attachments is the commonest wrong input."""
    reason = (
        "the PDF holds no invoice under the names ZUGFeRD-invoice.xml, factur-x.xml,"
        f" xrechnung.xml, zugferd-invoice.xml; its embedded files: {found}"
    )
    with pytest.raises(NoInvoiceError, match=re.escape(reason)):
        extract_xml(data)
    with pytest.raises(NoInvoiceError, match=re.escape(reason)):
        read_invoice(data)


# REQ-003-D189
def test_extracts_the_invoice_among_other_embedded_files() -> None:
    data = attached("factur-x.xml", XML, base=attached("b.pdf", b"b", base=attached("a.pdf", b"a")))
    assert extract_xml(data) == XML


# REQ-003-D189
def test_the_file_specification_names_the_invoice_not_the_trees_key() -> None:
    data = raw_pdf(CATALOGUE, PAGES, b"<< /Names [(Attachment 1) 4 0 R] >>", FILESPEC % 5, STREAM)
    assert extract_xml(data) == XML


# REQ-003-D204
def test_the_trees_key_names_the_invoice_where_the_file_specification_has_no_name() -> None:
    specification = b"<< /Type /Filespec /EF << /F 5 0 R >> >>"
    assert extract_xml(raw_pdf(CATALOGUE, PAGES, LEAF, specification, STREAM)) == XML


# REQ-003-D205
def test_an_invoice_outside_the_tree_of_embedded_files_isnt_looked_for() -> None:
    """The catalogue's /AF alone names it."""
    data = raw_pdf(b"<< /Type /Catalog /Pages 2 0 R /AF [3 0 R] >>", PAGES, FILESPEC % 4, STREAM)
    with pytest.raises(NoInvoiceError, match="its embedded files: none"):
        extract_xml(data)


# REQ-003-D206, REQ-003-D223
def test_an_object_stream_of_more_than_2_mb_is_refused() -> None:
    """Just under it, the PDF is read, and holds no invoice."""
    with pytest.raises(NoInvoiceError):
        extract_xml(object_stream_bomb(1, 1_990_000))
    with pytest.raises(InvoiceReadError) as refused:
        extract_xml(object_stream_bomb(1, 2_100_000))
    assert_no_proof_of_no_invoice(refused.value)


def tree_of_leaves(leaves: int, invoice: int) -> bytes:
    """A tree of embedded files whose root has `leaves` leaves, all empty but the one at
    position `invoice`, which holds the invoice: `leaves + 2` entries, nodes and the file."""
    file = 4 + leaves
    kids = b" ".join(b"%d 0 R" % (4 + leaf) for leaf in range(leaves))
    return raw_pdf(
        CATALOGUE,
        PAGES,
        b"<< /Kids [" + kids + b"] >>",
        *(
            b"<< /Names [(factur-x.xml) %d 0 R] >>" % file
            if leaf == invoice
            else b"<< /Names [] >>"
            for leaf in range(leaves)
        ),
        FILESPEC % (file + 1),
        STREAM,
    )


# REQ-003-D190, REQ-003-D223
@pytest.mark.parametrize("invoice", [0, 97], ids=["invoice-in-first-leaf", "invoice-in-last-leaf"])
def test_a_tree_of_100_entries_is_read_and_101_refused(invoice: int) -> None:
    """REQ-003-PRS-F007: nodes count as entries; the invoice in the first leaf and in the last
    makes the 100th entry read the invoice in one case and a node in the other."""
    assert extract_xml(tree_of_leaves(98, invoice)) == XML
    with pytest.raises(InvoiceReadError, match="more than 100 entries") as refused:
        extract_xml(tree_of_leaves(99, invoice))
    assert_no_proof_of_no_invoice(refused.value)


# REQ-004-D115
@pytest.mark.parametrize("part", [b"1", b"2", b"3"])
def test_embed_takes_each_pdfa_part(part: bytes) -> None:
    assert PDFA.count(b'pdfaid:part="2"') == 1
    pdf = PDFA.replace(b'pdfaid:part="2"', b'pdfaid:part="%s"' % part)
    assert extract_xml(embed(pdf, XML)) == XML


# REQ-001-D085
def test_embed_leaves_no_file_behind(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """REQ-001-PRS-NF001: factur-x works in a private temporary directory, not the working one,
    which is removed afterwards."""
    work, temporary = tmp_path / "work", tmp_path / "temporary"
    work.mkdir()
    temporary.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setattr(tempfile, "tempdir", str(temporary))
    embed(PDFA, XML)
    assert list(work.iterdir()) == []
    assert list(temporary.iterdir()) == []


# REQ-001-D086
def test_embed_opens_no_network_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    """REQ-001-PRS-NF001: factur-x's check against a Saxon server would only log its failure."""
    addresses: list[object] = []
    connect = socket.socket.connect

    def refused(self: socket.socket, address: Any) -> None:
        if self.family not in (socket.AF_INET, socket.AF_INET6):
            return connect(self, address)
        addresses.append(address)
        raise ConnectionRefusedError(address)

    def unresolved(host: Any, *args: Any, **kwargs: Any) -> list[Any]:
        addresses.append(host)
        raise socket.gaierror(host)

    monkeypatch.setattr(socket.socket, "connect", refused)
    monkeypatch.setattr(socket.socket, "connect_ex", refused)
    monkeypatch.setattr(socket, "getaddrinfo", unresolved)
    assert extract_xml(embed(PDFA, XML)) == XML
    assert addresses == []


# REQ-004-D123
@pytest.mark.parametrize(
    ("code", "kind"), [("380", "Invoice"), ("381", "Refund"), ("384", "Invoice")]
)
def test_embed_names_the_document_by_its_type_code(code: str, kind: str) -> None:
    """REQ-004-PRS-F007: as factur-x names it, `Refund` for a credit note and `Invoice` else."""
    xml = XML.replace(b"<ram:TypeCode>380<", f"<ram:TypeCode>{code}<".encode(), 1)
    info = PdfReader(io.BytesIO(embed(PDFA, xml))).metadata
    assert info is not None
    assert info["/Title"] == f"[Seller name]: {kind} 123456XX"
    assert info["/Subject"] == f"{kind} 123456XX dated 2016-04-04 issued by [Seller name]"
    assert info["/Keywords"] == f"{kind}, Factur-X"


def shifted(pdf: bytes) -> bytes:
    """`pdf` with a comment after its header, so that every offset of its cross-reference table
    is off, which a lenient reader repairs."""
    end = pdf.index(b"\n") + 1
    return pdf[:end] + b"% shifted\n" + pdf[end:]


# REQ-004-D148
def test_embed_refuses_a_result_a_strict_reader_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    factur_x_writing(monkeypatch, shifted)
    with pytest.raises(InvoiceWriteError, match="can't be read back"):
        embed(PDFA, XML)


def with_another_file(pdf: bytes) -> bytes:
    return attached("readme.txt", b"x", base=pdf)


def with_invoice_written_otherwise(pdf: bytes) -> bytes:
    """`pdf` whose embedded invoice is the same XML with line breaks between its elements."""
    writer = PdfWriter(clone_from=io.BytesIO(pdf))
    tree = cast(DictionaryObject, writer.root_object["/Names"])["/EmbeddedFiles"]
    names = cast(ArrayObject, cast(DictionaryObject, tree.get_object())["/Names"])
    files = cast(DictionaryObject, cast(DictionaryObject, names[1].get_object())["/EF"])
    cast(StreamObject, files["/F"].get_object()).set_data(XML.replace(b"><", b">\n<"))
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def with_invoice_under_another_name(pdf: bytes) -> bytes:
    """`pdf` whose embedded invoice is named `xrechnung.xml`, another name reading takes."""
    writer = PdfWriter(clone_from=io.BytesIO(pdf))
    tree = cast(DictionaryObject, writer.root_object["/Names"])["/EmbeddedFiles"]
    names = cast(ArrayObject, cast(DictionaryObject, tree.get_object())["/Names"])
    specification = cast(DictionaryObject, names[1].get_object())
    names[0] = TextStringObject("xrechnung.xml")
    for key in ("/F", "/UF"):
        specification[NameObject(key)] = TextStringObject("xrechnung.xml")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


# REQ-004-D149
@pytest.mark.parametrize(
    "change",
    [with_another_file, with_invoice_written_otherwise, with_invoice_under_another_name],
    ids=["another-file", "xml-written-otherwise", "another-name"],
)
def test_embed_refuses_a_result_that_doesnt_carry_the_invoice_as_given(
    monkeypatch: pytest.MonkeyPatch, change: Callable[[bytes], bytes]
) -> None:
    factur_x_writing(monkeypatch, change)
    with pytest.raises(InvoiceWriteError, match="doesn't carry the invoice as given"):
        embed(PDFA, XML)


# ITEM-014: refusals a caller tells apart


# REQ-003-D198
# REQ-002-D017, REQ-002-D176
# REQ-001-D036
def test_the_refusals_a_caller_tells_apart_are_read_refusals() -> None:
    """REQ-003-PRS-F007, REQ-001-PRS-NF003: a caller catching InvoiceReadError still catches
    them."""
    assert issubclass(NoInvoiceError, InvoiceReadError)
    assert issubclass(InputTooLargeError, InvoiceReadError)
    assert issubclass(TimeLimitError, InvoiceReadError)
    assert not issubclass(NoInvoiceError, InputTooLargeError)
    assert not issubclass(InputTooLargeError, NoInvoiceError)


# REQ-003-D197
def test_an_xml_under_another_name_is_no_invoice() -> None:
    """REQ-003-PRS-F007: the four names set what Haflinger takes for the invoice."""
    with pytest.raises(NoInvoiceError, match=re.escape("its embedded files: invoice.xml")):
        extract_xml(attached("invoice.xml", XML))


# REQ-003-D193, REQ-003-D223
@pytest.mark.parametrize(
    "data",
    [
        raw_pdf(b"(not a dictionary)", PAGES),
        raw_pdf(b"<< /Type /Catalog /Pages 2 0 R /Names (x) >>", PAGES),
        raw_pdf(b"<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles (x) >> >>", PAGES),
        raw_pdf(CATALOGUE, PAGES, b"<< /Kids (x) >>"),
        raw_pdf(CATALOGUE, PAGES, b"<< /Kids [(x)] >>"),
        raw_pdf(CATALOGUE, PAGES, b"<< /Names (x) >>"),
        raw_pdf(CATALOGUE, PAGES, b"<< /Names [(factur-x.xml) (x)] >>"),
        raw_pdf(CATALOGUE, PAGES, b"<< /Names [(factur-x.xml)] >>"),
    ],
    ids=[
        "catalogue",
        "names",
        "tree",
        "kids",
        "node",
        "node-names",
        "file-specification",
        "name-without-file-specification",
    ],
)
def test_a_broken_tree_is_no_proof_of_no_invoice(data: bytes) -> None:
    """REQ-003-PRS-F007: what isn't of its type may have led to the invoice; the PDF is
    broken."""
    with pytest.raises(InvoiceReadError, match="is broken") as refused:
        extract_xml(data)
    assert_no_proof_of_no_invoice(refused.value)


# REQ-003-D194
@pytest.mark.parametrize(
    "data",
    [
        raw_pdf(b"<< /Type /Catalog /Pages 2 0 R /Names null >>", PAGES),
        raw_pdf(b"<< /Type /Catalog /Pages 2 0 R /Names 9 0 R >>", PAGES),
        raw_pdf(b"<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles 9 0 R >> >>", PAGES),
        raw_pdf(CATALOGUE, PAGES, b"<< /Kids null >>"),
        raw_pdf(CATALOGUE, PAGES, b"<< /Kids [9 0 R null] >>"),
        raw_pdf(CATALOGUE, PAGES, b"<< /Names 9 0 R >>"),
        raw_pdf(CATALOGUE, PAGES, b"<< /Names [(factur-x.xml) 9 0 R (a.pdf) null] >>"),
    ],
    ids=["names", "names-missing", "tree", "kids", "node", "node-names", "file-specification"],
)
def test_a_null_or_a_missing_object_is_not_given(data: bytes) -> None:
    """REQ-003-PRS-F007: as the PDF format has it (ISO 32000-1, 7.3.9, 7.3.10)."""
    with pytest.raises(NoInvoiceError, match=re.escape("its embedded files: none")):
        extract_xml(data)
