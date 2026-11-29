"""Property 3: Rule_Check deny-list scanning correctness.

Feature: contest-compliance-audit, Property 3: Rule_Check deny-list scanning correctness
**Validates: Requirements 3.1, 3.2, 8.2**

Every test builds its own temp tree with planted terms, so the result never depends on the state of the repo.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

from scripts.denylist import ALLOWLIST, REAL_ENTITY_DENYLIST
from scripts.rule_check import main, scan_paths

# Filler words that contain no deny-list term.
FILLER = ["alpha", "beta", "lorem", "ipsum", "12345", "xin", "chao", "ve", "may", "bay", "demo", "mau"]

deny_terms = st.sampled_from(REAL_ENTITY_DENYLIST)
allow_terms = st.sampled_from(sorted(ALLOWLIST))
filler_line = st.lists(st.sampled_from(FILLER), min_size=0, max_size=6).map(" ".join)


@st.composite
def recased(draw, term: str) -> str:
    """Random per-character casing of a term (matching must ignore case)."""
    flips = draw(st.lists(st.booleans(), min_size=len(term), max_size=len(term)))
    return "".join(c.upper() if f else c for c, f in zip(term, flips))


@st.composite
def planted_line(draw, term_strategy):
    term = draw(term_strategy)
    shown = draw(recased(term))
    return term, f"{draw(filler_line)} {shown} {draw(filler_line)}"


@st.composite
def corpus(draw):
    """Files (name -> list of lines) plus the planted (file, line_no, term) positions."""
    n_files = draw(st.integers(1, 3))
    files: dict[str, list[str]] = {}
    planted: list[tuple[str, int, str]] = []
    for i in range(n_files):
        name = f"f{i}.txt"
        n_lines = draw(st.integers(1, 8))
        lines: list[str] = []
        for ln in range(1, n_lines + 1):
            kind = draw(st.sampled_from(["clean", "deny", "allow"]))
            if kind == "deny":
                term, line = draw(planted_line(deny_terms))
                planted.append((name, ln, term))
            elif kind == "allow":
                _, line = draw(planted_line(allow_terms))
            else:
                line = draw(filler_line)
            lines.append(line)
        files[name] = lines
    return files, planted


def _write(root: Path, files: dict[str, list[str]]) -> None:
    for name, lines in files.items():
        (root / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


@settings(max_examples=100, deadline=None)
@given(corpus())
def test_planted_terms_reported_at_exact_file_and_line(data):
    files, planted = data
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _write(root, files)
        violations = scan_paths([root])
        found = {(Path(v.path).name, v.line_no, v.term) for v in violations}
        # Each planted term is reported at its exact file and line.
        assert set(planted) <= found
        # Nothing is reported on lines that held no deny term.
        planted_pos = {(f, ln) for f, ln, _ in planted}
        assert {(f, ln) for f, ln, _ in found} <= planted_pos


@settings(max_examples=100, deadline=None)
@given(st.dictionaries(st.sampled_from(["a.txt", "b.md", "c.py"]),
                       st.lists(st.one_of(filler_line, planted_line(allow_terms).map(lambda t: t[1])),
                                min_size=1, max_size=8),
                       min_size=1))
def test_clean_or_allowlisted_corpus_has_no_violations_and_exit_zero(files):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _write(root, files)
        assert scan_paths([root]) == []
        assert main([str(root)]) == 0


@settings(max_examples=100, deadline=None)
@given(corpus())
def test_exit_code_nonzero_iff_violation(data):
    files, planted = data
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        _write(root, files)
        violations = scan_paths([root])
        assert (main([str(root)]) != 0) == bool(violations)
        assert bool(violations) == bool(planted)


@settings(max_examples=50, deadline=None)
@given(deny_terms, filler_line)
def test_term_in_custom_allowlist_is_not_a_violation(term, filler):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "x.txt").write_text(f"{filler} {term} {filler}\n", encoding="utf-8")
        # Use a single-term deny list: the default list has overlapping terms (e.g. "vietjetair" / "vietjetair.com").
        assert scan_paths([root], denylist=[term], allowlist={term: "justified"}) == []
        assert [v.term for v in scan_paths([root], denylist=[term], allowlist={})] == [term]


def test_unreadable_and_binary_files_are_skipped_without_crash():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        (root / "bad.txt").write_bytes(b"\xff\xfe\xfa vietjet")
        (root / "bin.dat").write_bytes(b"\x00\x01 vietjet")
        (root / "ok.txt").write_text("vietjet\n", encoding="utf-8")
        assert [(Path(v.path).name, v.line_no) for v in scan_paths([root])] == [("ok.txt", 1)]
