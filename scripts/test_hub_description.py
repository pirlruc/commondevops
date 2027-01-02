"""The Docker Hub overviews are pushed unless turned off, and only with credentials (CMN-NJORD-001-T3)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, run, step


def test_every_push_needs_the_decision() -> None:
    """No job logs in to Docker Hub on its own."""
    jobs = yaml.safe_load((WORKFLOWS / "hub-description.yml").read_text())["jobs"]
    pushes = {name: spec for name, spec in jobs.items() if "uses" in spec}
    assert len(pushes) == 3
    assert {(spec["needs"], spec["if"]) for spec in pushes.values()} == {("settings", "needs.settings.outputs.dockerhub == 'true'")}


@pytest.mark.parametrize(
    ("off", "username", "token", "dockerhub"),
    [
        ("false", "true", "true", "true"),
        ("true", "true", "true", "false"),
        ("false", "false", "true", "false"),
        ("false", "true", "false", "false"),
    ],
)
def test_the_decision(tmp_path: Path, off: str, username: str, token: str, dockerhub: str) -> None:
    """A skip is a notice and never a failure (CI-024)."""
    script = step("hub-description.yml", "settings", "Decide whether")
    output = tmp_path / "output"
    env = {"TURNED_OFF": off, "HAS_USERNAME": username, "HAS_TOKEN": token, "GITHUB_OUTPUT": str(output)}
    assert run(tmp_path, script, **env)[0] == 0
    assert output.read_text() == f"dockerhub={dockerhub}\n"
