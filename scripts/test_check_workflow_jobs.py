"""Tests for the workflow job checks (CI-034, CI-071)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import check_workflow_jobs as cwj
import pytest
import yaml

FALLBACK = "${{ inputs.scripts_ref || github.sha }}"
RESOLVE = {"env": {"REF": "${{ inputs.scripts_ref }}"}, "run": 'git rev-parse "refs/tags/${REF}"'}


def workflow(ref: str, permissions: object, *extra: dict[str, Any], required: bool = False) -> dict[str, Any]:
    """One reusable workflow whose job checks out a ref."""
    checkout = {"uses": "actions/checkout@v7", "with": {"ref": ref}}
    return {
        "on": {"workflow_call": {"inputs": {"scripts_ref": {"required": required}}}},
        "jobs": {"build": {"permissions": permissions, "steps": [*extra, checkout]}},
    }


def test_an_optional_ref_needs_the_sha_fallback() -> None:
    """An empty optional input would check out the default branch."""
    errors = cwj.ref_input_errors(workflow("${{ inputs.scripts_ref }}", {"contents": "read"}))
    assert errors == ["build: an empty scripts_ref does not fall back to github.sha (CI-034)"]
    assert cwj.ref_input_errors(workflow(FALLBACK, {"contents": "read"})) == []
    needed = workflow("${{ inputs.scripts_ref }}", {"contents": "read"}, required=True)
    assert cwj.ref_input_errors(needed) == []


@pytest.mark.parametrize("permissions", [{"packages": "write"}, "write-all", None])
def test_a_privileged_job_rejects_a_branch(permissions: object) -> None:
    """A write scope needs a step that proves the ref cannot move."""
    errors = cwj.ref_input_errors(workflow(FALLBACK, permissions))
    assert errors == [
        "build: has a write scope and does not reject a branch in scripts_ref (CI-034)"
    ]
    assert cwj.ref_input_errors(workflow(FALLBACK, permissions, RESOLVE)) == []


def test_other_checkouts_are_ignored() -> None:
    """A fixed ref, a read-all token, and a step without a checkout pass."""
    assert cwj.ref_input_errors(workflow("main", "write-all")) == []
    assert cwj.ref_input_errors(workflow(FALLBACK, "read-all", {"run": "true"})) == []
    assert cwj.ref_input_errors({"on": "push", "jobs": {"call": {"uses": "./x.yml"}}}) == []


def test_main_reports_each_problem(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The bare key on parses as True in YAML 1.1 and is still read."""
    assert cwj.main(["check", str(tmp_path)]) == 1
    good = tmp_path / "good.yml"
    good.write_text("on:\n  push:\njobs:\n  a:\n    runs-on: x\n")
    assert cwj.main(["check", str(tmp_path)]) == 0
    bad = workflow("${{ inputs.scripts_ref }}", {"contents": "read"})
    bad["jobs"]["late"] = {"needs": ["maybe"], "runs-on": "x"}
    bad["jobs"]["maybe"] = {"if": "inputs.run", "runs-on": "x"}
    (tmp_path / "bad.yaml").write_text(yaml.safe_dump(bad))
    assert cwj.main(["check", str(tmp_path)]) == 1
    printed = capsys.readouterr().err
    assert "bad.yaml: late: needs skippable job(s) maybe" in printed
    assert "bad.yaml: build: an empty scripts_ref" in printed
