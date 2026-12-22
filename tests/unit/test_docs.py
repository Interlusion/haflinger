"""The indexes of the ADRs and the specs match the documents they list (ADR index, specs index)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADRS = ROOT / "docs/arc42/adr"
SPECS = ROOT / "docs/specs"


def meta(path: Path) -> dict[str, str]:
    """A document's meta table: `| **Status** | Accepted |` and so on."""
    text = path.read_text(encoding="utf-8")
    return dict(re.findall(r"^\| \*\*(\w+)\*\* \| (.+?) \|$", text, re.M))


def rows(index: Path) -> list[list[str]]:
    """The index's rows that link a document, as their cells."""
    lines = index.read_text(encoding="utf-8").splitlines()
    return [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in lines
        if re.match(r"\| \[(ADR|REQ)-\d{3}\]", line)
    ]


def test_the_adr_index_lists_every_adr_with_its_title_status_and_last_change() -> None:
    listed: dict[str, list[str]] = {}
    for link, title, status, changed in rows(ADRS / "README.md"):
        match = re.fullmatch(r"\[(ADR-\d{3})\]\((.+\.md)\)", link)
        assert match, link
        listed[match[2]] = [match[1], title, status, changed]
    assert sorted(listed) == sorted(path.name for path in ADRS.glob("ADR-*.md"))
    for name, (number, title, status, changed) in listed.items():
        heading = (ADRS / name).read_text(encoding="utf-8").splitlines()[0]
        assert heading == f"# {number}: {title}", name
        assert [status, changed] == [meta(ADRS / name)[key] for key in ("Status", "Date")], name


def test_the_specs_index_lists_every_spec_with_its_status() -> None:
    listed: dict[str, str] = {}
    for link, _, status in rows(SPECS / "README.md"):
        match = re.fullmatch(r"\[REQ-\d{3}\]\((.+\.md)\)", link)
        assert match, link
        listed[match[1]] = status
    specs = [path.name for path in SPECS.glob("req-*.md") if not path.name.endswith(".history.md")]
    assert sorted(listed) == sorted(specs)
    for name, status in listed.items():
        assert status == meta(SPECS / name)["Status"], name


CASE_KEY = r"D\d{3,}"


def specs_cases() -> dict[str, tuple[int, list[str]]]:
    """Each spec by its ID (`REQ-003`): the number of its next case key, and its cases, each a
    bullet's first line."""
    found: dict[str, tuple[int, list[str]]] = {}
    for spec in sorted(SPECS.glob("req-*.md")):
        if spec.name.endswith(".history.md"):
            continue
        text = spec.read_text(encoding="utf-8")
        following = re.search(r"^\| \*\*Next case key\*\* \| D(\d{3,}) \|$", text, re.M)
        assert following, f"{spec.name}: no Next case key"
        done = re.findall(r"^\*\*Definition of Done\*\*:(.*?)(?=^#|\Z)", text, re.M | re.S)
        cases = [line for part in done for line in part.splitlines() if line[:1].strip()]
        found[spec.name[:7].upper()] = (int(following[1]), cases)
    return found


def case_key(case: str) -> str:
    """The key a case starts with, or "" where it has none."""
    match = re.match(rf"- ({CASE_KEY}) ", case)
    return match[1] if match else ""


def cited_cases(*folders: str) -> set[str]:
    """The case keys, `REQ-NNN-DNNN`, the Python files of these folders cite."""
    return {
        key
        for folder in folders
        for path in (ROOT / folder).rglob("*.py")
        for key in re.findall(r"\bREQ-\d{3}-D\d+\b", path.read_text(encoding="utf-8"))
    }


def test_each_case_has_a_key_of_its_own_and_names_no_test() -> None:
    specs = specs_cases()
    for spec, (following, cases) in specs.items():
        keys = [case_key(case) for case in cases]
        assert [case for case, key in zip(cases, keys, strict=True) if not key] == [], spec
        assert len(set(keys)) == len(keys), f"{spec}: a key given twice"
        assert max(int(key[1:]) for key in keys) < following, f"{spec}: Next case key"
        assert [case for case in cases if re.search(r"`test_\w+`", case)] == [], spec


def test_each_product_requirement_has_a_case() -> None:
    """On a line of its own below "Definition of Done", as `specs_cases` reads them."""
    for spec in SPECS.glob("req-*.md"):
        for part in re.split(r"^(?=#+ )", spec.read_text(encoding="utf-8"), flags=re.M):
            if re.match(r"#### REQ-\d{3}-PRS-", part) and not spec.name.endswith(".history.md"):
                title = part.splitlines()[0]
                assert re.search(rf"^\*\*Definition of Done\*\*:\n\n- {CASE_KEY} ", part, re.M), (
                    title
                )
                assert not re.search(r"^ +- D\d", part, re.M), f"{title}: an indented case"


def test_tests_cite_every_case_and_only_cases_there_are() -> None:
    """A case marked "(inspection)" or "(benchmark)" needs no test."""
    cases = {
        f"{spec}-{case_key(case)}": case
        for spec, (_, cases) in specs_cases().items()
        for case in cases
    }
    cited = cited_cases("tests", "src")
    assert sorted(cited - cases.keys()) == []
    by_tests = cited_cases("tests")
    assert [
        case
        for key, case in cases.items()
        if key not in by_tests and not case.endswith(("(inspection)", "(benchmark)"))
    ] == []
