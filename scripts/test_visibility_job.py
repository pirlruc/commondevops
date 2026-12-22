"""The security orchestrator reads the visibility from the API (CMN-VISIBILITY-001).

A GitHub expression turns a missing field and false into 0, so a comparison of
the event payload with false passes on a schedule that has no such field. Only
a public answer from the API makes Scorecard blocking, and an error is not public.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, shell, step, stub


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
    stub(tmp_path, "gh", gh_body)
    out = tmp_path / "out"
    out.touch()
    script = step("devops-security-orchestrator.yml", "visibility", "Read the visibility")
    result = shell(script, tmp_path, GITHUB_OUTPUT=str(out), GITHUB_REPOSITORY="o/r")
    assert result.returncode == 0, result.stderr
    assert out.read_text() == f"public={public}\n"
    assert ("::warning::" in result.stdout) is warned


def test_no_reusable_workflow_reads_the_event_visibility() -> None:
    """A workflow that a schedule can call does not decide on the event payload."""
    texts = {path.name: path.read_text() for path in sorted(WORKFLOWS.glob("*.yml"))}
    offenders = [name for name, text in texts.items() if "workflow_call" in (yaml.safe_load(text).get(True) or {}) and "repository.private" in text]
    assert offenders == []
