"""Skonto in the payment terms (BT-20), in the form XRechnung's rule BR-DE-18 checks
(REQ-001-PRS-F008)."""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import cast

from haflinger._errors import InvoiceWriteError
from haflinger._xml import XML_WHITESPACE, quoted

# BR-DE-18's form of one line; nine digits of days at most, so that outside input converts no
# number without bound.
_LINE = re.compile(
    r"#SKONTO#TAGE=([0-9]{1,9})#PROZENT=([0-9]+\.[0-9]{2})(?:#BASISBETRAG=(-?[0-9]+\.[0-9]{2}))?#"
)
_MAX_DAYS = 999_999_999


@dataclass(frozen=True)
class Skonto:
    """One discount for early payment: `days` (`TAGE`), `percent` (`PROZENT`) and
    `base_amount` (`BASISBETRAG`), given only where the discount applies to less than the
    amount due (BT-115). XRechnung doesn't say from which date the days count."""

    days: int
    percent: Decimal
    base_amount: Decimal | None = None


def skonto_terms(*skontos: Skonto) -> str | None:
    """The lines of BT-20 that state `skontos`, in XRechnung's form and their order, joined by a
    line feed, or `None` for none, as a missing BT-20 is; `write_cii` adds the line feed after
    the last. Raises `InvoiceWriteError` naming BT-20 for a value it can't write as given, as one
    it would have to round or one `read_skonto` wouldn't read."""
    return "\n".join(_line(skonto) for skonto in skontos) or None


def _line(skonto: object) -> str:
    if not isinstance(skonto, Skonto):
        raise InvoiceWriteError(f"BT-20 Skonto is not a Skonto: {quoted(skonto)}")
    days = cast(object, skonto.days)  # a caller may pass anything
    if not isinstance(days, int) or isinstance(days, bool) or not 0 <= days <= _MAX_DAYS:
        raise InvoiceWriteError(
            f"BT-20 Skonto days are not an int from 0 to {_MAX_DAYS:,}: {quoted(days)}"
        )
    line = f"#SKONTO#TAGE={days}#PROZENT={_cents(skonto.percent, 'percentage', signed=False)}#"
    if skonto.base_amount is not None:
        line += f"BASISBETRAG={_cents(skonto.base_amount, 'base amount', signed=True)}#"
    return line


def _cents(value: object, name: str, *, signed: bool) -> str:
    """`value` with two decimal places, refused where that would round it."""
    unsigned = not signed
    if not isinstance(value, Decimal) or not value.is_finite() or (unsigned and value.is_signed()):
        kind = "a finite Decimal" if signed else "a finite Decimal without a minus sign"
        raise InvoiceWriteError(f"BT-20 Skonto {name} is not {kind}: {quoted(value)}")
    # By its digits, not by quantize(), which depends on the context's precision.
    _, digits, exponent = value.as_tuple()
    beyond = -2 - cast(int, exponent)
    if beyond > 0 and any(digits[-beyond:]):
        raise InvoiceWriteError(
            f"BT-20 Skonto {name} has more than two decimal places: {quoted(value)}"
        )
    return f"{value:.2f}"


def read_skonto(payment_terms: str | None) -> tuple[Skonto, ...]:
    """The discounts the lines of BT-20 state in XRechnung's form, in order: the days as a number,
    the percentage and the base amount as written; a line of any other form is not read."""
    if payment_terms is None:
        return ()
    skontos: list[Skonto] = []
    # Split as BR-DE-18 splits, at line feeds only.
    for line in re.split(r"\r?\n", payment_terms):
        match = _LINE.fullmatch(line.strip(XML_WHITESPACE))
        if match:
            days, percent, base = match.groups()
            skontos.append(
                Skonto(int(days), Decimal(percent), None if base is None else Decimal(base))
            )
    return tuple(skontos)
