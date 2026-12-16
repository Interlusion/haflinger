# ITEM-021: Terms for Factur-X's findings of a missing element

| Meta | Value |
| :- | :- |
| **Status** | CANDIDATE |
| **Type** | feature |
| **Origin** | Requested by Haflinger Saddle, 2026-12-16; [REQ-002-PRS-F016](../specs/req-002-conformance.md#req-002-prs-f016-the-terms-of-a-finding) |
| **Created** | 2026-12-16 |
| **Author** | loxy (drafted with Claude) |

## Summary

A finding of Factur-X's rules that an element is missing, as `FX-SCH-A-000419` "Element 'ram:PostalTradeAddress' must occur exactly 1 times.", names the term the missing element would give: the element its text names, below the element its location selects, as reading would take it ([REQ-002-PRS-F016](../specs/req-002-conformance.md#req-002-prs-f016-the-terms-of-a-finding)).

## Context / Motivation

- **These findings name no term.** Their text names an element, not a term, and they are located at the element that should hold the missing one, which gives none of its children's fields. `FX-SCH-A-000419` is located at `ram:BuyerTradeParty`.
- **A caller groups findings by their terms.** Haflinger Saddle shows one line per gap, leading to the field to correct. A ZUGFeRD invoice (EN 16931) whose buyer has no postal address is refused with `BR-10` (naming BG-8), `BR-11` (BT-55) and `FX-SCH-A-000419` (none): the first two make one line, the third stands alone, without a field. A seller without one is the same.
- **Many rules, not a few.** FeRD's EN 16931 rules of Factur-X 1.09.2 have 94 rules "must occur exactly 1 times" among their 218 `FX-SCH-A-…` rules, so a table per rule, as ITEM-020's three rows, doesn't fit.
- **A CEN rule mostly says it already.** Where an EN 16931 term is missing, a `BR-…` rule that names it fails too, as `BR-10` here; the Factur-X finding adds a line without a field, not a gap the caller wouldn't see.

## Options

- **The element the text names, below the location** (suggested, if done): match `Element 'ram:X' must occur` and look up the term reading takes from `X` below the element the location selects, by the paths the CII reader reads; one rule covers all such findings.
- **A table per rule**: 94 rows, to check against each Factur-X release.
- **Leave it**: the CEN rule's finding already names the term.

## Open Questions

- Worth it? Low priority: it adds a field to a finding the caller already sees next to one that names it. Decide once bookkeepers stumble over such lines.
