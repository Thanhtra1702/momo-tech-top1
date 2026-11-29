"""Property 11: Submission package excludes forbidden files.

Runs scripts/make_submission_zip.ps1 against synthetic temp trees. The script
derives its root from its own location (parent of its directory), so a copy is
placed in <tmp>/scripts/ and the real repository is never touched.
"""
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "make_submission_zip.ps1"
PS = shutil.which("pwsh") or shutil.which("powershell")

pytestmark = pytest.mark.skipif(
    PS is None or not SCRIPT.exists(), reason="PowerShell or script unavailable"
)

# Script spawns are slow (~1-2s each), so use 20 examples per property.
CFG = settings(max_examples=20, deadline=None, suppress_health_check=list(HealthCheck))

name = st.text(alphabet="abcdefghij", min_size=1, max_size=6)
subdir = st.sampled_from(["", "app", "backend/data", "docs/x"])
safe_files = st.dictionaries(
    st.tuples(subdir, name.map(lambda n: f"f_{n}.txt")),
    st.text(alphabet="abc xyz\n", max_size=40),
    min_size=1,
    max_size=5,
)
# Content a leak scan would flag, placed in files that must be excluded anyway.
KEY = "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2"
forbidden = st.lists(
    st.tuples(
        subdir,
        st.sampled_from([".env", "dev.db", "x.sqlite3", "a.db-wal", "b.db-shm", "m.pyc", "old.zip"]),
        st.sampled_from(["", "LLM_API_KEY=" + KEY, KEY]),
    ),
    max_size=5,
)


def _write(root: Path, rel_dir: str, fname: str, content: str) -> str:
    d = root / rel_dir if rel_dir else root
    d.mkdir(parents=True, exist_ok=True)
    (d / fname).write_text(content, encoding="utf-8")
    return (Path(rel_dir) / fname).as_posix()


def _run(root: Path):
    (root / "scripts").mkdir(exist_ok=True)
    shutil.copy(SCRIPT, root / "scripts" / SCRIPT.name)
    out = root / "out.zip"
    proc = subprocess.run(
        [PS, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
         "-File", str(root / "scripts" / SCRIPT.name), "-Out", str(out)],
        cwd=root, capture_output=True, text=True, timeout=120,
    )
    return proc, out


@CFG
@given(safe=safe_files, bad=forbidden)
def test_forbidden_files_excluded(safe, bad):
    """**Validates: Requirements 6.7**"""
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        expected = {_write(root, d, n, c) for (d, n), c in safe.items()}
        expected.add("scripts/" + SCRIPT.name)  # the script copy itself is part of the tree
        for d, n, c in bad:
            _write(root, d, n, c)
        proc, out = _run(root)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        with zipfile.ZipFile(out) as z:
            names = {n.replace("\\", "/") for n in z.namelist() if not n.endswith("/")}
            assert names == expected
            for n in names:
                base = n.rsplit("/", 1)[-1]
                assert base != ".env" and not base.endswith((".db", ".sqlite3", ".pyc", ".zip"))
                assert KEY not in z.read(n).decode("utf-8", "ignore")


@CFG
@given(
    safe=safe_files,
    planted=st.sampled_from(["token " + KEY, "LLM_API_KEY=" + KEY]),
    where=subdir,
    fname=name.map(lambda n: f"leak_{n}.txt"),
)
def test_key_shaped_string_aborts_without_zip(safe, planted, where, fname):
    """**Validates: Requirements 6.7**"""
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        for (d, n), c in safe.items():
            _write(root, d, n, c)
        _write(root, where, fname, planted)
        proc, out = _run(root)
        assert proc.returncode != 0
        assert not out.exists()
