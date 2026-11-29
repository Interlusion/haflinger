# Code lens: 2026-11-29-code

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 2 | 2 |
| missed-pattern | 0 | 0 |
| rule-twice | 0 | 0 |
| wrong-outcome | 0 | 0 |
| all | 2 | 2 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (2)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/pdf.py:_deadline` | REQ-003-PRS-F007 | When the calling thread runs a C-level profiler (one set with PyEval_SetProfile, as pyinstrument does, so `sys.getprofile()` returns its non-callable state object), `_deadline` 'restores' it with `sys.setprofile(previous)`. The next profile event then raises TypeError after the invoice has been extracted, and `extract_xml`'s catch-all turns it into "the input isn't a readable PDF". The caller loses the invoice, the real cause, and its profiler too. | Test in tests/unit/test_pdf.py: install a C-level profile function with ctypes (`PyEval_SetProfile` with a no-op CFUNCTYPE callback and a non-callable object), call `extract_xml` on a vendored Mustang PDF, and assert that it returns the embedded XML. Clear the profile in a `finally`. Change: build the deadline on `sys.monitoring`, with a free tool id and PY_START/CALL events whose callback raises `_OutOfTime`. That leaves the legacy profile slot, and any profiler in it, untouched. It also keeps raising after a first `_OutOfTime` is caught, because sys.monitoring doesn't unset a callback that raises the way `setprofile` does. Failing that, at least don't swap the profile when `sys.getprofile()` returns a non-callable, and don't let the restore's failure be reported as the input's. |
| `src/haflinger/_xml.py:parse` | REQ-003-PRS-F006 | If a UTF-8 invoice declares its encoding under a name that pyexpat treats as an unknown single-byte encoding (`encoding="UTF8"`, `"utf_8"`), `parse` refuses it with expat's "invalid token" at the first non-ASCII character, so the reason never names the real problem: the encoding declaration. The same declaration on an ASCII-only invoice is accepted. | Test in tests/unit/test_read.py: reading `b'<?xml version="1.0" encoding="UTF8"?>'` followed by a CII invoice with a non-ASCII character in BT-27 (UTF-8 encoded) raises `InvoiceReadError`, and the reason names the encoding declaration (`UTF8`), not "invalid token". Today it names "invalid token" at the umlaut. Change: in `parse`, beside `_check_byte_order_mark`, read the declared name with `_DECLARED`. If `codecs.lookup(name)` resolves to a multi-byte codec (`utf-8`, `utf-16*`, `utf-32*`) but the name is not one of expat's own spellings, refuse with a reason such as "the input's encoding declaration names UTF8, which the XML parser doesn't read as UTF-8; write UTF-8". The refusal itself stays, as XML 1.0 makes an encoding the processor can't process a fatal error; only its reason changes. |

## Proposal (0)

