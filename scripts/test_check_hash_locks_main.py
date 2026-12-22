"""The entry point of the hash-lock check (CMN-LOCKCHK-001).

Each problem is printed as one workflow error line and the exit code is 1. A
pass prints how many patterns were checked and for which Python.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import check_hash_locks as chl
import pytest

GOOD = "six==1.17.0 \\\n    --hash=sha256:aa \\\n    --hash=sha256:bb\n"


def ok(command: list[str]) -> subprocess.CompletedProcess[str]:
    """A resolver that resolves everything."""
    return subprocess.CompletedProcess(command, 0, "", "")


def write(root: Path, name: str, text: str) -> None:
    """Write one file below root."""
    (root / name).write_text(text)


def test_main_prints_errors_and_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """One line per problem, then exit 1."""
    assert chl.main([str(tmp_path), "none.txt", "--python-version", "3.13"]) == 1
    assert capsys.readouterr().out == "::error::none.txt: no file matches, so nothing was checked\n"


def test_main_passes_a_full_lock(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A pass prints a summary."""
    write(tmp_path, "a.txt", GOOD)
    assert chl.main([str(tmp_path), "a.txt", "--python-version", "3.13"], run=ok) == 0
    assert "hash locks ok" in capsys.readouterr().out
