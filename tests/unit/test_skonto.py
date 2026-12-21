"""Skonto in the payment terms (BT-20), in XRechnung's form (REQ-001-PRS-F008)."""

from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

import pytest

from haflinger import InvoiceWriteError, Skonto, read_invoice, read_skonto, skonto_terms, write_cii

ROOT = Path(__file__).resolve().parents[2]
STANDARD = ROOT / "tests/data/kosit-testsuite/instances/standard"
KOSIT_01_10A = (
    Skonto(days=7, percent=Decimal("2.00")),
    Skonto(days=14, percent=Decimal("1.00")),
    Skonto(days=30, percent=Decimal("0.00")),
)
LINES_01_10A = (
    "#SKONTO#TAGE=7#PROZENT=2.00#\n#SKONTO#TAGE=14#PROZENT=1.00#\n#SKONTO#TAGE=30#PROZENT=0.00#"
)
WITH_BASE = Skonto(days=10, percent=Decimal("3.00"), base_amount=Decimal("1000.00"))


# REQ-001-D042
def test_the_lines_of_kosits_case() -> None:
    assert skonto_terms(*KOSIT_01_10A) == LINES_01_10A


# REQ-001-D043
def test_a_base_amount_and_two_decimal_places() -> None:
    assert skonto_terms(WITH_BASE) == "#SKONTO#TAGE=10#PROZENT=3.00#BASISBETRAG=1000.00#"
    assert skonto_terms(Skonto(days=14, percent=Decimal(2))) == "#SKONTO#TAGE=14#PROZENT=2.00#"
    negative = Skonto(days=14, percent=Decimal("2"), base_amount=Decimal("-5.5"))
    assert skonto_terms(negative) == "#SKONTO#TAGE=14#PROZENT=2.00#BASISBETRAG=-5.50#"


# REQ-001-D044
def test_no_skonto_no_payment_terms() -> None:
    """None, as a missing BT-20 is, which write_cii takes where it refuses an empty one."""
    assert skonto_terms() is None


# REQ-001-D045, REQ-001-D046, REQ-001-D047, REQ-001-D048, REQ-001-D049
@pytest.mark.parametrize(
    "skonto",
    [
        Skonto(days=14, percent=Decimal("2.125")),
        Skonto(days=14, percent=Decimal("-2.00")),
        Skonto(days=14, percent=Decimal("-0.00")),
        Skonto(days=14, percent=Decimal("Infinity")),
        Skonto(days=14, percent=Decimal("2.00"), base_amount=Decimal("1.005")),
        Skonto(days=14, percent=Decimal("2.00"), base_amount=Decimal("NaN")),
        Skonto(days=14, percent=Decimal("2.00"), base_amount=cast(Any, 5.0)),
        Skonto(days=14, percent=cast(Any, 2.0)),
        Skonto(days=-1, percent=Decimal("2.00")),
        Skonto(days=1_000_000_000, percent=Decimal("2.00")),
        Skonto(days=cast(Any, True), percent=Decimal("2.00")),
        cast(Any, "#SKONTO#TAGE=14#PROZENT=2.00#"),
    ],
)
def test_a_value_that_isnt_one_is_refused(skonto: Skonto) -> None:
    with pytest.raises(InvoiceWriteError, match="BT-20"):
        skonto_terms(skonto)


# REQ-001-D050
@pytest.mark.parametrize("name", ["01.10a-INVOICE_uncefact.xml", "01.10a-INVOICE_ubl.xml"])
def test_kosits_case_read(name: str) -> None:
    invoice = read_invoice((STANDARD / name).read_bytes()).invoice
    assert read_skonto(invoice.payment_terms) == KOSIT_01_10A


# REQ-001-D051, REQ-001-D052, REQ-001-D053
def test_what_isnt_a_skonto_line_isnt_read() -> None:
    terms = "\n".join(
        [
            "Zahlbar innerhalb von 30 Tagen",
            "  #SKONTO#TAGE=10#PROZENT=3.00#BASISBETRAG=1000.00#  ",
            "#skonto#tage=7#prozent=2.00#",
            "#SKONTO#TAGE=7#PROZENT=2.0#",
            "#SKONTO#TAGE=1234567890#PROZENT=2.00#",
            "#SKONTO#TAGE=7#PROZENT=2.00#",
        ]
    )
    assert read_skonto(terms) == (WITH_BASE, Skonto(days=7, percent=Decimal("2.00")))
    assert read_skonto(None) == ()


# REQ-001-D054
def test_lines_written_read_the_same() -> None:
    skontos = (*KOSIT_01_10A, WITH_BASE)
    assert read_skonto(skonto_terms(*skontos)) == skontos


# REQ-004-D076
# REQ-001-D055
def test_an_xrechnung_invoice_with_them_passes_the_rules() -> None:
    """write_cii hands out only an invoice that passes the official rules, BR-DE-18 included."""
    invoice = read_invoice((STANDARD / "01.01a-INVOICE_uncefact.xml").read_bytes()).invoice
    terms = skonto_terms(*KOSIT_01_10A, WITH_BASE)
    written = read_invoice(write_cii(replace(invoice, payment_terms=terms))).invoice
    assert read_skonto(written.payment_terms) == (*KOSIT_01_10A, WITH_BASE)
