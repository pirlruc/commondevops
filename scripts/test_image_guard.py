"""A Dependabot pull request may not change an image it cannot build (CMN-IMGGUARD-001)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/common-image-guard.yml"


def guard(tmp_path: Path, gh_body: str, paths: str) -> subprocess.CompletedProcess[str]:
    """Run the guard step with a stub gh."""
    stub = tmp_path / "gh"
    stub.write_text(f"#!/bin/sh\n{gh_body}\n")
    stub.chmod(0o755)
    parsed = yaml.safe_load(WORKFLOW.read_text())
    script = parsed["jobs"]["guard"]["steps"][0]["run"]
    env = {
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "GITHUB_REPOSITORY": "o/r",
        "NUMBER": "7",
        "IMAGE_PATHS": paths,
    }
    return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=False)


FILES = "printf '%s\\n' {}"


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
    if blocked:
        assert "Take the commits into a feature-* branch" in result.stdout


def test_an_api_error_fails_closed(tmp_path: Path) -> None:
    """No file list means no pass."""
    result = guard(tmp_path, "echo 'HTTP 500' >&2; exit 1", "docker/")
    assert result.returncode != 0


def test_an_empty_answer_fails_closed(tmp_path: Path) -> None:
    """A pull request always changes a file, so an empty list is an error."""
    result = guard(tmp_path, "true", "docker/")
    assert result.returncode == 1
    assert "lists no changed file" in result.stdout


def test_empty_paths_check_nothing_and_fail(tmp_path: Path) -> None:
    """An input with only spaces is an error, not a pass (CI-035)."""
    result = guard(tmp_path, FILES.format("docker/x"), " \n ")
    assert result.returncode == 1
    assert "nothing was checked" in result.stdout


def test_only_a_dependabot_pull_request_runs_the_guard() -> None:
    """Other events and authors skip the job, which the required job accepts."""
    condition = yaml.safe_load(WORKFLOW.read_text())["jobs"]["guard"]["if"]
    assert "github.event_name == 'pull_request'" in condition
    assert "github.event.pull_request.user.login == 'dependabot[bot]'" in condition
