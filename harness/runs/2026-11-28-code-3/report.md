# Code lens: 2026-11-28-code-3

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 0 | 0 |
| missed-pattern | 1 | 1 |
| rule-twice | 0 | 0 |
| wrong-outcome | 0 | 0 |
| all | 1 | 1 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/pdf.py:embed` | REQ-004-PRS-F007 | embed decides that the XML's BT-24 is exactly `urn:cen.eu:en16931:2017` from ElementTree's `.text`, which leaves out comments and processing instructions and so joins the text around them. Every other place that matches BT-24 against a profile goes through `_validation.rule_set` / `_as_written`, which compares the pieces as written, as KoSIT does. So embed accepts and wraps an invoice whose BT-24 KoSIT's validator matches to no scenario, and that Haflinger's own `validate` reports as naming no profile. | Test in tests/unit/test_pdf.py: `xml = XML.replace(b"<ram:ID>urn:cen.eu:en16931:2017</ram:ID>", b"<ram:ID>urn:cen.eu:en16931<!--x-->:2017</ram:ID>")`, then `pytest.raises(InvoiceWriteError, match="BT-24")` around `embed(PDFA, xml)`; add the processing-instruction variant. Change: decide the profile the way `validate` does. For example, in embed take `name, no_profile = _validation.rule_set(opened, _xsd.tree(decode(xml)))` and refuse, with the existing reason, unless `no_profile is None` and `name == "EN16931 (CII)"`, keeping the `.element.text == EN16931` check for the whitespace rule. Or, more simply, refuse when `check_written`'s findings hold `HAFL-PROFILE`. |

## Proposal (0)

