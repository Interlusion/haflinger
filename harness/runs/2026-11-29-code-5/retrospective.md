# Retrospective: the code lens's sixth to eleventh runs, 2026-11-28 and 2026-11-29

The sixth to eleventh code lens runs each surveyed all ten records of `modules.jsonl` in full, on a spike branch rebased onto `main` after the change before it, with the earlier runs' drops in `dropped.jsonl`. The tenth and eleventh found nothing that would lead a caller wrong, which ends the loop by its stop rule: two full runs in a row without such a finding.

## Outcome

| Run | Agents | Tokens | Found | Confirmed | Fix | Proposal | Drop |
| :- | -: | -: | -: | -: | -: | -: | -: |
| 2026-11-28-code-5, after #95 | 11 | 1.35M | 1 | 1 | 0 | 1 | 0 |
| 2026-11-29-code, after #96 | 12 | 1.45M | 2 | 2 | 2 | 0 | 0 |
| 2026-11-29-code-2, after #97 | 11 | 1.42M | 1 | 1 | 0 | 0 | 1 |
| 2026-11-29-code-3, after #97 | 11 | 1.36M | 1 | 1 | 1 | 0 | 0 |
| 2026-11-29-code-4, after #98 | 11 | 1.37M | 1 | 0 | 0 | 0 | 1 |
| 2026-11-29-code-5, after #98 | 10 | 1.31M | 0 | 0 | 0 | 0 | 0 |

- **A rule written twice, a proposal:** CII's BG-30 of a line kept its first by hand instead of with `first_group`, message and all. It was refactored in #96, with a test that CII and UBL leave out a second BG-30 alike.
- **UTF-8 under another declared name, a fix:** `encoding="UTF8"` was refused as not well-formed at the first umlaut, as expat reads a name it doesn't know one byte a character, where KoSIT's validator accepts it. #97 reads such an invoice from its decoded text and states UTF-16 under another name and UTF-32 as a limit in REQ-003-PRS-F006.
- **A C profiler, a fix:** `extract_xml` "restored" pyinstrument's profiler object as a Python profile function, which made every PDF unreadable and unset the profiler. #97 leaves a set profiler alone, with no time limit then (REQ-003-PRS-F007), and removes the second raise its docstring promised, which Python never made, as it unsets a profile function that raises.
- **A value after an element, a fix:** `holds_value` read each element's own text and not the text after its children, so `<ram:Name><b/>Example GmbH</ram:Name>` made the payee's group empty and it was left out without a finding. #98 reads all the text within the element.
- **Two drops:**
  - **UTF-16 with neither a byte order mark nor a declaration:** the reader reads it where `validate` refuses it. XML 1.0 makes it a fatal error, and KoSIT's validator rejects it too.
  - **A first UBL legal entity holding nothing the model reads:** it wins over the real one, which is left out with `HAFL-DROPPED`. That is the general rule of REQ-003-PRS-F002, not a missed exception.

Six runs, 8.25M tokens, for one refactor and three fixes: about 2M tokens a change, against under 1M a change in the first three runs (5.58M for six fixes and two proposals).

## What changes

- **A clean run is a sample, not a proof:** the ninth run found `holds_value`'s gap in `_xml.py`, whose record every earlier run had surveyed; the seventh found `_deadline`'s in `pdf.py` the same way. Each survey reads the code afresh and looks elsewhere. Two clean runs in a row say that what is left is rare, not that nothing is.
- **The verifier is where realism is weighed, and it held:** both drops were argued from the spec and from KoSIT's validator, which the verifiers ran, and the ninth run's fix, on input that fails the XML Schema, was kept because a payee was lost without a sign. The stop rule needs no exception for schema-invalid input.
- **The spec settles what is intended:** the tenth run's verifier dropped a "missed pattern" by finding the rule the code follows in REQ-003-PRS-F002, with the exceptions written beside it. Where the spec words a choice, a survey's finding against it is a proposal at most.
- **A limit in the spec is cheaper than a mechanism:** for #97, a UTF-16 invoice naming its encoding otherwise and a profiler during `extract_xml` were each written as a limit, instead of decoding every UTF-16 file or a deadline on `sys.monitoring`.
- **A full run now costs more than it finds:** after this loop, the code lens runs over a branch's changes, with `modules.py`'s `since`, and in full before a release. A loop of full runs gets a cap of runs set before it starts.
