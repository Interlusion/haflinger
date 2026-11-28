# Retrospective: the code lens's fifth run, 2026-11-28

The fifth code lens run surveyed all ten records of `modules.jsonl` in full, after #94, on a spike branch rebased onto `main`, with the fourth run's scratch files packed into an archive. Its surveys read 15 drops of the four earlier runs from `dropped.jsonl`, and `tools_run` said that the official tools' directories go under the session scratchpad.

## Outcome

| Run | Agents | Tokens | Found | Confirmed | Fix | Proposal | Drop |
| :- | -: | -: | -: | -: | -: | -: | -: |
| 2026-11-27-code, from empty state | 19 | 1.82M | 9 | 7 | 2 | 1 | 6 |
| 2026-11-28-code, after #91 | 21 | 1.89M | 11 | 8 | 2 | 1 | 8 |
| 2026-11-28-code-2, after #92 | 20 | 1.87M | 10 | 9 | 2 | 0 | 7 |
| 2026-11-28-code-3, after #93, with earlier drops | 11 | 1.31M | 1 | 1 | 1 | 0 | 0 |
| 2026-11-28-code-4, after #94, with earlier drops | 13 | 1.49M | 3 | 3 | 1 | 1 | 1 |

- **One defect, a proposal:** a credit transfer holding only its provider (BT-86) under a means code other than `30` and `58` was written as a bare `ram:BICID`, which no official rule checks there, and read back without the credit transfer. The verifier ran KoSIT's validator on it, which accepts it. It needed a refusal in REQ-004-PRS-F001's list, beside the card without BT-87, so it was a proposal; it went into #95 with its spec change.
- **One fix that #94 made worse:** `embed` quoted a long BT-24 whole in its refusal. The second and third runs dropped that; #94 appended the shortened copy of `HAFL-PROFILE` to the same reason, and this run's verifier counted it a fix, in #95.
- **One drop:** an embedded file whose stream gives `/Filter null` or `/Filter []` is refused, a shape no known PDF writer gives.
- **Seven of the ten surveys found nothing.**

The fix and the proposal are #95. About 745,000 tokens for each of the two.

## What changes

- **A fix at a place doesn't settle another drop there:** `dropped.py` left a place out once a later run classed a finding there otherwise. #94's fix at `pdf.py:embed`, of BT-24 in pieces, so took the earlier drop at the same place, of the reason's quote, off the list, and the drop came back. It was worth a fix this time, as #94 had made it worse, but by chance. A later run's drops at a place now replace the earlier ones there, and a fix or a proposal leaves them in.
- **A drop for one shape becomes a fix when a change makes it worse:** the verifier weighed the reason as it now is. A fix that touches a dropped place is worth a look at the drop there.
- **The verifiers keep running the official tools:** both confirmed findings that turned on KoSIT's validator were checked with `scripts/kosit-validator.sh`, and no probe wrote into the repository this time.
- **The stop rule:** the credit transfer was handed out as valid and read back without it, which leads a caller wrong, so a sixth full run follows #95.
