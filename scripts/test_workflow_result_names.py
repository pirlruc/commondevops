"""Tests for the names of artifacts and SARIF categories (CI-058).

Two calls of one reusable workflow in one run share the artifact storage and the
code scanning categories. Only a name that depends on an input keeps them apart.
"""

from __future__ import annotations

from typing import Any

import pytest
import workflow_result_names as wrn

UPLOAD = "actions/upload-artifact@v7"
SARIF = "github/codeql-action/upload-sarif@v4"


def workflow(uses: str, values: dict[str, str] | None, suffix: bool = True) -> dict[Any, Any]:
    """One reusable workflow with one step."""
    inputs = {"concurrency_suffix": {}} if suffix else {}
    step: dict[str, Any] = {"uses": uses}
    if values is not None:
        step["with"] = values
    return {True: {"workflow_call": {"inputs": inputs}}, "jobs": {"scan": {"steps": [step]}, "call": {}}}


@pytest.mark.parametrize(
    ("uses", "values", "found"),
    [
        (UPLOAD, {"name": "results"}, "artifact name 'results'"),
        (UPLOAD, None, "artifact name 'default'"),
        (SARIF, {"category": "trivy"}, "SARIF category 'trivy'"),
        ("github/codeql-action/analyze@v4", {}, "SARIF category 'default'"),
    ],
)
def test_a_fixed_name_is_reported(uses: str, values: dict[str, str] | None, found: str) -> None:
    """The second parallel call would replace the first."""
    errors = wrn.result_name_errors(workflow(uses, values))
    assert errors == [f"scan: {found} does not carry concurrency_suffix (CI-058)"]


def test_other_names_pass() -> None:
    """An input, a matrix value, another action, and a workflow without the input."""
    assert wrn.result_name_errors(workflow(UPLOAD, {"name": "${{ inputs.results_artifact }}"})) == []
    assert wrn.result_name_errors(workflow(SARIF, {"category": "${{ matrix.c }}"})) == []
    assert wrn.result_name_errors(workflow("actions/checkout@v7", {"name": "x"})) == []
    assert wrn.result_name_errors(workflow(UPLOAD, {"name": "x"}, suffix=False)) == []
    assert wrn.result_name_errors({"on": "push"}) == []
    assert wrn.result_name_errors({"on": {"push": None}}) == []


def test_a_step_has_to_clean_the_suffix() -> None:
    """A caller passes a path, and the upload then fails on the slash."""
    raw = workflow(UPLOAD, {"name": "r-${{ inputs.concurrency_suffix }}"})
    assert "has the raw concurrency_suffix" in wrn.result_name_errors(raw)[0]
    clean = workflow(UPLOAD, {"name": "${{ steps.names.outputs.artifact }}"})
    assert "does not carry concurrency_suffix" in wrn.result_name_errors(clean)[0]
    clean["jobs"]["scan"]["steps"].insert(0, {"id": "names", "env": {"SUFFIX": "${{ inputs.concurrency_suffix }}"}})
    assert wrn.result_name_errors(clean) == []
