# Code lens: 2026-11-27-code

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 3 | 3 |
| missed-pattern | 1 | 1 |
| rule-twice | 5 | 3 |
| wrong-outcome | 0 | 0 |
| all | 9 | 7 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (2)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/pdf.py:_embedded_files` | REQ-003-PRS-F007 | A ZUGFeRD PDF whose tree of embedded files keeps its `/Names` or `/Kids` array as an indirect object, which the PDF format allows, is refused as holding no invoice and no embedded files at all, even though pypdf's own `reader.attachments` finds the invoice and it is byte for byte intact. | Test: in tests/unit, build a PDF from the vendored Mustang `..._508.pdf` with pypdf whose EmbeddedFiles `/Names` array is an indirect object, and one whose `/Kids` array is. Assert that `extract_xml` returns the same bytes as for the original; today both raise 'holds no invoice'. Change: resolve the arrays before the isinstance check, for example `kids = _resolved(node.get("/Kids"))` and `entries = _resolved(node.get("/Names"))`, with a helper that calls `get_object()` like `_dictionary` but for any type, or index with `node\["/Kids"]` where the key is present. Applying the same helper in `_relates_as_alternative` would replace its special case for `/AF`. |
| `src/haflinger/_ubl.py:_tax_identifiers` | REQ-003-PRS-F002 | A tax registration of another scheme than VAT in a UBL tax representative (BG-11) is dropped without a finding. Every other place that drops such a registration reports it with `HAFL-DROPPED`, including the CII reader for the same party. The one exception the spec makes is the buyer's. The cause is that `_tax_identifiers` uses `tax_term is None` to mean 'the buyer', and the tax representative is also called with `tax_term=None`. | The test, in the reading tests (REQ-003-PRS-F002): a UBL invoice whose `cac:TaxRepresentativeParty` holds a `cac:PartyTaxScheme` of tax scheme `TAX` (and one of `GST`) reads with BT-63 missing and one `HAFL-DROPPED` finding naming BT-63 and the quoted value, as the CII tax representative's `schemeID="FC"` registration does. It fails today with no finding.  The change: in `_ubl._tax_identifiers`, stop treating `tax_term is None` as the buyer. Add an explicit flag passed only by the buyer's read, e.g. `others_ignored: bool`, as CII's `_registrations` has `ignored="FC"`. For any other party, a non-VAT `kind` without a `tax_term` is dropped with `node.drop(f"{vat_term} in a cac:PartyTaxScheme of tax scheme {quoted(kind)}, not VAT, is left out: {quoted(content)}")`, using `node.content` as the no-ID branch does. Add the case to REQ-003-PRS-F002's Definition of Done next to the CII tax representative's "one with another scheme dropped". |

## Proposal (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/pdf.py:extract_xml` | REQ-003-PRS-F006 | `extract_xml` writes out its own copy of the outside-input type check and message that `_xml.check_bytes` holds, though `pdf.py` already imports from `_xml`. A change to which inputs are accepted, or to the refusal's reason, would leave a direct call of `haflinger.pdf.extract_xml` behind `read_invoice` and `validate`. | Change: in `extract_xml`, replace the inline check with `check_bytes(data)`, imported from `haflinger._xml` beside `check_size`. The existing refusal test of `extract_xml` with a non-bytes input keeps covering it. |
