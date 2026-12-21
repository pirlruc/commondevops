"""The OpenAPI comparison finds its base, or says that it compared nothing (CI-035).

A base that the caller names has to resolve. A push has no pull request base,
so the commit before the push takes its place. After a force push that commit
can be gone, and the parent commit is used.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from release_steps import run, step

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]


def commit(work: Path) -> None:
    """Commit every file."""
    subprocess.run(["git", "add", "-A"], cwd=work, check=True)
    subprocess.run([*GIT, "commit", "-qm", "c"], cwd=work, check=True)


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A git repository with one commit and a stub for the diff helper."""
    helper = tmp_path / "_commondevops" / "scripts" / "openapi-diff.sh"
    helper.parent.mkdir(parents=True)
    helper.write_text('echo "diff $*" >> "$LOG"\n')
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    commit(tmp_path)
    return tmp_path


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
