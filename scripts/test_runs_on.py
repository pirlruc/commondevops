"""A caller chooses the runner of every reusable Linux job (CI-018, CMN-NJORD-001)."""

from __future__ import annotations

import yaml
from release_steps import WORKFLOWS


def reusable() -> list[tuple[str, dict]]:
    """Return every workflow that another repository can call."""
    parsed = [(path.name, yaml.safe_load(path.read_text())) for path in sorted(WORKFLOWS.glob("*.yml"))]
    return [(name, data) for name, data in parsed if isinstance(data[True], dict) and "workflow_call" in data[True]]


def test_no_linux_job_has_a_literal_label() -> None:
    """macOS jobs keep their label."""
    found = [
        f"{name}:{job}"
        for name, data in reusable()
        for job, spec in data["jobs"].items()
        if str(spec.get("runs-on", "")).startswith("ubuntu")
    ]
    assert found == []


def test_a_call_of_a_sibling_passes_the_runner_on() -> None:
    """A self-hosted caller gets no job on a hosted runner from a workflow of this repository."""
    found = [
        f"{name}:{job}"
        for name, data in reusable()
        for job, spec in data["jobs"].items()
        if str(spec.get("uses", "")).startswith("./") and "inputs.runs_on" not in str(spec.get("with", {}).get("runs_on", ""))
    ]
    assert found == []
