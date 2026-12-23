"""Tests for the workflow job checks (CI-034, CI-071)."""

from __future__ import annotations

from typing import Any

import check_workflow_jobs as cwj
import pytest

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


@pytest.mark.parametrize(
    "script",
    [
        'git rev-parse "refs/tags/${REF}"',
        'gh api "repos/o/r/git/ref/tags/${REF}"',
        '[[ "${REF}" =~ ^[0-9a-f]{40}$ ]]',
        'case "${REF}" in *[!0-9a-f]*) exit 1 ;; esac',
    ],
)
def test_scripts_of_another_repository_need_a_check_before_the_checkout(script: str) -> None:
    """A read-only job also runs the code behind the ref, often with a secret."""
    parsed = workflow(FALLBACK, {"contents": "read"})
    steps = parsed["jobs"]["build"]["steps"]
    steps[0]["with"]["repository"] = "o/r"
    problem = "build: checks out another repository and does not reject a branch in scripts_ref before that (CI-034)"
    check = {"env": {"REF": "${{ inputs.scripts_ref }}"}, "run": script}
    assert cwj.ref_input_errors(parsed) == [problem]
    steps.append(check)
    assert cwj.ref_input_errors(parsed) == [problem]
    steps.insert(0, check)
    assert cwj.ref_input_errors(parsed) == []
    steps[:] = [{"uses": "actions/checkout@v7", "with": {"ref": FALLBACK, "repository": "${{ github.repository }}"}}]
    assert cwj.ref_input_errors(parsed) == []


def test_other_checkouts_are_ignored() -> None:
    """A fixed ref, a read-all token, and a step without a checkout pass."""
    assert cwj.ref_input_errors(workflow("main", "write-all")) == []
    assert cwj.ref_input_errors(workflow(FALLBACK, "read-all", {"run": "true"})) == []
    assert cwj.ref_input_errors({"on": "push", "jobs": {"call": {"uses": "./x.yml"}}}) == []


def test_the_required_job_needs_every_other_job() -> None:
    """A test job that fails skips the build after it, and skipped passes."""
    jobs: dict[str, Any] = {"test": {}, "build": {"needs": "test"}, "required": {"needs": "build", "uses": "o/r/common-required-jobs.yml@v1"}}
    assert cwj.required_job_errors(jobs) == ["required: does not need test, so a failure there does not count (CI-044)"]
    jobs["required"]["needs"] = ["build", "test"]
    assert cwj.required_job_errors(jobs) == []
    jobs["nightly"] = {"if": "github.event_name == 'schedule'"}
    assert cwj.required_job_errors(jobs) == []
    jobs["nightly"] = {"if": "github.event_name == 'schedule' || inputs.all"}
    assert len(cwj.required_job_errors(jobs)) == 1
    del jobs["required"]
    assert cwj.required_job_errors(jobs) == []
