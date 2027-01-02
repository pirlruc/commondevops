"""The gate of common-green-main (CMN-MAINHEALTH-001, REL-PUB-001)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
from release_steps import step

IDENTITY = ("-c", "user.name=t", "-c", "user.email=t@localhost", "-c", "commit.gpgsign=false")
# Stands in for gh api: one JSON file for each address, filtered by the real jq.
GH = """#!/bin/sh
for arg; do
  case "$arg" in repos/*) address="$arg" ;; esac
done
while [ "$#" -gt 1 ] && [ "$1" != --jq ]; do shift; done
file="$ANSWERS/$(printf '%s' "${address%%\\?*}" | tr / _)"
[ -f "$file" ] || exit 1
jq -r "$2" "$file"
"""


def git(folder: Path, *args: str) -> str:
    """Run git and return its output."""
    done = subprocess.run(["git", *IDENTITY, *args], cwd=folder, check=True, capture_output=True, text=True)
    return done.stdout.strip()


class Repository:
    """A checkout with three commits: before, tagged, and after the tag."""

    def __init__(self, root: Path) -> None:
        """Create the commits and an empty set of API answers."""
        self.work = root / "work"
        self.answers = root / "answers"
        self.work.mkdir()
        self.answers.mkdir()
        (root / "gh").write_text(GH)
        (root / "gh").chmod(0o755)
        self.root = root
        git(self.work, "init", "-q")
        self.commits = []
        for name in ("before", "tagged", "after"):
            git(self.work, "commit", "-q", "--allow-empty", "-m", name)
            self.commits.append(git(self.work, "rev-parse", "HEAD"))
        self.answer("repos/o/r", {"default_branch": "main"})
        self.states: dict[str, str] = {}

    def answer(self, address: str, data: Any) -> None:
        """Set the answer of one address."""
        (self.answers / address.replace("/", "_")).write_text(json.dumps(data))

    def workflow(self, name: str, *runs: tuple[int, str, str], state: str = "active") -> None:
        """Add a workflow with its runs on the default branch, newest first.

        Args:
            name: File name.
            runs: Commit number, conclusion, and event of each run.
            state: State of the workflow.
        """
        self.states[name] = state
        listed = [{"path": f".github/workflows/{item}", "state": value} for item, value in self.states.items()]
        listed.append({"path": "dynamic/dependabot/updates", "state": "active"})
        self.answer("repos/o/r/actions/workflows", {"workflows": listed})
        data = [
            {"head_sha": self.commits[number], "conclusion": conclusion, "event": event, "html_url": f"run/{number}"}
            for number, conclusion, event in runs
        ]
        self.answer(f"repos/o/r/actions/workflows/{name}/runs", {"workflow_runs": data})

    def gate(self, workflows: str = "") -> tuple[int, str]:
        """Run the step for a release of the tagged commit.

        Args:
            workflows: The input of the workflow.

        Returns:
            The exit status and the log.
        """
        env = {
            "PATH": f"{self.root}:{os.environ['PATH']}",
            "ANSWERS": str(self.answers),
            "REPO": "o/r",
            "SHA": self.commits[1],
            "WORKFLOWS": workflows,
        }
        done = subprocess.run(
            ["bash", "-e", "-c", step("common-green-main.yml", "green", "Require a green")],
            cwd=self.work,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return done.returncode, done.stdout + done.stderr


@pytest.fixture(name="repo")
def fixture_repo(tmp_path: Path) -> Repository:
    """A repository without a workflow."""
    return Repository(tmp_path)


def test_the_run_of_the_tagged_commit_counts_and_a_later_one_does_not(repo: Repository) -> None:
    """A failure after the tag says nothing about the release."""
    repo.workflow("ci.yml", (2, "failure", "push"), (1, "success", "push"), (0, "failure", "push"))
    assert repo.gate("ci.yml")[0] == 0


def test_the_newest_ancestor_run_counts_when_the_commit_has_none(repo: Repository) -> None:
    """A commit that changes no watched path starts no run."""
    repo.workflow("ci.yml", (0, "failure", "push"))
    status, log = repo.gate("ci.yml")
    assert (status, "failure run/0" in log) == (1, True)


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", "timed_out", "startup_failure", "action_required"])
def test_only_success_is_green(repo: Repository, conclusion: str) -> None:
    """Every other conclusion stops the release."""
    repo.workflow("ci.yml", (1, conclusion, "schedule"), (0, "success", "push"))
    assert repo.gate("ci.yml")[0] == 1


def test_a_skipped_run_and_a_pull_request_run_are_passed_over(repo: Repository) -> None:
    """A fork can name its branch main, and a skipped run ran nothing."""
    repo.workflow("ci.yml", (1, "failure", "pull_request"), (1, "skipped", "push"), (0, "success", "push"))
    assert repo.gate("ci.yml")[0] == 0


def test_without_a_name_every_active_workflow_with_a_run_counts(repo: Repository) -> None:
    """A tag workflow has no run on the branch, and a disabled one is left out."""
    repo.workflow("ci.yml", (1, "success", "push"))
    repo.workflow("release.yml")
    repo.workflow("old.yml", (0, "failure", "push"), state="disabled_manually")
    assert repo.gate()[0] == 0
    repo.workflow("nightly.yml", (1, "failure", "schedule"))
    status, log = repo.gate()
    assert (status, "nightly.yml" in log) == (1, True)


@pytest.mark.parametrize(("names", "runs"), [("ci.yml", []), ("ci.yml", [(2, "success", "push")]), ("", [])])
def test_nothing_to_judge_fails(repo: Repository, names: str, runs: list[tuple[int, str, str]]) -> None:
    """No run, or only runs after the tag, proves nothing (CI-035)."""
    repo.workflow("ci.yml", *runs)
    assert repo.gate(names)[0] == 1


@pytest.mark.parametrize("names", ["gone.yml", "../x.yml", "not a workflow"])
def test_an_unreadable_answer_or_a_wrong_name_fails(repo: Repository, names: str) -> None:
    """The gate fails closed (CI-022)."""
    repo.workflow("ci.yml", (1, "success", "push"))
    assert repo.gate(names)[0] == 1
