"""The suppression checker of the pin judges a pull request (CI-067, CMN-GATEINT-001)."""

from __future__ import annotations

from pathlib import Path

import pytest
from release_steps import WORKFLOWS, step
from test_gate_integrity import run


@pytest.fixture
def caller(tmp_path: Path) -> Path:
    """A repository whose own checker accepts everything, beside the pinned one."""
    for folder, code in (("scripts", 0), ("_commondevops/scripts", 3)):
        path = tmp_path / folder / "check_suppressions.py"
        path.parent.mkdir(parents=True)
        path.write_text(f"import sys\nprint({folder!r}, sys.argv[1:])\nsys.exit({code})\n")
    return tmp_path


@pytest.mark.parametrize(("pinned", "folder", "code"), [("true", "_commondevops/scripts", 3), ("false", "scripts", 0)])
def test_the_pinned_checker_judges_the_pull_request(caller: Path, pinned: str, folder: str, code: int) -> None:
    """A pull request that changed its own checker passed."""
    script = step("common-suppression-diff.yml", "suppressions", "Suppression diff")
    env = {"PINNED": pinned, "BASE_REF": "", "PR_BASE": "abc", "DEFAULT_BRANCH": "main"}
    done, output = run(caller, script, **env)
    assert done == code, output
    assert folder in output and "'--base', 'abc'" in output


def test_the_default_branch_is_known_on_a_schedule() -> None:
    """A schedule has no repository in its event. It runs on the default branch."""
    text = (WORKFLOWS / "common-suppression-diff.yml").read_text(encoding="utf-8")
    assert "github.event.repository.default_branch || github.ref_name" in text
