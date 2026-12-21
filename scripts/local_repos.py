"""Test helper: a caller repository and a tool repository for the local runner.

The repositories are real, because the runner reads commits, tracked files, and
the index. They live below the test directory and need no network.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from textwrap import dedent
from typing import Any

from ops_local_checkout import Places
from ops_local_job import Job, JobRun, Result

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
CHECKOUT = "actions/checkout@v7"


def commit(root: Path) -> str:
    """Commit every file and return the commit."""
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run([*GIT, "commit", "-qm", "c"], cwd=root, check=True)
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def repository(root: Path, files: dict[str, str]) -> str:
    """Create a repository with ``origin/main`` and return its commit."""
    root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    write(root, files)
    sha = commit(root)
    subprocess.run(["git", "update-ref", "refs/remotes/origin/main", sha], cwd=root, check=True)
    return sha


def write(root: Path, files: dict[str, str]) -> None:
    """Write files below a folder."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(text))


def places(tmp_path: Path) -> Places:
    """Return the folders of a run below a test directory."""
    return Places(tmp_path / "caller", tmp_path / "tools", tmp_path / "work", tmp_path / "home", Path("/usr/bin"))


def github(sha: str) -> dict[str, Any]:
    """Return a small ``github`` context."""
    return {"repository": "o/caller", "sha": sha, "event_name": "pull_request", "token": ""}


def execute(tmp_path: Path, *steps: dict[str, Any], **spec: Any) -> Result:
    """Run one job."""
    contexts = {"github": github("a" * 40), "inputs": {"word": "hi"}, "secrets": {}, "env": {}}
    job = Job("job", {"steps": list(steps), **spec}, contexts, {"SHARED": "${{ inputs.word }}"})
    return JobRun(job, places(tmp_path)).run()
