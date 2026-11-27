# Improvement pipeline

Agents look at Haflinger through one lens at a time, between deterministic stages: scripts take an inventory, agents survey it and other agents try to refute each finding, scripts sort the confirmed findings into fixes, proposals and drops, and the maintainer decides. The pipeline never changes the specs, the ADRs, the agent rules, CI, the vendored files or its own files; a finding that needs such a change is a proposal. The docs lens and the code lens are set up so far, and their fixes are made by hand.

Haflinger's values are in `project.toml`, read by `project.py`: where the specs, code, tests and documents are, what the gate checks and lets through, and what the workflows' prompts say about Haflinger (`[brief]`). The other scripts and `lenses/` hold the method. The scripts work on the repository they are run from: run them from its root.

## The docs lens

A run lives in `runs/<date>-docs/`. The checks of CI that compare documents with the code (the brief's `docs_checked`) aren't repeated: the agents read only what a script can't compare.

1. **Inventory:** `uv run python harness/documents.py harness/runs/<date>-docs [--since <commit>]` writes the records the lens surveys (`documents.jsonl`). The records are the lens's vocabulary, `documents.jsonl` here: each names its documents, what they are read against and what the survey asks. Every document in `[docs] scope` is in exactly one record, surveyed or left out with its reason (`out`); a document in no record or in two, a path that doesn't exist or a record that asks nothing stops the inventory. With `--since`, `since.json` names the files changed after that commit and the records they touch.
2. **Survey and verify:** `uv run python harness/engine.py` writes the workflow `.claude/workflows/improve-docs.js`, which runs with `{run, brief, documents, patterns}`: `brief` is the output of `uv run python harness/project.py brief`, `documents` the records' names, `patterns` the records of `patterns.jsonl`. One agent per record looks for a drift: a document saying what the code doesn't do, naming what no longer exists, or leaving out what leads a reader wrong. Where a spec states the behaviour, the code is the wrong side; otherwise the document. One skeptic per finding tries to refute it. `uv run python harness/record.py harness/runs/<date>-docs <the workflow's output file>` writes the result, after scanning it for secrets with the gitleaks image CI pins.
3. **Triage:** `uv run python harness/triage.py harness/runs/<date>-docs` sets aside what `suppressions.jsonl` lists, sorts the confirmed findings and writes `report.md`.
4. **Fix:** by hand, from the report. A drift with the code wrong is a test and a fix like any other change; one that needs a spec or an ADR changed is a proposal for the maintainer.

## The code lens

A run lives in `runs/<date>-code/`. What the linter, the type checker and the other lenses cover isn't the code lens's: it looks for four concerns, defined in `lenses/code.toml`. Within a group of modules: a path that loses what the caller needs (a finding, a cause, a business term), and a wrong outcome (a failure after a side effect reported as if nothing happened, or a check reported as passed that didn't run). Across the code: a rule written twice, and a helper one place bypasses.

1. **Inventory:** `uv run python harness/modules.py harness/runs/<date>-code [--since <commit>]` writes the records the lens surveys (`modules.jsonl`), each with hints: per group, the functions above `[code] complexity`, and the lines and branches the tests in `[code] coverage` never run; for the surveys across the code, the literals two modules share. It runs those tests once, with coverage, which takes under two minutes. The records are the lens's vocabulary, `modules.jsonl` here: every Python file of the code is in exactly one group; a file in no group or in two, a path that doesn't exist or a record that asks nothing stops the inventory.
2. **Survey and verify:** the workflow `.claude/workflows/improve-code.js` runs with `{run, brief, records, patterns}`, `records` the records' names. One agent per record surveys it; one skeptic per finding tries to refute it, and classes a confirmed one as a fix (a failing test can show it), a proposal (a restructure, or a change to the contract) or a drop. `record.py` writes the result, as for the docs lens.
3. **Triage** and **fix** as for the docs lens.

### Runs and their records

- **The records live apart:** `harness/runs/` is ignored here; after `record.py`, a run's directory is committed to the branch `pipeline-runs`, from a worktree of it, with its retrospective. An agent that searches the repository finds no earlier finding.
- **A run surveys `main`:** the branch it runs on is rebased onto `main` first, as a run of a branch behind `main` reports what is already fixed there.
- **A run from empty state** also leaves out the scratch files earlier verifiers left in the session's scratchpad, which quote the sentences a survey reads: they are packed into an archive before the run.
- **One run is a sample:** a survey reports at most ten statements, and a verifier's verdict on the same question can turn between runs; a refuted finding isn't settled. Full runs are repeated, and stop when two in a row find nothing that would lead a caller wrong about behaviour; after fixes, a run takes the diff (`--since`).
- **A run is read by its findings' weight**, not only their number: the tokens a confirmed finding cost, beside whether the findings are behaviour or wording.
- **A fix is reviewed like the text it fixes:** a claim copied from a spec is checked against the code too, a fix for one case checks the other cases of the same condition, and each "also" and "only" is traced to the code.
