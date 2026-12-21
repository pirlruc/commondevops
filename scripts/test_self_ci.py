"""Settings of the workflows of this repository (CMN-GATEINT-001, CMN-PUBSAFE-001)."""

from __future__ import annotations

from typing import Any

import yaml
from release_steps import WORKFLOWS


def load(name: str) -> dict[str, Any]:
    """Return one parsed workflow."""
    return dict(yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8")))


def test_image_callers_do_not_cancel_a_publish() -> None:
    """A second run stopped the first one between the tag and the signature."""
    names = sorted(path.name for path in WORKFLOWS.glob("ci-*-image.yml"))
    assert len(names) == 3
    safe = "${{ github.event_name == 'pull_request' }}"
    assert {name: load(name)["concurrency"]["cancel-in-progress"] for name in names} == dict.fromkeys(names, safe)


def test_ruff_checks_every_script() -> None:
    """The list of files missed six of them. scripts/issues_sync is vendored."""
    assert load("devops-ci.yml")["jobs"]["ops-ci"]["with"]["ruff_paths"] == "scripts/*.py"


def test_the_scaffold_job_checks_out_its_scripts_once() -> None:
    """The second checkout replaced the first one with fewer files."""
    steps = load("common-scaffold-verify.yml")["jobs"]["verify"]["steps"]
    assert sum(item.get("with", {}).get("path") == "_commondevops" for item in steps) == 1
