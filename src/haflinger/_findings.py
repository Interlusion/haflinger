"""Findings: failed rules of a validation, and the problems Haflinger itself reports (REQ-002)."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

type Flag = Literal["fatal", "error", "warning", "information"]


@dataclass(frozen=True, kw_only=True)
class Finding:
    """One finding (REQ-002-PRS-F002). Haflinger's own rules start with `HAFL-`
    (REQ-002-PRS-F010). `terms` are the business terms it concerns, empty where none is known
    (REQ-002-PRS-F016)."""

    rule: str
    flag: Flag
    location: str
    text: str
    terms: tuple[str, ...] = ()


# A business term's ID by itself, so that `XXBT-147XX` names none.
TERM = re.compile(r"\bB[TG]-(?:X-)?[0-9]+(?:-[0-9]+)?\b")


def named_terms(text: str) -> tuple[str, ...]:
    """The terms `text` names, in order, each once."""
    return tuple(dict.fromkeys(TERM.findall(text)))


# The terms of rules whose text names none and whose location gives none: each checks that a
# term is there and is located at the element of its party or payment means (REQ-002-PRS-F016).
RULE_TERMS: dict[str, tuple[str, ...]] = {
    "PEPPOL-EN16931-R010": ("BT-49",),  # the buyer's electronic address
    "PEPPOL-EN16931-R020": ("BT-34",),  # the seller's electronic address
    "PEPPOL-EN16931-R061": ("BT-89",),  # a direct debit's mandate reference
}


def rule_terms(finding: Finding) -> tuple[str, ...]:
    """The terms a rule's finding concerns by the rule alone: those its text names, or else
    those the table above gives its rule."""
    return named_terms(finding.text) or RULE_TERMS.get(finding.rule, ())


# The flags that make an invoice invalid (REQ-002-PRS-F002).
INVALID: frozenset[Flag] = frozenset({"fatal", "error"})


def is_valid(findings: Iterable[Finding]) -> bool:
    """Whether `validate`'s findings leave their invoice valid: none has the flag `fatal` or
    `error` (REQ-002-PRS-F002)."""
    return not any(finding.flag in INVALID for finding in findings)
