"""The images are pushed to Docker Hub unless turned off, and only with credentials (CMN-NJORD-001-T3).

The Overview workflow has the same decision in ``test_hub_description.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from release_steps import WORKFLOWS, run, step

IMAGES = ["ci-iac", "ci-lint", "ci-supply-chain"]
ON = "needs.settings.outputs.dockerhub == 'true'"


@pytest.mark.parametrize("image", IMAGES)
def test_the_publish_leaves_docker_hub_out(image: str) -> None:
    """An empty image name publishes to GHCR only, and the run still happens."""
    job = yaml.safe_load((WORKFLOWS / f"{image}-image.yml").read_text())["jobs"]["pipeline"]
    assert job["needs"] == "settings"
    assert job["with"]["dockerhub_image"] == f"${{{{ {ON} && 'pirlruc/{image}' || '' }}}}"


@pytest.mark.parametrize("image", IMAGES)
@pytest.mark.parametrize(
    ("off", "username", "token", "dockerhub"),
    [
        ("false", "true", "true", "true"),
        ("true", "true", "true", "false"),
        ("false", "false", "true", "false"),
        ("false", "true", "false", "false"),
    ],
)
def test_the_decision(tmp_path: Path, image: str, off: str, username: str, token: str, dockerhub: str) -> None:
    """A skip is a notice and never a failure (CI-024)."""
    workflow = f"{image}-image.yml"
    settings = yaml.safe_load((WORKFLOWS / workflow).read_text())["jobs"]["settings"]
    assert settings["steps"][0]["env"] == {
        "TURNED_OFF": "${{ vars.DOCKERHUB_PUBLISH == 'false' }}",
        "HAS_USERNAME": "${{ secrets.DOCKERHUB_USERNAME != '' }}",
        "HAS_TOKEN": "${{ secrets.DOCKERHUB_TOKEN != '' }}",
    }
    output = tmp_path / "output"
    env = {"TURNED_OFF": off, "HAS_USERNAME": username, "HAS_TOKEN": token, "GITHUB_OUTPUT": str(output)}
    assert run(tmp_path, step(workflow, "settings", "Decide whether"), **env)[0] == 0
    assert output.read_text() == f"dockerhub={dockerhub}\n"
