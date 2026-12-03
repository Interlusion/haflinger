# ITEM-012: Findings name the business terms they concern

| Meta | Value |
| :- | :- |
| **Status** | DONE on 2026-12-03: [REQ-002-PRS-F016](../../specs/req-002-conformance.md#req-002-prs-f016-the-terms-of-a-finding): `Finding.terms`, from the terms its text names or else the fields reading takes from the element at its location |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle (SADL-REQ-001-PRS-F004), 2026-12-01 |
| **Created** | 2026-12-01 |
| **Author** | loxy (drafted with Claude) |

## Summary

Give each `Finding` the business terms it concerns, such as `("BT-29", "BT-30", "BT-31")` for `BR-CO-26`, so that a caller can show a finding beside its own field for a term without reading the location's XPath.

## Context / Motivation

- **What a finding holds today.** A `Finding` has a rule ID, a flag, a location and a text ([REQ-002-PRS-F002](../../specs/req-002-conformance.md#req-002-prs-f002-findings)); the terms appear only in the text, where a rule's author put them.
- **Why in the library.** Which element gives which term is format knowledge, which belongs here ([ADR-001](../../arc42/adr/ADR-001-library-and-app.md)). Haflinger Saddle shows findings beside the ERPNext fields they concern; from the location alone it would need to know CII's and UBL's paths.
- **Haflinger's own findings.** `HAFL-VALUE` and `HAFL-DROPPED` name their term in the text already ([REQ-002-PRS-F010](../../specs/req-002-conformance.md#req-002-prs-f010-haflingers-own-findings)), and the reader knows it when it makes the finding.
- **The official rules' findings.** Of the 806 rules of CEN's CII stylesheet as bundled, 211 name a term (`(BT-31)`); code list rules such as `BR-CL-01` and the syntax rules (`CII-SR-…`, `UBL-SR-…`) mostly name none.

## Options

- **From the rule's text**: the `BT-`/`BG-` IDs it names. Free, but only for about a quarter of the rules, and a text naming a term it only mentions gives too many.
- **From the location**: the element's path, matched against the paths the readers map to terms. Covers every finding with a location in the model's terms, but depends on how precisely a rule's location points, which may be the invoice root or a group.
- **A table per rule**, kept with the bundled rules and checked against them when they are updated. Precise, but a table of several hundred rules to maintain, for CEN's, XRechnung's and Factur-X's rules.

A combination is likely: the reader's term for Haflinger's own findings, the location where it names an element the model maps, the text otherwise.

## Open Questions

Answered on 2026-12-03:

- A field `terms: tuple[str, ...]` on `Finding`, empty where none is known? **Yes**, with `()` as its default, so that a `Finding` made without it stays valid.
- Is a term a group's (`BG-…`) or a field's only? **The location gives fields only**: in UBL several groups have no element of their own, which KoSIT's reading stylesheet locates at the root. A group comes from a text that names it, as `BR-S-01` names BG-25.
- How is the mapping tested? **Against KoSIT's reading stylesheet**, which records the element it reads each field from: over the KoSIT suite, CEN's UBL credit note and the ZUGFeRD corpus, a finding at that element names the field, with KoSIT's few differences recorded. The one-error copies serve the unit tests.
- Which option? **A combination**: the terms a finding's text names, which covers most business rules and every finding of Haflinger's own; otherwise the fields reading notes as it reads, at the element of the finding's location, its attributes included. No table per rule.
