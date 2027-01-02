"""The daily sweep keeps one issue open while a schedule is silent (CI-072)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import check_schedule_liveness as liveness
import pytest
from test_deviation_reminder import Issues

NOW = "2026-12-14T12:00:00Z"


def sweep(root: Path, monkeypatch: pytest.MonkeyPatch, last_run: str) -> int:
    """Run the command of the sweep on a weekly schedule with this last run."""
    folder = root / ".github" / "workflows"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "weekly.yml").write_text("on:\n  schedule:\n    - cron: '0 4 * * 1'\n")
    monkeypatch.setenv("GH_TOKEN", "tok")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    def fetch(endpoint: str, token: str) -> tuple[int, dict[str, Any]]:
        if endpoint.endswith("per_page=1"):
            return 200, {"workflow_runs": [{"created_at": last_run}]}
        return 200, {"state": "active"}

    options = [str(root), "--repo", "o/r", "--now", NOW, "--strict", "--issue"]
    return liveness.main(options, fetcher=fetch)


def test_one_issue_opens_follows_and_closes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A second sweep opens no second issue, and a run closes it."""
    issues = Issues(monkeypatch)
    # A weekly schedule is silent after two periods and the grace day.
    assert sweep(tmp_path, monkeypatch, "2026-11-23T04:00:00Z") == 1
    assert sweep(tmp_path, monkeypatch, "2026-11-23T04:00:00Z") == 1
    [issue] = issues.items.values()
    assert issue["title"] == "A scheduled workflow stopped running"
    assert "`.github/workflows/weekly.yml`: last schedule run 2026-11-23T04:00:00Z" in issue["body"]
    assert sweep(tmp_path, monkeypatch, "2026-12-14T04:00:00Z") == 0
    assert [item["state"] for item in issues.items.values()] == ["closed"]


def test_an_issue_that_cannot_be_written_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without the issue nobody hears of the stop (CI-035)."""

    def refused(command: list[str], **_: object) -> None:
        raise subprocess.CalledProcessError(1, command, stderr="HTTP 403")

    monkeypatch.setattr(subprocess, "run", refused)
    assert sweep(tmp_path, monkeypatch, "2026-12-14T04:00:00Z") == 2
    assert "error:" in capsys.readouterr().err
