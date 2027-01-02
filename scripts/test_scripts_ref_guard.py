"""The guard before each scripts checkout refuses a ref that can move (CI-034)."""

from __future__ import annotations

import json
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


def judge(script: str, ref: str, caller: str, own: str) -> subprocess.CompletedProcess[str]:
    """Run a guard for a caller of a workflow that lives in ``own``."""
    job = json.dumps({"status": "success", "workflow_repository": own, "workflow_sha": SHA}, indent=2)
    return subprocess.run(
        ["sh", "-eu", "-c", script],
        env={"PATH": "/usr/bin:/bin", "SCRIPTS_REF": ref, "REPO": caller, "JOB": job},
        capture_output=True, text=True, check=False,
    )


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
    done = judge(guards()[0], ref, repo, "pirlruc/commondevops")
    assert done.returncode == code, done.stderr


def all_guards() -> list[str]:
    """Return every guard that asks whether the caller is this repository."""
    found = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].values():
            found += [step["run"] for step in job.get("steps", []) if '"${REPO}" != ' in step.get("run", "")]
    return found


@pytest.mark.parametrize(("caller", "code"), [("NewOwner/commondevops", 0), ("pirlruc/commondevops", 1)])
def test_the_own_repository_is_not_a_fixed_name(caller: str, code: int) -> None:
    """After a transfer the repository still knows itself, and the old name is a caller like any other."""
    found = all_guards()
    assert len(found) == 25
    assert {judge(script, "", caller, "NewOwner/commondevops").returncode for script in found} == {code}


def test_no_workflow_compares_with_a_fixed_owner() -> None:
    """The move to another owner needs no edit of a guard."""
    assert [p.name for p in WORKFLOWS.glob("*.yml") if '!= "pirlruc/' in p.read_text(encoding="utf-8")] == []
