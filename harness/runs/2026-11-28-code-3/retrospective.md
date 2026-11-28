# Retrospective: the code lens's fourth run, 2026-11-28

The fourth code lens run surveyed all ten records of `modules.jsonl` in full, after #93, on a spike branch rebased onto `main`, with the third run's scratch files packed into an archive. It is the first with the two changes the third run's retrospective asked for: the brief names the scripts that run the official tools (`tools_run`), and each survey read the drops of the three earlier runs from the run's `dropped.jsonl`, 16 of them. It isn't a run from empty state.

## Outcome

| Run | Agents | Tokens | Found | Confirmed | Fix | Proposal | Drop |
| :- | -: | -: | -: | -: | -: | -: | -: |
| 2026-11-27-code, from empty state | 19 | 1.82M | 9 | 7 | 2 | 1 | 6 |
| 2026-11-28-code, after #91 | 21 | 1.89M | 11 | 8 | 2 | 1 | 8 |
| 2026-11-28-code-2, after #92 | 20 | 1.87M | 10 | 9 | 2 | 0 | 7 |
| 2026-11-28-code-3, after #93, with earlier drops | 11 | 1.31M | 1 | 1 | 1 | 0 | 0 |

- **One defect:** `embed` decided the profile from BT-24's ElementTree text, which leaves a comment or a processing instruction out, where `validate` compares BT-24 in pieces as KoSIT's scenarios do. So it handed out a ZUGFeRD PDF whose BT-24 KoSIT's validator matches to no scenario. The finding came from the survey for a helper one place bypasses, and its evidence set it apart from an earlier drop at the same place, a reason quoted whole, as the survey prompt asks.
- **No earlier drop came back:** every survey read `dropped.jsonl`, and none reported one of its places again.
- **Nine of the ten surveys found nothing.**

The fix is on `fix/embed-bt-24-in-pieces`. 1.31M tokens for the fix, at 11 agents where the earlier runs had 19 to 21, as fewer findings meant fewer verifiers.

## What changes

- **The verifier ran the reference tool:** it ran `scripts/kosit-validator.sh` on both variants and quoted KoSIT's `noScenarioMatched`, where the third run's verifier judged from memory.
- **A probe writes to the scratchpad:** the verifier first wrote the validator's input and reports into the repository's working directory and moved them to the scratchpad itself. `tools_run` can say that `INVOICES` and `REPORTS` are directories under the session scratchpad.
- **Fewer findings are partly the drops list:** this run is the first after three fixes and the first given earlier drops, so its one finding isn't comparable to the earlier runs' nine to eleven. Whether a survey left out a real finding because of the list shows only in a later run.
- **The stop rule:** this run found one defect that would lead a caller wrong, so a fifth full run follows the fix. Its finding was narrower than the third run's, a comment inside BT-24 of XML from another generator.
