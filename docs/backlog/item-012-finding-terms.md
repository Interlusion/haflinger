# ITEM-012: Findings name the business terms they concern

| Meta | Value |
| :- | :- |
| **Status** | CANDIDATE |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle (SADL-REQ-001-PRS-F004), 2026-12-01 |
| **Created** | 2026-12-01 |
| **Author** | loxy (drafted with Claude) |

## Summary

Give each `Finding` the business terms it concerns, such as `("BT-29", "BT-30", "BT-31")` for `BR-CO-26`, so that a caller can show a finding beside its own field for a term without reading the location's XPath.

## Context / Motivation

- **What a finding holds today.** A `Finding` has a rule ID, a flag, a location and a text ([REQ-002-PRS-F002](../specs/req-002-conformance.md#req-002-prs-f002-findings)); the terms appear only in the text, where a rule's author put them.
- **Why in the library.** Which element gives which term is format knowledge, which belongs here ([ADR-001](../arc42/adr/ADR-001-library-and-app.md)). Haflinger Saddle shows findings beside the ERPNext fields they concern; from the location alone it would need to know CII's and UBL's paths.
- **Haflinger's own findings.** `HAFL-VALUE` and `HAFL-DROPPED` name their term in the text already ([REQ-002-PRS-F010](../specs/req-002-conformance.md#req-002-prs-f010-haflingers-own-findings)), and the reader knows it when it makes the finding.
- **The official rules' findings.** Of the 804 rule texts of CEN's CII stylesheet as bundled, 211 name a term (`(BT-31)`); code list rules such as `BR-CL-01` and the syntax rules (`CII-SR-…`, `UBL-SR-…`) mostly name none.

## Options

- **From the rule's text**: the `BT-`/`BG-` IDs it names. Free, but only for about a quarter of the rules, and a text naming a term it only mentions gives too many.
- **From the location**: the element's path, matched against the paths the readers map to terms. Covers every finding with a location in the model's terms, but depends on how precisely a rule's location points, which may be the invoice root or a group.
- **A table per rule**, kept with the bundled rules and checked against them when they are updated. Precise, but a table of several hundred rules to maintain, for CEN's, XRechnung's and Factur-X's rules.

A combination is likely: the reader's term for Haflinger's own findings, the location where it names an element the model maps, the text otherwise.

## Open Questions

- A field `terms: tuple[str, ...]` on `Finding`, empty where none is known: a change callers notice, and part of the public API ([ITEM-009](archive/item-009-public-api.md)).
- Is a term a group's (`BG-…`) or a field's only? A location on a group's element could name the group.
- How is the mapping tested: over the KoSIT suite's copies with one error each ([REQ-002-PRS-F007](../specs/req-002-conformance.md#req-002-prs-f007-official-verdicts-reproduced)), each finding naming the term of the changed value?
