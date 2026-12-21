"""A reusable gate with nothing to check fails, unless the caller opts out (CI-035).

A typo in a path once gave a green job. A directory that does not exist fails
even with ``allow_missing``, because the caller cannot mean that.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from release_steps import run, step


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A git repository with stubs for docker and swift."""
    (tmp_path / "bin").mkdir()
    for tool in ("docker", "swift"):
        stub = tmp_path / "bin" / tool
        stub.write_text(f'#!/bin/sh\necho "{tool} $*" >> "$LOG"\n')
        stub.chmod(0o755)
    (tmp_path / "empty").mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    return tmp_path


@pytest.mark.parametrize(
    ("workdir", "allow", "code"),
    [("typo", "false", 1), ("typo", "true", 1), ("empty", "false", 1), ("empty", "true", 0)],
)
@pytest.mark.parametrize(
    ("workflow", "job", "name"),
    [
        ("common-buf.yml", "buf", "buf lint and breaking"),
        ("common-swift.yml", "swift-linux", "swift test"),
        ("common-swift.yml", "swift-macos", "swift test"),
    ],
)
def test_nothing_to_check_fails(
    work: Path, workflow: str, job: str, name: str, workdir: str, allow: str, code: int
) -> None:
    """A wrong directory always fails. An empty one needs allow_missing."""
    env = {"WORKDIR": workdir, "ALLOW_MISSING": allow, "BASE_REF": "main", "BEFORE_SHA": "", "BUF_IMAGE": "buf"}
    result, log = run(work, step(workflow, job, name), **env)
    assert result == code
    assert log == ""


def test_swift_runs_with_a_package(work: Path) -> None:
    """A package is tested."""
    (work / "empty" / "Package.swift").write_text("x")
    script = step("common-swift.yml", "swift-linux", "swift test")
    assert run(work, script, WORKDIR="empty", ALLOW_MISSING="false") == (0, "swift test\n")


def test_a_caller_without_submodules_has_no_gitlink(work: Path) -> None:
    """Plain git rev-parse prints its argument when the path does not exist."""
    script = step("common-scaffold-verify.yml", "verify", "Submodule gitlinks")
    output = work / "output"
    assert run(work, script, GITHUB_OUTPUT=str(output))[0] == 0
    assert output.read_text() == "guardrails=\nscaffold=\n"


def test_actionlint_reads_every_workflow_in_batches(work: Path) -> None:
    """More files than one batch are all linted, and a failing batch fails the step."""
    folder = work / ".github" / "workflows"
    folder.mkdir(parents=True)
    for number in range(95):
        (folder / f"w{number}.yml").write_text("x")
    stub = work / "bin" / "actionlint"
    stub.write_text('#!/bin/sh\necho "$#" >> "$LOG"\ncase " $* " in *"$BAD"*) exit 1 ;; esac\n')
    stub.chmod(0o755)
    script = step("common-infra-lint.yml", "lint", "actionlint")
    assert run(work, script, BAD="none") == (0, "40\n40\n15\n")
    assert run(work, script, BAD="/w3.yml")[0] != 0
