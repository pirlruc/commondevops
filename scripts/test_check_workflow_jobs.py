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


OPTIONAL = "${{ inputs.scripts_ref }}"
READ = {"contents": "read"}
NO_FALLBACK = "build: an empty scripts_ref does not fall back to github.sha (CI-034)"
PRIVILEGED = "build: has a write scope and does not reject a branch in scripts_ref (CI-034)"
UNCHECKED = "build: checks out another repository and does not reject a branch in scripts_ref before that (CI-034)"


@pytest.mark.parametrize(
    ("ref", "required", "expected"),
    [(OPTIONAL, False, [NO_FALLBACK]), (FALLBACK, False, []), (OPTIONAL, True, [])],
)
def test_an_optional_ref_needs_the_sha_fallback(ref: str, required: bool, expected: list[str]) -> None:
    """An empty optional input would check out the default branch."""
    assert cwj.ref_input_errors(workflow(ref, READ, required=required)) == expected


@pytest.mark.parametrize("permissions", [{"packages": "write"}, "write-all", None])
@pytest.mark.parametrize(("extra", "expected"), [((), [PRIVILEGED]), ((RESOLVE,), [])])
def test_a_privileged_job_rejects_a_branch(permissions: object, extra: tuple[dict[str, Any], ...], expected: list[str]) -> None:
    """A write scope needs a step that proves the ref cannot move."""
    assert cwj.ref_input_errors(workflow(FALLBACK, permissions, *extra)) == expected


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
    parsed = workflow(FALLBACK, READ)
    steps = parsed["jobs"]["build"]["steps"]
    steps[0]["with"]["repository"] = "o/r"
    check = {"env": {"REF": OPTIONAL}, "run": script}
    assert cwj.ref_input_errors(parsed) == [UNCHECKED]
    steps.append(check)
    assert cwj.ref_input_errors(parsed) == [UNCHECKED]
    steps.insert(0, check)
    assert cwj.ref_input_errors(parsed) == []
    steps[:] = [{"uses": "actions/checkout@v7", "with": {"ref": FALLBACK, "repository": "${{ github.repository }}"}}]
    assert cwj.ref_input_errors(parsed) == []


@pytest.mark.parametrize(
    "parsed",
    [
        workflow("main", "write-all"),
        workflow(FALLBACK, "read-all", {"run": "true"}),
        {"on": "push", "jobs": {"call": {"uses": "./x.yml"}}},
    ],
)
def test_other_checkouts_are_ignored(parsed: dict[str, Any]) -> None:
    """A fixed ref, a read-all token, and a step without a checkout pass."""
    assert cwj.ref_input_errors(parsed) == []


def required_jobs(**changes: Any) -> dict[str, Any]:
    """A test job, a build that needs it, and the job that reports both."""
    uses = "o/r/common-required-jobs.yml@v1"
    jobs: dict[str, Any] = {"test": {}, "build": {"needs": "test"}, "required": {"needs": ["build", "test"], "uses": uses}}
    return {**jobs, **changes}


NOT_NEEDED = "required: does not need test, so a failure there does not count (CI-044)"


def test_the_required_job_needs_every_other_job() -> None:
    """A test job that fails skips the build after it, and skipped passes."""
    only_build = {"needs": "build", "uses": "o/r/common-required-jobs.yml@v1"}
    assert cwj.required_job_errors(required_jobs(required=only_build)) == [NOT_NEEDED]
    assert cwj.required_job_errors(required_jobs()) == []


@pytest.mark.parametrize(
    ("condition", "problems"),
    [("github.event_name == 'schedule'", 0), ("github.event_name == 'schedule' || inputs.all", 1)],
)
def test_only_a_scheduled_job_is_left_out_of_the_required_job(condition: str, problems: int) -> None:
    """A condition with another way in counts."""
    assert len(cwj.required_job_errors(required_jobs(nightly={"if": condition}))) == problems


def test_without_the_required_job_nothing_is_asked() -> None:
    """A workflow opts in by having the job."""
    jobs = required_jobs(nightly={"if": "inputs.all"})
    del jobs["required"]
    assert cwj.required_job_errors(jobs) == []
