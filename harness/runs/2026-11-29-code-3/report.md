# Code lens: 2026-11-29-code-3

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 1 | 1 |
| missed-pattern | 0 | 0 |
| rule-twice | 0 | 0 |
| wrong-outcome | 0 | 0 |
| all | 1 | 1 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/_xml.py:Node.holds_value` | REQ-003-PRS-F002 | `holds_value` looks only at each element's `.text` and never at the text after a child element, so a group whose value sits after a child element counts as empty. `group`, `first_group`, `first_reference`, `by_code` and `vat_only` then skip the group without any finding, and the term and its group are read as missing with no `HAFL-VALUE`. The same value written before the child element gets a `HAFL-VALUE` finding. | Test: in a copy of KoSIT 01.02a with the payee written `<ram:Name><ram:X/>VSB - Verlagsservice Braunschweig GmbH</ram:Name>`, `read_invoice` gives one `HAFL-VALUE` finding for BT-59, located at the `ram:Name`, as the copy with the text before `<ram:X/>` already does. Change: in `holds_value` without paths, count all the text within the element, child elements' tails included. For example, `return self.content is not None`: `itertext()` yields the descendants' text and tails but not the element's own tail. |

## Proposal (0)

