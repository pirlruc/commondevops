"""The Dependabot step runs the real checker of the scaffold (CMN-AUDIT22-001-T13).

The tests copy the scaffold of this repository into a caller, as the job's
checkout does.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest
from test_doc_verify_dependabot import SCRIPT, SCRIPTS, caller, run

__all__ = ["caller"]

SCAFFOLD = SCRIPTS.parent / ".github" / "scaffold" / "scripts"
pytestmark = pytest.mark.skipif(
    not (SCAFFOLD / SCRIPT).is_file(),
    reason="the private .github/scaffold submodule is not checked out, as on a Dependabot pull request",
)

IGNORE = """version: 2
updates:
  - package-ecosystem: pip
    directory: /
    cooldown:
      default-days: {days}
    ignore:
      {comment}
      - dependency-name: x
"""


def real(caller: Path, dependabot: str) -> tuple[int, str]:
    """Run the step on the scaffold of this repository, copied into the caller."""
    target = caller / ".github" / "scaffold" / "scripts"
    target.mkdir(parents=True)
    for source in [SCAFFOLD / SCRIPT, *SCAFFOLD.glob("dependabot_*.py")]:
        shutil.copy2(source, target / source.name)
    (caller / ".ci-venv" / "bin" / "python").write_text(f'#!/bin/sh\nexec {sys.executable} "$@"\n')
    (caller / "requirements.txt").write_text("")
    (caller / ".github" / "dependabot.yml").write_text(dependabot)
    return run(caller)


@pytest.mark.parametrize(
    ("days", "comment", "status", "text"),
    [
        (7, "# SC-DEP-003 review: 2099-12-31", 0, "dependabot registry check ok"),
        (7, "# held by hand", 1, "ignore of x needs a comment with a Guardrail ID and review"),
        (1, "# SC-DEP-003 review: 2099-12-31", 1, "waits 1 days, below 7"),
    ],
)
def test_the_checker_of_the_scaffold(caller: Path, days: int, comment: str, status: int, text: str) -> None:
    """The checker reads the profile that stands in for the pin."""
    code, log = real(caller, IGNORE.format(days=days, comment=comment))
    assert code == status
    assert text in log


def test_a_submodule_needs_a_git_registry(caller: Path) -> None:
    """GS-DEP-REGPIP-001: the updater clones the submodules."""
    (caller / ".gitmodules").write_text("")
    code, log = real(caller, IGNORE.format(days=7, comment="# SC-DEP-003 review: 2099-12-31"))
    assert code == 1
    assert "has no git registry" in log
