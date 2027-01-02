"""A failed run of the default branch keeps one issue open (CMN-MAINHEALTH-001)."""

from __future__ import annotations

import json
from typing import Any

import pytest
import report_main_health

RUN = "https://github.com/o/r/actions/runs/"


@pytest.fixture(name="issues")
def fixture_issues(monkeypatch: pytest.MonkeyPatch) -> dict[int, dict[str, Any]]:
    """Stand in for the issues of a repository whose default branch is main."""
    stored: dict[int, dict[str, Any]] = {}

    def gh(*args: str, payload: dict[str, str] | None = None) -> Any:
        if args == ("repos/o/r",):
            return {"default_branch": "main"}
        if args == ("user",):
            return {"login": "github-actions[bot]"}
        if args[0] == "--paginate":
            return [[issue for issue in stored.values() if issue["state"] == "open"]]
        if payload is None or args[0].endswith("/comments"):
            return {}
        number = len(stored) + 1 if args == ("repos/o/r/issues",) else int(args[0].rsplit("/", 1)[1])
        stored.setdefault(number, {"number": number, "state": "open"}).update(payload)
        return stored[number]

    monkeypatch.setattr(report_main_health, "gh", gh)
    monkeypatch.setattr("tracking_issues.gh", gh)
    return stored


def report(result: str, run: int = 1, *options: str, ref: str = "refs/heads/main") -> int:
    """Run the report for one job result of the workflow CI."""
    results = json.dumps({"tests": {"result": result}, "docs": {"result": "skipped"}})
    given = ["--repository", "o/r", "--workflow", "CI", "--ref", ref, "--results", results]
    return report_main_health.main([*given, "--run-url", f"{RUN}{run}", *options])


def test_two_failed_runs_give_one_issue(issues: dict[int, dict[str, Any]]) -> None:
    """The second failure updates the issue, and a green run closes it."""
    assert (report("failure", 1), report("failure", 2)) == (0, 0)
    [issue] = issues.values()
    assert (issue["title"], issue["state"]) == ("CI fails on main", "open")
    assert f"{RUN}2" in issue["body"]
    assert "tests" in issue["body"]
    assert report("success", 3) == 0
    assert issue["state"] == "closed"


def test_cancelled_run_changes_nothing(issues: dict[int, dict[str, Any]]) -> None:
    """A cancelled run says neither that the branch is broken nor that it is green."""
    report("failure")
    assert report("cancelled", 2) == 0
    assert [(item["state"], f"{RUN}1" in item["body"]) for item in issues.values()] == [("open", True)]


def test_another_branch_and_a_dry_run_write_nothing(issues: dict[int, dict[str, Any]]) -> None:
    """Only the default branch is watched."""
    assert report("failure", ref="refs/pull/1/merge") == 0
    assert report("failure", 1, "--dry-run") == 0
    assert issues == {}


@pytest.mark.parametrize("results", ["", "{}", "[1]", "{", '{"a": 1}'])
def test_results_that_cannot_be_read_fail(results: str) -> None:
    """An unreadable answer is not a green one (CI-022)."""
    given = ["--repository", "o/r", "--workflow", "CI", "--ref", "x", "--run-url", RUN, "--results", results]
    assert report_main_health.main(given) == 1
