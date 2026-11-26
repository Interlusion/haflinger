# Retrospective: the docs lens's first run, 2026-11-26

The first run of the docs lens over all nine surveyed records of `harness/documents.jsonl`, at commit `352c3b7` (Haflinger 0.3.0).

## Outcome

| Stage | Result |
| :- | :- |
| Survey | 9 agents: 22 findings; the security policy none |
| Verify | 22 verified, 20 confirmed, 2 refuted |
| Triage | 15 to fix, 5 proposals; nothing suppressed |
| Fix | by hand, in three pull requests: #84, #85, #86 |

| Record | Confirmed |
| :- | -: |
| readme | 2 |
| api-docstrings | 4 |
| core-spec | 2 |
| conformance-spec | 3 |
| incoming-spec | 3 |
| outgoing-spec | 0 |
| architecture | 4 |
| e-invoicing-101 | 2 |

- **Documents wrong (15):** the README's count of refused test invoices and `embed`'s conditions; four docstrings of the API (`extract_xml(pdf)` for `extract_xml(data)`, `read_invoice` silent on PDFs, `extract_xml`'s and `embed`'s refusals); the architecture's sending flow (and ADR-006), its exceptions to exact values and its list of Haflinger's own findings; the guide's formats and its validation of the model; and as proposals REQ-001's two missing exceptions, a clause of REQ-003-PRS-F002 and ADR-002's use of lxml. #84 and #86.
- **Code named wrong (5):** one bug, a UBL `cac:PartyTaxScheme` without a scheme ID losing the VAT identifier without a finding (REQ-003-URS-F006), fixed with its test in #85; the benchmark, which left out the worker's memory and the German VAT check, fixed in #86. In the other three the code's choice was deliberate and tested, and the spec had never said so: `extract_xml`'s refusals of a filter and of a deep tree (REQ-003-PRS-F007, #84), the small-invoice exception (REQ-002-PRS-F014, #86) and a second worker for a moment (REQ-002-PRS-NF005, #86). Their specs were amended, not their code.
- **Refuted (2):** a size limit of `check_german_vat` the spec states in three places, and a writing choice whose spec says more than the code can do, where the finding blamed the code.

## Cost

| Workflow | Agents | Tokens |
| :- | -: | -: |
| Survey and verify | 31 | 2.36M |

About 118,000 tokens a confirmed finding, in nine minutes. One survey found nothing, one found none the verifier confirmed.

## Setting it up

What the run needed before it could start: the docs lens's prompts worded for a library, without backend requests, a test site or deployers; the verify prompt given the list of what CI already compares, which the survey had and the verifier didn't; `.claude/workflows/` created by hand, as `engine.py` doesn't; `harness/runs/**` left out of mdformat, as the report it writes isn't formatted; placeholders in `project.toml` for the lenses that don't run here; and uv at the version `pyproject.toml` pins.

## What changes

- **Many findings, all real:** no check had compared these documents with the code before, and the docstrings, surveyed as documents for the first time, gave as many as the architecture.
- **The code isn't always the wrong side where a spec states the behaviour:** in three of the five findings that named the code, the code had made a deliberate, tested choice the spec never caught up with. Before calling the code wrong, the verifier should look at the tests that pin its behaviour and at the commit that made it; where both show a choice, the finding is a proposal to amend the spec.
- **Fixes by hand get a review too:** reviewing the fixes before their pull requests found gaps in them (the depth limit missing from a docstring, an ambiguous sentence, a test that could fail on a slow runner), none of which the run could have seen.
- **The next run** surveys with `--since 352c3b7` the records the fixes touched; it doubles as a check of the fixes.
