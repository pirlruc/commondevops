"""One issue exists for each deviation that is due, and it follows the entry.

GitHub is a small in-memory issue list, so the tests see which calls change it.
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import deviation_reminder as dr
import pytest

TODAY = dt.date(2026, 12, 21)
ENTRY = "  - {id: DOCKER-SEC-001, key: module, epic: X-001, why: no fix, review: 2026-12-24}\n"


class Issues:
    """Answer ``gh api`` calls for one repository."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Install the stand-in."""
        self.items: dict[int, dict[str, Any]] = {}
        self.writes: list[str] = []
        monkeypatch.setattr(subprocess, "run", self.run)

    def run(self, command: list[str], **options: Any) -> SimpleNamespace:
        """List, create, update, or comment. A job token has no user."""
        if command[2] == "user":
            raise subprocess.CalledProcessError(1, command)
        target = next(part for part in command if part.startswith("repos/"))
        if "?" in target:
            opened = [item for item in self.items.values() if item["state"] == "open"]
            return SimpleNamespace(stdout=json.dumps([opened]))
        self.writes.append(target)
        self.change(command, target, json.loads(options["input"]))
        return SimpleNamespace(stdout="{}")

    def change(self, command: list[str], target: str, values: dict[str, Any]) -> None:
        """Create or update one issue. A comment changes nothing."""
        if target.endswith("/issues"):
            number = len(self.items) + 1
            self.items[number] = {"number": number, "state": "open", **values}
        elif "--method" in command:
            self.items[int(target.rsplit("/", 1)[1])] |= values


@pytest.fixture
def issues(monkeypatch: pytest.MonkeyPatch) -> Issues:
    """An empty issue list."""
    return Issues(monkeypatch)


def remind(root: Path, entries: str, *options: str) -> int:
    """Write the deviations and run the job."""
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs/guardrail-deviations.yml").write_text(f"deviations:\n{entries}")
    return dr.main([str(root), "--repository", "o/r", *options], TODAY)


def test_the_issue_names_the_date_and_the_ignore_lines(tmp_path: Path, issues: Issues) -> None:
    """Only the line with the advisory counts, not each line that cites the deviation."""
    (tmp_path / "docker").mkdir()
    (tmp_path / "docker/.trivyignore.yaml").write_text("- id: CVE-1 # deviation: DOCKER-SEC-001\n  x: 1 # DOCKER-SEC-001\n")
    assert remind(tmp_path, ENTRY) == 0
    body = issues.items[1]["body"]
    assert "is due in 3 days, on **2026-12-24**" in body
    assert "- `docker/.trivyignore.yaml:1: - id: CVE-1`" in body
    assert "x: 1" not in body


def test_one_issue_is_updated_and_then_closed(tmp_path: Path, issues: Issues) -> None:
    """A second run changes nothing. A new date closes the issue with a comment."""
    remind(tmp_path, ENTRY)
    issues.items[2] = {"number": 2, "state": "open", "title": "other", "body": None}
    remind(tmp_path, ENTRY)
    assert len(issues.writes) == 1
    remind(tmp_path, ENTRY.replace("12-24", "12-20"))
    assert "is 1 days late" in issues.items[1]["body"]
    remind(tmp_path, ENTRY.replace("12-24", "12-31"))
    assert [item["state"] for item in issues.items.values()] == ["closed", "open"]
    assert issues.writes[-2:] == ["repos/o/r/issues/1/comments", "repos/o/r/issues/1"]


def test_a_dry_run_writes_nothing(tmp_path: Path, issues: Issues, capsys: pytest.CaptureFixture[str]) -> None:
    """It prints what it would do."""
    assert remind(tmp_path, ENTRY, "--dry-run") == 0
    assert "create: Review the deviation DOCKER-SEC-001 (module) by 2026-12-24" in capsys.readouterr().out
    remind(tmp_path, ENTRY)
    remind(tmp_path, "  []\n", "--dry-run")
    assert "close: Review the deviation" in capsys.readouterr().out
    assert issues.items[1]["state"] == "open"


@pytest.mark.parametrize("entries", ["  - {id: A-001}\n", "  - 5\n"])
def test_an_entry_without_a_date_fails(tmp_path: Path, issues: Issues, entries: str) -> None:
    """It would never be reviewed."""
    assert remind(tmp_path, entries) == 1
    assert not issues.writes


def test_a_missing_file_fails(tmp_path: Path) -> None:
    """The caller asked for a reminder of nothing (CI-035)."""
    assert dr.main([str(tmp_path), "--repository", "o/r"]) == 1


def test_a_quoted_review_date_gives_a_reminder(tmp_path: Path, issues: Issues) -> None:
    """The schema says that the date is a string."""
    assert remind(tmp_path, ENTRY.replace("2026-12-24", '"2026-12-24"')) == 0
    assert "on **2026-12-24**" in issues.items[1]["body"]


@pytest.mark.parametrize(
    ("value", "message"),
    [("2026-12-24T00:00:00Z", "a date and a time"), ("soon", "has no review date")],
)
def test_another_value_is_named(
    tmp_path: Path, issues: Issues, capsys: pytest.CaptureFixture[str], value: str, message: str
) -> None:
    """The message says what is wrong."""
    assert remind(tmp_path, ENTRY.replace("2026-12-24", value)) == 1
    assert message in capsys.readouterr().out
    assert not issues.writes


def test_ignore_files_of_other_repositories_are_skipped(tmp_path: Path, issues: Issues) -> None:
    """Submodules, virtual environments, and packages are not ours."""
    folders = (".git", "docs/guardrails", ".github/scaffold", "web/.venv", "web/node_modules", "own")
    for folder in folders:
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / ".trivyignore").write_text("CVE-1 # DOCKER-SEC-001\n")
    assert remind(tmp_path, ENTRY) == 0
    body = issues.items[1]["body"]
    assert [line for line in body.splitlines() if "trivyignore" in line] == ["- `own/.trivyignore:1: CVE-1`"]
