"""A hash-locked file that cannot work fails before any resolve (CMN-LOCKCHK-001).

A line without == or without a hash, an include of another file, a lock with no
requirement, a pattern with no file and an unreadable file are reported from the
text alone. Nothing that was not read counts as a pass (CI-035).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_hash_locks as chl
import pytest

SETTINGS = chl.Settings("uv", "3.13", Path("/scratch"))
GOOD = "six==1.17.0 \\\n    --hash=sha256:aa \\\n    --hash=sha256:bb\n"


def ok(command: list[str]) -> subprocess.CompletedProcess[str]:
    """A resolver that resolves everything."""
    return subprocess.CompletedProcess(command, 0, "", "")


def write(root: Path, name: str, text: str) -> None:
    """Write one file below root."""
    (root / name).write_text(text)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("six>=1.0 --hash=sha256:aa\n", "six>=1.0 is not pinned with =="),
        ("six==1.17.0\n", "six==1.17.0 has no --hash"),
        ("-r other.txt\n" + GOOD, "'-r' includes another file"),
        ("# only a comment\n--index-url https://x\n", "no requirement, so nothing was checked"),
    ],
)
def test_text_errors_stop_before_pip(tmp_path: Path, text: str, message: str) -> None:
    """A lock that cannot work is reported without a resolve."""
    write(tmp_path, "a.txt", text)
    calls: list[list[str]] = []

    def record(command: list[str]) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return ok(command)

    errors = chl.check(tmp_path, ["a.txt"], SETTINGS, run=record)
    assert any(message in e for e in errors), errors
    assert calls == []


def test_a_pattern_without_a_file_fails(tmp_path: Path) -> None:
    """Nothing read is not a pass (CI-035)."""
    assert chl.check(tmp_path, ["missing/*.txt"], SETTINGS, run=ok) == ["missing/*.txt: no file matches, so nothing was checked"]


def test_an_unreadable_file_fails(tmp_path: Path) -> None:
    """A file that cannot be read fails closed (CI-022)."""
    write(tmp_path, "a.txt", GOOD)
    (tmp_path / "a.txt").chmod(0)
    try:
        errors = chl.check(tmp_path, ["a.txt"], SETTINGS, run=ok)
    finally:
        (tmp_path / "a.txt").chmod(0o644)
    assert len(errors) == 1
    assert "cannot read it" in errors[0]
