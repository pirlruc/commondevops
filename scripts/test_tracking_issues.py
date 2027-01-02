"""A manual run updates the issue of the scheduled run, and closes no issue of another person."""

from __future__ import annotations

import json
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest
import tracking_issues as ti

HEAD = "<!-- job:"
ITEM = ti.Reminder("Title", f"{HEAD}a -->\nnew", f"{HEAD}a -->")


def github(monkeypatch: pytest.MonkeyPatch, login: str, issues: list[dict[str, Any]]) -> list[str]:
    """Answer ``gh api``. An empty login is a job token, which has no user. Return the writes."""
    writes: list[str] = []

    def run(command: list[str], **_: Any) -> SimpleNamespace:
        if command[2] == "user":
            if not login:
                raise subprocess.CalledProcessError(1, command, stderr="HTTP 403")
            return SimpleNamespace(stdout=json.dumps({"login": login}))
        target = next(part for part in command if part.startswith("repos/"))
        if "?" in target:
            creator = target.split("creator=")[1].split("&")[0]
            return SimpleNamespace(stdout=json.dumps([[item for item in issues if item["creator"] == creator]]))
        writes.append(target)
        return SimpleNamespace(stdout="{}")

    monkeypatch.setattr(subprocess, "run", run)
    return writes


def issue(number: int, creator: str, marker: str = "a") -> dict[str, Any]:
    """Return one open issue with a marker of the job."""
    return {"number": number, "creator": creator, "title": "Title", "body": f"{HEAD}{marker} -->\nold"}


@pytest.mark.parametrize(
    ("login", "creator"), [("me", ti.AUTHOR), ("me", "me"), ("", ti.AUTHOR)]
)
def test_an_open_issue_is_updated_and_not_duplicated(
    monkeypatch: pytest.MonkeyPatch, login: str, creator: str
) -> None:
    """The issue of the job and the issue of the calling token both count."""
    writes = github(monkeypatch, login, [issue(7, creator)])
    ti.sync("o/r", [ITEM], HEAD, "gone", dry_run=False)
    assert writes == ["repos/o/r/issues/7"]


def test_an_issue_of_another_person_is_left_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    """A marker that someone else wrote does not let the job close the issue."""
    writes = github(monkeypatch, "me", [issue(3, "stranger", "b")])
    ti.sync("o/r", [], HEAD, "gone", dry_run=False)
    assert writes == []
