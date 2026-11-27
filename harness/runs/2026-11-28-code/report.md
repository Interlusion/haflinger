# Code lens: 2026-11-28-code

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 4 | 4 |
| missed-pattern | 2 | 2 |
| rule-twice | 5 | 2 |
| wrong-outcome | 0 | 0 |
| all | 11 | 8 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (2)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/pdf.py:_no_parameters` | REQ-003-PRS-F007 | If the embedded invoice's decode parameters give `/Predictor 1` through a reference to an object, the PDF is refused as using decode parameters Haflinger doesn't take, so the caller gets no invoice. REQ-003-PRS-F007 says this PDF must read. | Test: add a case to `test_values_given_as_references_are_read` in tests/unit/test_pdf.py, `pytest.param((LEAF, FILESPEC % 5, deflated(b"/Filter /FlateDecode /DecodeParms << /Predictor 6 0 R >>"), b"1"), id="predictor")`, expecting `extract_xml(data) == XML`. It fails today. Change: in `_no_parameters`, resolve each entry before checking it, e.g. `all(key == "/Predictor" and isinstance(number := _resolved(entry), NumberObject) and int(number) == 1 for key, entry in resolved.items())`. |
| `src/haflinger/_xsd.py:_parse` | REQ-002-PRS-F010 | Before lxml parses an incoming invoice's decoded text, `_parse` deletes the XML declaration. If the declaration spans several lines, every line after it moves up, so a `HAFL-XSD` finding that gives a line as its location (REQ-002-PRS-F010: 'the line where it names none') names the wrong line. | Test: in tests/unit/test_validate.py, take the deep-nesting copy of KoSIT CII 01.01a, split its declaration over two lines, and assert that the `HAFL-XSD` finding's location is `line N`, where N is the line of the first `<ram:Bogus>` in the input as given (today it is one less). Change: in `_parse`, keep the declaration's line breaks instead of deleting them, for example `_DECLARATION.sub(lambda match: "".join(c for c in match\[0] if c in "\r\n"), document, count=1)`. Whitespace before the root element is allowed once the declaration is gone, so lxml's line numbers then match the text Saxon and the caller see. |

## Proposal (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/_xsd.py:SCHEMAS` | REQ-002-PRS-F011 | The path of each vendored XML Schema, including FeRD's release directory `1.09.2`, is written as a key of `_xsd.SCHEMAS`, again in `_xsd.CII` and `_xsd.FACTUR_X_EN16931`, and again in `_validation._FACTUR_X_SCHEMAS` and `_FACTUR_X_EN16931`. A FeRD update that changes the paths in one module makes `_xsd.check` raise a bare KeyError, not InvoiceReadError, on every Factur-X invoice. | Test: assert every `_scenarios()\[name].schema` is a key of `_xsd.SCHEMAS`, and that `_xsd.CII` and `_xsd.FACTUR_X_EN16931` are keys too. Change: write each path once, in _xsd.py as named constants (`CII`, `FACTUR_X_MINIMUM`, ..., with FeRD's release directory in one constant). Build `SCHEMAS` from those constants, and have _validation.py import them for `_FACTUR_X_SCHEMAS` and `_FACTUR_X_EN16931`. |
