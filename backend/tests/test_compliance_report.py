"""Structure checks for docs/compliance-audit.md (contest-compliance-audit, task 8.4).

Table-driven tests over the real report for Properties 1, 2, 4, 10, 14, plus
hypothesis-based checks of the Property 12 validator (also run on the real report).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Optional

import pytest
from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs" / "compliance-audit.md"
DEADLINE = date(2026, 12, 3)
LAST_ALLOWED = date(2026, 12, 2)

SEVERITIES = {"Blocker", "Major", "Minor"}
STATUSES = {"Compliant", "Non-compliant", "Needs-confirmation"}
LAWFUL = {"public", "licensed", "consented", "anonymized", "synthetic"}
CONFLICT_LICENSES = ("gpl", "agpl", "lgpl", "sspl", "proprietary", "unlicensed")


# ---------------------------------------------------------------- parsing
def _split_row(line: str) -> list[str]:
    s = line.strip()
    # split on unescaped pipes outside backticks
    cells, cur, in_code = [], "", False
    for ch in s.strip("|"):
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
    cells.append(cur.strip())
    return cells


def parse_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    tables, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and re.match(
            r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]
        ):
            header = _split_row(lines[i])
            rows, j = [], i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append(_split_row(lines[j]))
                j += 1
            tables.append((header, rows))
            i = j
        else:
            i += 1
    return tables


def _table(tables, first_col: str, second_col: Optional[str] = None):
    for header, rows in tables:
        if header[0].lower().startswith(first_col.lower()) and (
            second_col is None or header[1].lower().startswith(second_col.lower())
        ):
            return header, rows
    raise AssertionError(f"table starting with {first_col!r} not found")


@dataclass
class Finding:
    id: str
    rule_ref: str
    area: str
    evidence: str
    severity: str
    status: str
    resolvable: bool = True


@dataclass
class Fix:
    priority: int
    description: str
    effort_hours: float


@dataclass
class ReportModel:
    findings: list[Finding]
    verdict: str
    fixes: list[Fix]
    replacement_idea: Optional[dict] = None
    data_assets: list[dict] = field(default_factory=list)


TEXT = REPORT.read_text(encoding="utf-8")
TABLES = parse_tables(TEXT)
FINDING_ROWS = _table(TABLES, "ID", "Rule")[1]
INVENTORY_ROWS = _table(TABLES, "Asset", "Source")[1]
ALLOW_ROWS = _table(TABLES, "Term", "Justification")[1]
DEP_ROWS = _table(TABLES, "Dependency", "Source")[1]
FIX_ROWS = _table(TABLES, "Priority", "Fix")[1]
PLAN_ROWS = _table(TABLES, "Date", "Task")[1]


def real_model() -> ReportModel:
    m = re.search(r"\*\*Verdict:\s*(.+?)\*\*", TEXT)
    assert m, "verdict line missing"
    findings = [
        # A Blocker is resolvable once Compliant; the report lists no open Blocker.
        Finding(*r[:6], resolvable=r[5] != "Non-compliant") for r in FINDING_ROWS
    ]
    fixes = [Fix(int(r[0]), r[1], float(r[2])) for r in FIX_ROWS]
    return ReportModel(findings, m.group(1).strip(), fixes, None)


# ---------------------------------------------------------------- validator (Property 12)
def validate_verdict(model: ReportModel) -> list[str]:
    errs: list[str] = []
    blockers = [f for f in model.findings if f.severity == "Blocker"]
    if model.verdict == "Not acceptable":
        if not any(not f.resolvable for f in blockers):
            errs.append("Not acceptable needs an unresolvable Blocker")
        idea = model.replacement_idea
        if not idea or not all(
            str(idea.get(k, "")).strip()
            for k in ("theme", "target_user", "synthetic_data_statement", "scope")
        ):
            errs.append("Not acceptable needs a complete replacement idea")
    elif model.verdict == "Acceptable after fixes":
        if any(not f.resolvable for f in blockers):
            errs.append("Acceptable verdict with unresolvable Blocker")
        prios = [x.priority for x in model.fixes]
        if prios != sorted(prios):
            errs.append("fixes not sorted by priority")
        if any(x.effort_hours <= 0 for x in model.fixes):
            errs.append("fix effort must be > 0")
    else:
        errs.append("unknown verdict")
    return errs


# ---------------------------------------------------------------- Property 1
REQUIRED_AREAS = {
    "readme data declaration (12.4)": ("12.4",),
    "pre-existing asset declaration (12.5/28.1)": ("12.5", "28.1"),
    "third-party licensing (12.2/12.3/28.3)": ("12.2", "12.3", "28.3"),
    "AI tool declaration (28.4)": ("28.4",),
    "prohibited acts (31)": ("31.",),
    "challenge brief items": ("Đề bài",),
}


@pytest.mark.parametrize("area,needles", list(REQUIRED_AREAS.items()))
def test_property1_required_area_has_finding(area, needles):
    """**Feature: contest-compliance-audit, Property 1: Findings completeness and status validity**

    **Validates: Requirements 1.3, 1.4**
    """
    assert any(any(n in r[1] for n in needles) for r in FINDING_ROWS), area


@pytest.mark.parametrize("row", FINDING_ROWS, ids=[r[0] for r in FINDING_ROWS])
def test_property1_finding_row_valid(row):
    """**Feature: contest-compliance-audit, Property 1: Findings completeness and status validity**

    **Validates: Requirements 1.3, 1.4**
    """
    assert len(row) == 6
    assert row[4] in SEVERITIES
    assert row[5] in STATUSES


def test_property1_ids_unique():
    """**Feature: contest-compliance-audit, Property 1: Findings completeness and status validity**

    **Validates: Requirements 1.3, 1.4**
    """
    ids = [r[0] for r in FINDING_ROWS]
    assert len(ids) == len(set(ids))


# ---------------------------------------------------------------- Property 2
@pytest.mark.parametrize("row", INVENTORY_ROWS, ids=[r[0][:40] for r in INVENTORY_ROWS])
def test_property2_inventory_row_valid(row):
    """**Feature: contest-compliance-audit, Property 2: Data inventory row validity**

    **Validates: Requirements 2.2, 2.3**
    """
    asset, source, _scope, basis = row
    assert source.strip(), "empty source"
    assert basis in LAWFUL


def test_property2_no_undetermined_rows_means_no_blocker_needed():
    """**Feature: contest-compliance-audit, Property 2: Data inventory row validity**

    **Validates: Requirements 2.2, 2.3**
    """
    undetermined = [r for r in INVENTORY_ROWS if not r[1].strip() or r[3] not in LAWFUL]
    assert undetermined == []


# ---------------------------------------------------------------- Property 4
@pytest.mark.parametrize("row", ALLOW_ROWS, ids=[r[0] for r in ALLOW_ROWS])
def test_property4_allowlist_justified(row):
    """**Feature: contest-compliance-audit, Property 4: Brand allowlist justification completeness**

    **Validates: Requirements 3.4**
    """
    assert row[0].strip() and row[1].strip()


# ---------------------------------------------------------------- Property 10
def _parse_dependencies() -> list[tuple[str, str]]:
    deps: list[tuple[str, str]] = []
    for fname in ("requirements.txt", "requirements-dev.txt"):
        for line in (ROOT / "backend" / fname).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith(("#", "-r")):
                continue
            name = re.split(r"[<>=!~;\[ ]", line, maxsplit=1)[0]
            deps.append((name, fname))
    pkg = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    for sect in ("dependencies", "devDependencies"):
        deps += [(n, "package.json") for n in pkg.get(sect, {})]
    return deps


DEPS = _parse_dependencies()


def _dep_row(name: str):
    # Accept "react-dom" written as "React DOM" (hyphen/space equivalence).
    pat = re.compile(
        r"(?<![\w@/.-])" + re.escape(name.lower()).replace(r"\-", r"[- ]") + r"(?![\w/-])"
    )
    for r in DEP_ROWS:
        if pat.search(r[0].lower()):
            return r
    return None


@pytest.mark.parametrize("name,src", DEPS, ids=[d[0] for d in DEPS])
def test_property10_dependency_listed_with_license(name, src):
    """**Feature: contest-compliance-audit, Property 10: Dependency license table completeness and conflict flagging**

    **Validates: Requirements 6.4**
    """
    row = _dep_row(name)
    assert row is not None, f"{name} ({src}) missing from dependency table"
    assert row[2].strip()


@pytest.mark.parametrize("row", DEP_ROWS, ids=[r[0][:30] for r in DEP_ROWS])
def test_property10_conflicting_license_flagged(row):
    """**Feature: contest-compliance-audit, Property 10: Dependency license table completeness and conflict flagging**

    **Validates: Requirements 6.4**
    """
    conflicting = any(t in row[2].lower() for t in CONFLICT_LICENSES)
    assert row[3].strip()
    assert (row[3].lower() != "no") == conflicting


# ---------------------------------------------------------------- Property 14
@pytest.mark.parametrize("row", PLAN_ROWS, ids=[r[0] for r in PLAN_ROWS])
def test_property14_action_date_buffer(row):
    """**Feature: contest-compliance-audit, Property 14: Action plan date-buffer invariant**

    **Validates: Requirements 9.7**
    """
    d = date.fromisoformat(row[0])
    assert d <= LAST_ALLOWED
    assert row[1].strip()


# ---------------------------------------------------------------- non-empty tables
def test_all_report_tables_fully_non_empty():
    """**Feature: contest-compliance-audit, Property 1: Findings completeness and status validity**

    **Validates: Requirements 1.3, 1.4, 2.2**
    """
    assert len(TABLES) >= 8
    for header, rows in TABLES:
        assert rows, f"table {header} has no rows"
        for r in rows:
            assert len(r) == len(header), (header, r)
            assert all(c.strip() for c in r), (header, r)


# ---------------------------------------------------------------- Property 12
def test_property12_real_report_verdict_consistent():
    """**Feature: contest-compliance-audit, Property 12: Verdict consistency with findings and conditional required sections**

    **Validates: Requirements 7.2, 7.6, 7.7**
    """
    model = real_model()
    assert model.verdict in {"Acceptable after fixes", "Not acceptable"}
    assert validate_verdict(model) == []


_text = st.text(alphabet="abcdefg ", min_size=1, max_size=8).filter(lambda s: s.strip())
_sev = st.sampled_from(sorted(SEVERITIES))


@st.composite
def findings_st(draw, force_unresolvable_blocker=False, no_unresolvable_blocker=False):
    fs = []
    for i in range(draw(st.integers(0, 6))):
        sev = draw(_sev)
        res = draw(st.booleans())
        if no_unresolvable_blocker and sev == "Blocker":
            res = True
        fs.append(Finding(f"F-{i}", "r", "a", "e", sev, "Non-compliant", res))
    if force_unresolvable_blocker:
        fs.append(Finding("F-X", "r", "a", "e", "Blocker", "Non-compliant", False))
    return fs


@st.composite
def fixes_st(draw, valid=True):
    prios = sorted(draw(st.lists(st.integers(1, 20), max_size=6)))
    fx = [Fix(p, "d", draw(st.floats(0.1, 40))) for p in prios]
    return fx


@st.composite
def valid_models(draw):
    if draw(st.booleans()):
        idea = {k: draw(_text) for k in ("theme", "target_user", "synthetic_data_statement", "scope")}
        return ReportModel(draw(findings_st(force_unresolvable_blocker=True)), "Not acceptable",
                           draw(fixes_st()), idea)
    return ReportModel(draw(findings_st(no_unresolvable_blocker=True)), "Acceptable after fixes",
                       draw(fixes_st()), None)


@settings(max_examples=150, deadline=None)
@given(valid_models())
def test_property12_valid_models_accepted(model):
    """**Feature: contest-compliance-audit, Property 12: Verdict consistency with findings and conditional required sections**

    **Validates: Requirements 7.2, 7.6, 7.7**
    """
    assert validate_verdict(model) == []


@settings(max_examples=150, deadline=None)
@given(valid_models(), st.integers(0, 3), st.data())
def test_property12_violations_rejected(model, kind, data):
    """**Feature: contest-compliance-audit, Property 12: Verdict consistency with findings and conditional required sections**

    **Validates: Requirements 7.2, 7.6, 7.7**
    """
    if model.verdict == "Not acceptable":
        if kind % 2 == 0:
            model.replacement_idea = None
        else:
            model.replacement_idea = {**model.replacement_idea, "scope": "  "}
        assert validate_verdict(model)
        model2 = ReportModel([f for f in model.findings if f.severity != "Blocker"],
                             "Not acceptable", model.fixes,
                             {"theme": "t", "target_user": "u", "synthetic_data_statement": "s", "scope": "c"})
        assert validate_verdict(model2)
    else:
        bad = list(model.fixes)
        if kind == 0:
            model.findings = model.findings + [Finding("F-Y", "r", "a", "e", "Blocker", "Non-compliant", False)]
        elif kind == 1:
            bad = bad + [Fix(1, "d", 0)]
            model.fixes = bad
        elif kind == 2:
            model.fixes = [Fix(5, "d", 1), Fix(2, "d", 1)] + bad
        else:
            model.verdict = "Maybe"
        assert validate_verdict(model)
