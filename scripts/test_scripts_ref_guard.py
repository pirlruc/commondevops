"""The guard before each scripts checkout refuses a ref that can move (CI-034)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
NAME = "Require an immutable scripts_ref (CI-034)"
SHA = "a5bc3b63445b605201ca2e37f906f81575ba8291"


def guards() -> list[str]:
    """Return the script of every guard. The step cannot call a file, because it runs before the checkout."""
    found = []
    for path in WORKFLOWS.glob("*.yml"):
        for job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].values():
            found += [step["run"] for step in job.get("steps", []) if step.get("name") == NAME]
    return found


def test_the_copies_are_equal() -> None:
    """One edited copy would judge a ref differently."""
    found = guards()
    assert len(found) == 22
    assert len(set(found)) == 1


@pytest.mark.parametrize(
    ("ref", "repo", "code"),
    [
        ("", "pirlruc/commondevops", 0),
        ("", "pirlruc/caller", 1),
        (SHA, "pirlruc/caller", 0),
        ("v6.32.0", "pirlruc/caller", 0),
        ("main", "pirlruc/caller", 1),
        ("feature-x", "pirlruc/commondevops", 1),
        ("refs/heads/main", "pirlruc/caller", 1),
        (SHA[:39], "pirlruc/caller", 1),
        (SHA + "0", "pirlruc/caller", 1),
        (SHA.upper(), "pirlruc/caller", 1),
        ("v6.32.0-rc1", "pirlruc/caller", 1),
        ("6.32.0", "pirlruc/caller", 1),
    ],
)
def test_a_ref_that_can_move_fails(ref: str, repo: str, code: int) -> None:
    """Only a full SHA and a release tag pass. An empty ref passes in this repository only."""
    done = subprocess.run(
        ["sh", "-eu", "-c", guards()[0]],
        env={"PATH": "/usr/bin:/bin", "SCRIPTS_REF": ref, "REPO": repo},
        capture_output=True, text=True, check=False,
    )
    assert done.returncode == code, done.stderr
