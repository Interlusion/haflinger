"""FeRD's sample invoices, from the maintainer's copy of the ZUGFeRD package: no terms name the
samples, so they aren't vendored (ITEM-002). Skipped unless HAFLINGER_FERD_PACKAGE names the
unpacked package (REQ-002-PRS-F007, REQ-003-PRS-F003, REQ-003-PRS-F007)."""

import os
from datetime import date
from pathlib import Path

import pytest

from haflinger import read_invoice, validate
from haflinger.pdf import extract_xml

PACKAGE = Path(os.environ.get("HAFLINGER_FERD_PACKAGE", "/nonexistent"))
EXAMPLES = PACKAGE / "Examples"
PROFILES = ["0. MINIMUM", "1. BASIC WL", "2. BASIC", "3. EN16931", "4. EXTENDED"]
SAMPLES = sorted(path for profile in PROFILES for path in (EXAMPLES / profile).glob("*/*.xml"))

pytestmark = pytest.mark.skipif(
    not EXAMPLES.is_dir(), reason="HAFLINGER_FERD_PACKAGE names no unpacked ZUGFeRD package"
)


def test_the_samples_are_there() -> None:
    """ZUGFeRD 2.5.2: 2 MINIMUM, 2 BASIC WL, 3 BASIC, 25 EN 16931 and 25 EXTENDED samples."""
    counts = [len(list((EXAMPLES / profile).glob("*/*.xml"))) for profile in PROFILES]
    assert counts == [2, 2, 3, 25, 25]


# REQ-003-D147
def test_two_payment_terms_give_a_payment_schedule() -> None:
    """REQ-003-PRS-F015: sample X07 of EXTENDED holds two payment terms; BT-9 is the first's."""
    (path,) = (EXAMPLES / "4. EXTENDED/X07_Fremdwaehrung").glob("*.xml")
    result = read_invoice(path.read_bytes())
    assert result.invoice.due_date == date(2025, 12, 31)
    first, _ = result.invoice.payment_schedule
    assert first.due_date == result.invoice.due_date
    assert result.findings == ()


def name(path: Path) -> str:
    return f"{path.parent.parent.name}/{path.name}"


# REQ-003-D163
# REQ-002-D061
@pytest.mark.parametrize("path", SAMPLES, ids=name)
def test_every_sample_is_valid_with_its_profiles_rules(path: Path) -> None:
    findings = validate(path.read_bytes())
    assert [f for f in findings if f.flag in ("fatal", "error")] == []
    assert "HAFL-PROFILE" not in {finding.rule for finding in findings}


# REQ-003-D186
@pytest.mark.parametrize("path", SAMPLES, ids=name)
def test_every_sample_reads_like_its_pdf(path: Path) -> None:
    """The PDF next to each XML embeds it: the model read from the PDF is that of the XML."""
    pdfs = sorted(path.parent.glob("*.pdf"))
    xml = path.read_bytes()
    for pdf in pdfs:
        data = pdf.read_bytes()
        if extract_xml(data) == xml:
            assert read_invoice(data) == read_invoice(xml)
            return
    pytest.skip(f"no PDF next to {path.name} embeds it")


# REQ-003-D163
@pytest.mark.parametrize("profile", PROFILES[:2])
def test_minimum_and_basic_wl_read_without_lines(profile: str) -> None:
    """REQ-003-PRS-F003: what EN 16931 requires but the profile leaves out is missing, without a
    refusal or a finding."""
    paths = list((EXAMPLES / profile).glob("*/*.xml"))
    assert paths
    for path in paths:
        result = read_invoice(path.read_bytes())
        assert result.invoice.lines == ()
        assert result.findings == ()
        assert result.invoice.totals is not None
