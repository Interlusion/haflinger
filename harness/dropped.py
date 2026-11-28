"""What earlier runs of a lens weighed and dropped, for a run's surveys: each verified finding
classed a drop, its own or refuted, from the lens's runs before this one in
`harness/runs/<date>-<lens>[-n]/`, written to the run's `dropped.jsonl`. A survey then reports
such a finding again only with what its reason didn't weigh, so that a verifier weighs each
once, not in every run. Where runs dropped findings at one place again, the latest run's drops
there stand. A fix or a proposal at a place leaves its drops in: one place holds several
findings, and a fix of one settles no other. Read-only but for the run directory.

    uv run python harness/dropped.py harness/runs/<date>-code
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, cast

NAME = re.compile(r"(\d{4}-\d{2}-\d{2})-([a-z]+)(?:-(\d+))?")


def _order(path: Path) -> tuple[str, int]:
    match = NAME.fullmatch(path.name)
    if match is None:
        raise ValueError(f"{path.name}: not a run's name, <date>-<lens>[-n]")
    return match[1], int(match[3] or 1)


def earlier(run: Path) -> list[Path]:
    """The runs of `run`'s lens before it, oldest first: by date, then by the number after it."""
    lens = NAME.fullmatch(run.name)
    if lens is None:
        raise ValueError(f"{run.name}: not a run's name, <date>-<lens>[-n]")
    runs = [
        path
        for path in run.parent.iterdir()
        if (match := NAME.fullmatch(path.name)) and match[2] == lens[2]
    ]
    return [path for path in sorted(runs, key=_order) if _order(path) < _order(run)]


def dropped(directories: list[Path]) -> list[dict[str, Any]]:
    """Per record and place, the drops of the latest run that dropped any there: record, place,
    claim and reason."""
    latest: dict[tuple[str, str], tuple[Path, list[dict[str, Any]]]] = {}
    for directory in directories:
        path = directory / "findings.jsonl"
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            finding = cast("dict[str, Any]", json.loads(line))
            verdict = cast("dict[str, Any]", finding.get("verdict") or {})
            if verdict.get("class") != "drop":
                continue  # unverified, weighed by no one yet, or acted on
            place = (finding["promise"], finding["location"])
            if place not in latest or latest[place][0] != directory:
                latest[place] = (directory, [])
            latest[place][1].append(
                {
                    "promise": finding["promise"],
                    "location": finding["location"],
                    "claim": finding["claim"],
                    "reason": verdict.get("reason") or "",
                }
            )
    return [drop for _, drops in latest.values() for drop in drops]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("run", type=Path, help="the run directory, harness/runs/<date>-<lens>")
    run = cast("Path", parser.parse_args().run)
    found = dropped(earlier(run))
    lines = "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in found)
    (run / "dropped.jsonl").write_text(lines, encoding="utf-8")
    print(json.dumps({"dropped": len(found)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
