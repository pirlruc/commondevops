"""A reusable gate with nothing to check fails, unless the caller opts out (CI-035)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from release_steps import run, step

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]


def commit(work: Path) -> None:
    """Commit every file."""
    subprocess.run(["git", "add", "-A", "--", ":!bin"], cwd=work, check=True)
    subprocess.run([*GIT, "commit", "-qm", "c"], cwd=work, check=True)


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A git repository with stubs for docker, swift, and the diff helper."""
    (tmp_path / "bin").mkdir()
    helper = tmp_path / "_commondevops" / "scripts" / "openapi-diff.sh"
    helper.parent.mkdir(parents=True)
    helper.write_text('echo "diff $*" >> "$LOG"\n')
    for tool in ("docker", "swift"):
        stub = tmp_path / "bin" / tool
        stub.write_text(f'#!/bin/sh\necho "{tool} $*" >> "$LOG"\n')
        stub.chmod(0o755)
    (tmp_path / "empty").mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    (tmp_path / "README.md").write_text("x")
    commit(tmp_path)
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


def openapi(work: Path, **env: str) -> tuple[int, str]:
    """Run the comparison step for api.yaml."""
    base = {"SPEC": "api.yaml", "ALLOW_MISSING": "false", "BASE_REF": "", "PR_BASE": "", "BEFORE_SHA": ""}
    return run(work, step("common-openapi-diff.yml", "breaking", "oasdiff"), **{**base, **env})


def test_openapi_fails_on_a_ref_that_does_not_exist(work: Path) -> None:
    """A typo in base_ref is not a new document."""
    (work / "api.yaml").write_text("a")
    commit(work)
    assert openapi(work, BASE_REF="typo") == (1, "")
    assert openapi(work, PR_BASE="1" * 40) == (1, "")


@pytest.mark.parametrize(
    "env",
    [{"BASE_REF": "main~1"}, {"BASE_REF": "HEAD~1"}, {}, {"BEFORE_SHA": "0" * 40}, {"BEFORE_SHA": "1" * 40}],
)
def test_openapi_compares_with_the_base_or_the_previous_commit(work: Path, env: dict[str, str]) -> None:
    """A push has no pull request base, so the previous commit is the base."""
    for text in ("a", "b"):
        (work / "api.yaml").write_text(text)
        commit(work)
    assert openapi(work, **env) == (0, "diff .openapi-base/previous.yaml api.yaml\n")
    assert (work / ".openapi-base" / "previous.yaml").read_text() == "a"


def test_openapi_reads_a_branch_from_origin(work: Path) -> None:
    """actions/checkout leaves only the remote branch."""
    (work / "api.yaml").write_text("a")
    commit(work)
    subprocess.run(["git", "update-ref", "refs/remotes/origin/release", "HEAD"], cwd=work, check=True)
    assert openapi(work, BASE_REF="release")[1] == "diff .openapi-base/previous.yaml api.yaml\n"


def test_openapi_accepts_a_new_document(work: Path) -> None:
    """The base commit exists and has no document."""
    (work / "api.yaml").write_text("a")
    commit(work)
    assert openapi(work) == (0, "")
