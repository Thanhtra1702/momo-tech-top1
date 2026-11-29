"""Rule_Check: quét kho mã để tìm tên Real_Entity nằm ngoài ALLOWLIST. Thoát mã 1 nếu có vi phạm.

Chạy: python backend/scripts/rule_check.py [đường_dẫn ...]
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping, Sequence

_HERE = Path(__file__).resolve().parent
_BACKEND = _HERE.parent
REPO_ROOT = _BACKEND.parent
for _p in (str(_HERE), str(_BACKEND)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.scamcheck import fold as _scam_fold  # noqa: E402
from denylist import ALLOWLIST, REAL_ENTITY_DENYLIST  # noqa: E402

DEFAULT_ROOTS = ("backend", "frontend/src", "contracts", "eval", "docs", "README.md")
SKIP_DIRS = {".git", "node_modules", ".venv", "dist", "__pycache__", ".pytest_cache", ".hypothesis"}
# denylist.py là chính danh sách cấm; test_rule_check.py cần thuật ngữ cấm làm fixture để kiểm thử bộ quét.
SKIP_FILES = {"denylist.py", "test_rule_check.py"}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".db", ".sqlite", ".pyc",
                   ".woff", ".woff2", ".ttf", ".eot", ".mp4", ".mp3"}
EXCERPT_LEN = 120


@dataclass(frozen=True)
class Match:
    path: str
    line_no: int
    term: str
    excerpt: str


@dataclass(frozen=True)
class Violation:
    path: str
    line_no: int
    term: str
    excerpt: str


def fold(text: str) -> str:
    """Hạ chữ thường, bỏ dấu; giữ nguyên độ dài (dùng lại scamcheck.fold)."""
    return _scam_fold(text)


def _check_terms(terms: Iterable[str]) -> None:
    for t in terms:
        if not t or not t.strip():
            raise ValueError("deny/allow term must not be empty")


_check_terms(REAL_ENTITY_DENYLIST)
_check_terms(ALLOWLIST)


@lru_cache(maxsize=32)
def _compile(terms: tuple[str, ...]) -> tuple[tuple[str, re.Pattern[str]], ...]:
    out = []
    for term in terms:
        folded = " ".join(fold(term).split())
        pat = r"\s+".join(re.escape(part) for part in folded.split(" "))
        out.append((term, re.compile(rf"(?<![a-z0-9]){pat}(?![a-z0-9])")))
    return tuple(out)


def scan_text(text: str, denylist: Sequence[str] = REAL_ENTITY_DENYLIST,
              allowlist: Mapping[str, str] = ALLOWLIST) -> list[Match]:
    """Trả về các lần khớp thuật ngữ cấm (mỗi thuật ngữ tối đa một lần trên mỗi dòng), bỏ qua thuật ngữ trong allowlist."""
    _check_terms(denylist)
    allowed = {" ".join(fold(t).split()) for t in allowlist}
    patterns = _compile(tuple(denylist))
    matches: list[Match] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        folded = fold(line)
        for term, rx in patterns:
            if " ".join(fold(term).split()) in allowed:
                continue
            if rx.search(folded):
                matches.append(Match("", line_no, term, line.strip()[:EXCERPT_LEN]))
    return matches


def _is_binary(data: bytes) -> bool:
    return b"\x00" in data[:8192]


def _iter_files(paths: Iterable[Path]) -> Iterable[Path]:
    for p in paths:
        if not p.exists():
            print(f"warning: path not found: {p}", file=sys.stderr)
            continue
        if p.is_file():
            if p.name not in SKIP_FILES and p.suffix.lower() not in BINARY_SUFFIXES:
                yield p
            continue
        try:
            children = sorted(p.iterdir())
        except OSError as exc:
            print(f"warning: cannot read directory {p}: {exc}", file=sys.stderr)
            continue
        for child in children:
            if child.is_dir():
                if child.name in SKIP_DIRS:
                    continue
                yield from _iter_files([child])
            else:
                yield from _iter_files([child])


def scan_paths(paths: Sequence[Path], denylist: Sequence[str] = REAL_ENTITY_DENYLIST,
               allowlist: Mapping[str, str] = ALLOWLIST) -> list[Violation]:
    violations: list[Violation] = []
    for f in _iter_files([Path(p) for p in paths]):
        try:
            data = f.read_bytes()
            if _is_binary(data):
                continue
            text = data.decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"warning: skipping unreadable file {f}: {exc}", file=sys.stderr)
            continue
        for m in scan_text(text, denylist, allowlist):
            violations.append(Violation(str(f), m.line_no, m.term, m.excerpt))
    return violations


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
    args = list(sys.argv[1:] if argv is None else argv)
    paths = [Path(a) for a in args] if args else [REPO_ROOT / r for r in DEFAULT_ROOTS]
    violations = scan_paths(paths)
    for v in violations:
        print(f"{v.path}:{v.line_no}: {v.term!r}: {v.excerpt}")
    if violations:
        print(f"{len(violations)} violation(s) found", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
