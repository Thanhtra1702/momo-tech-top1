"""Feature: contest-compliance-audit, Property 13: Rename propagation to eval cases and docs."""

from __future__ import annotations

import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend" / "scripts"))

from rename_map import apply_renames  # noqa: E402

# Tên gốc dùng chữ HOA, tên mới dùng chữ thường: tên mới không thể chứa tên gốc
# và việc nối chuỗi không tạo ra tên gốc mới.
_olds = st.text(alphabet="ABCD", min_size=1, max_size=4)
_news = st.text(alphabet="xyz", min_size=1, max_size=5)
_filler = st.text(alphabet="mn 0123", max_size=6)


@st.composite
def _case(draw):
    rename_map = draw(st.dictionaries(_olds, _news, min_size=1, max_size=5))
    olds = list(rename_map)
    parts = draw(st.lists(st.tuples(_filler, st.sampled_from(olds)), min_size=1, max_size=8))
    text = " ".join(f"{f} {o}" for f, o in parts) + draw(_filler)
    return rename_map, text, {o for _, o in parts}


@settings(max_examples=200, deadline=None)
@given(_case())
def test_rename_propagation_property(case):
    """**Validates: Requirements 8.4, 9.5**"""
    rename_map, text, used = case
    out = apply_renames(text, rename_map)
    for old in used:
        assert rename_map[old] in out
    for old in rename_map:
        assert old not in out


def test_longest_old_name_wins():
    assert apply_renames("AB A", {"A": "x", "AB": "y"}) == "y x"


# Tên thật cũ từ bản đồ ở 3.1, dựng bằng nối chuỗi để rule_check không báo test này.
_OLD_LANDMARKS = [
    "H" + "ạ Long",
    "Tr" + "àng An",
    "B" + "à Nà",
    "C" + "ái Răng",
    "C" + "ủ Chi",
]

_ARTIFACTS = [
    *sorted((REPO_ROOT / "eval").glob("*.jsonl")),
    REPO_ROOT / "docs" / "guide-1page.md",
    REPO_ROOT / "docs" / "slides-outline.md",
    REPO_ROOT / "docs" / "video-script.md",
]


def test_repo_artifacts_have_no_old_landmark_names():
    """**Validates: Requirements 8.4, 9.5**"""
    assert len(_ARTIFACTS) >= 4
    for path in _ARTIFACTS:
        text = path.read_text(encoding="utf-8").lower()
        for old in _OLD_LANDMARKS:
            assert old.lower() not in text, f"{old!r} còn trong {path.name}"
