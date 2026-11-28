# Code lens: 2026-11-28-code-5

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 0 | 0 |
| missed-pattern | 0 | 0 |
| rule-twice | 1 | 1 |
| wrong-outcome | 0 | 0 |
| all | 1 | 1 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (0)


## Proposal (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/_cii.py:_line` | REQ-003-PRS-F002 | How the CII reader keeps one BG-30 and drops the rest is copied by hand from `_xml.first_group`, message and all, so the shared rule for a group the model holds once now lives in two places. A change to `first_group` would reach every other group, UBL's BG-30 included, but not CII's BG-30. | Replace the hand-written loop with the helper the UBL reader uses: `tax = first_group(_vat_taxes(line, f"{settlement}/ram:ApplicableTradeTax", "BG-30"), "BG-30")`. `first_group` is already imported in _cii.py. This removes three lines and changes no output, so test_a_lines_vat_information_comes_from_one_element and test_a_tax_other_than_vat_gives_no_lines_vat_information stay green. To tie the two readers together, a test could feed the same duplicate BG-30 to the CII and the UBL reader and assert that the two HAFL-DROPPED texts are equal. |
