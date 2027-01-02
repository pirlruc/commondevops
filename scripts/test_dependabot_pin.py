"""The issue check passes where Dependabot checks no guardrails pin out (CI-024).

Dependabot leaves docs/guardrails as the empty folder of its gitlink. The issue
check then keeps the deviation ids unread and runs the rest of the validation.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SYNC = Path(__file__).resolve().parent / "issues-sync.py"
MANIFEST = "milestones:\n- name: m\n  epics:\n  - {id: AAA-001, status: open, title: t}\n"
DEVIATION = "deviations:\n- {id: CI-001, epic: AAA-001, why: w, owner: o, approved_by: a, review: 2999-01-01}\n"


@pytest.mark.parametrize(
    ("gitlink", "code", "line"),
    [(True, 0, "deviation ids were not compared"), (False, 1, "no guardrails.md")],
)
def test_the_manifest_is_valid_without_the_pack(tmp_path: Path, gitlink: bool, code: int, line: str) -> None:
    """Only an empty folder that no gitlink explains still fails."""
    (tmp_path / "docs" / "guardrails").mkdir(parents=True)
    (tmp_path / "docs" / "issues.yml").write_text(MANIFEST)
    (tmp_path / "docs" / "guardrail-deviations.yml").write_text(DEVIATION)
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "init", "-q"], check=True)
    if gitlink:
        pin = f"160000,{'a' * 40},docs/guardrails"
        subprocess.run([*git, "update-index", "--add", "--cacheinfo", pin], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "pin"], check=True)

    command = [sys.executable, str(SYNC), "--yaml", "docs/issues.yml", "--validate-only"]
    found = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, check=False)
    assert found.returncode == code, found.stderr
    assert line in found.stderr
