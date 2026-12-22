"""The security orchestrator reads the visibility from the API (CMN-VISIBILITY-001)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"
ORCHESTRATOR = WORKFLOWS / "devops-security-orchestrator.yml"


def read_step(tmp_path: Path, gh_body: str) -> tuple[str, str]:
    """Run the visibility step with a stub gh and return its output file and log."""
    stub = tmp_path / "gh"
    stub.write_text(f"#!/bin/sh\n{gh_body}\n")
    stub.chmod(0o755)
    out = tmp_path / "out"
    out.touch()
    script = yaml.safe_load(ORCHESTRATOR.read_text())["jobs"]["visibility"]["steps"][0]["run"]
    env = {"PATH": f"{tmp_path}:{os.environ['PATH']}", "GITHUB_OUTPUT": str(out), "GITHUB_REPOSITORY": "o/r"}
    result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, check=True)
    return out.read_text(), result.stdout


@pytest.mark.parametrize(
    ("gh_body", "public", "warned"),
    [
        ("echo public", "true", False),
        ("echo private", "false", True),
        ("echo internal", "false", True),
        ("echo 'HTTP 500' >&2; exit 1", "false", True),
    ],
)
def test_visibility_decides_blocking(tmp_path: Path, gh_body: str, public: str, warned: bool) -> None:
    """Only a public answer makes Scorecard blocking. An error is not public."""
    output, log = read_step(tmp_path, gh_body)
    assert output == f"public={public}\n"
    assert ("::warning::" in log) is warned


def test_no_reusable_workflow_reads_the_event_visibility() -> None:
    """A workflow that a schedule can call does not decide on the event payload."""
    offenders = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        parsed = yaml.safe_load(path.read_text())
        if "workflow_call" in (parsed.get(True) or {}) and "repository.private" in path.read_text():
            offenders.append(path.name)
    assert offenders == []
