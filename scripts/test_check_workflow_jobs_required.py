"""The job that stands for all others is found by what it calls (CI-044)."""

from __future__ import annotations

from typing import Any

import check_workflow_jobs as cwj


def test_the_aggregate_is_found_under_any_name() -> None:
    """A job named ci that calls the shared aggregate has to list every job."""
    call = {"uses": "o/r/.github/workflows/common-required-jobs.yml@v1", "with": {"results": "${{ toJSON(needs) }}"}}
    jobs: dict[str, Any] = {"lint": {}, "test": {}, "ci": {**call, "needs": ["lint"]}}
    assert cwj.required_job_errors(jobs) == ["ci: does not need test, so a failure there does not count (CI-044)"]
    jobs["ci"]["needs"] = ["lint", "test"]
    assert cwj.required_job_errors(jobs) == []
    jobs["required"] = {**call, "needs": ["lint", "test", "ci"]}
    assert cwj.required_job_errors(jobs) == ["ci, required: more than one job stands for all others (CI-044)"]


def test_a_call_with_fixed_results_is_no_aggregate() -> None:
    """A call that tests the shared workflow stands for no job of this one."""
    call = {"uses": "o/r/.github/workflows/common-required-jobs.yml@v1", "with": {"results": "{}"}}
    assert cwj.required_job_errors({"a": {}, "one": call, "two": call}) == []
