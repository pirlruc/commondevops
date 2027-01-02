"""The daily liveness run reports a silent schedule, and no caller of the sweep needs a new scope (CI-072)."""

from __future__ import annotations

import yaml
from release_steps import WORKFLOWS, step


def parsed(name: str) -> dict:
    """Read one workflow."""
    return yaml.safe_load((WORKFLOWS / name).read_text())


def test_it_runs_daily_and_keeps_one_issue() -> None:
    """A finding fails the run and opens the tracking issue."""
    workflow = parsed("schedule-liveness.yml")
    assert workflow[True]["schedule"][0]["cron"].endswith("* * *")
    assert "workflow_call" not in workflow[True]
    assert workflow["jobs"]["check"]["permissions"] == {"contents": "read", "actions": "read", "issues": "write"}
    assert "--strict --issue" in step("schedule-liveness.yml", "check", "Check the schedules")


def test_the_sweep_asks_its_callers_for_nothing_new() -> None:
    """GitHub checks the scopes of every job of a called workflow at startup."""
    jobs = parsed("artifact-sweep.yml")["jobs"]
    assert [spec["permissions"] for spec in jobs.values()] == [{"actions": "write"}]
