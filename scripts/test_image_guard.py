"""A Dependabot pull request may not change an image it cannot build (CMN-IMGGUARD-001).

Dependabot gets no secrets, so the image jobs skip its pull requests and the
required job would pass without a build or a scan. The guard fails such a pull
request when it touches a listed path, and fails when it cannot list the files.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, shell, step, stub

FILES = "printf '%s\\n' {}"


def guard(tmp_path: Path, gh_body: str, paths: str) -> subprocess.CompletedProcess[str]:
    """Run the guard step with a stub gh."""
    stub(tmp_path, "gh", gh_body)
    script = step("common-image-guard.yml", "guard", "Fail on a change to an image path")
    return shell(script, tmp_path, GITHUB_REPOSITORY="o/r", NUMBER="7", IMAGE_PATHS=paths)


@pytest.mark.parametrize(
    ("changed", "paths", "blocked"),
    [
        ("docker/ci-cpp/Dockerfile .github/workflows/cpp-codeql.yml", "docker/ci-cpp/ docker/ci-cpp-opencv/", True),
        ("docker/ci-cpp-opencv/Dockerfile", "docker/ci-cpp/\ndocker/ci-cpp-opencv/", True),
        ("docker/ci-python/requirements.txt", "docker/*/requirements*.txt", True),
        (".github/workflows/cpp-codeql.yml uv.lock", "docker/ci-cpp/", False),
        ("docker/ci-cppx/README.md", "docker/ci-cpp/", False),
    ],
)
def test_image_paths_decide(tmp_path: Path, changed: str, paths: str, blocked: bool) -> None:
    """A listed path fails the job, another path passes."""
    result = guard(tmp_path, FILES.format(changed), paths)
    assert (result.returncode != 0) is blocked, result.stdout + result.stderr
    assert ("Take the commits into a feature-* branch" in result.stdout) is blocked


@pytest.mark.parametrize(
    ("gh_body", "paths", "message"),
    [
        ("echo 'HTTP 500' >&2; exit 1", "docker/", ""),
        ("true", "docker/", "lists no changed file"),
        (FILES.format("docker/x"), " \n ", "nothing was checked"),
    ],
)
def test_nothing_read_fails_closed(tmp_path: Path, gh_body: str, paths: str, message: str) -> None:
    """An API error, an empty file list and empty paths fail (CI-035)."""
    result = guard(tmp_path, gh_body, paths)
    assert result.returncode != 0
    assert message in result.stdout


def test_only_a_dependabot_pull_request_runs_the_guard() -> None:
    """Other events and authors skip the job, which the required job accepts."""
    condition = yaml.safe_load((WORKFLOWS / "common-image-guard.yml").read_text())["jobs"]["guard"]["if"]
    assert "github.event_name == 'pull_request'" in condition
    assert "github.event.pull_request.user.login == 'dependabot[bot]'" in condition
