"""The Docker Hub overviews are pushed only when the variable opts in (CMN-NJORD-001-T3)."""

from __future__ import annotations

import yaml
from release_steps import WORKFLOWS


def test_every_job_needs_the_variable() -> None:
    """Without it no job logs in to Docker Hub."""
    jobs = yaml.safe_load((WORKFLOWS / "hub-description.yml").read_text())["jobs"]
    assert {spec.get("if") for spec in jobs.values()} == {"vars.DOCKERHUB_PUBLISH == 'true'"}
