# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Report open GitHub issues that the manifest does not own."""

from __future__ import annotations

import sys
from typing import Any

from issues_sync.index import _issue_code_from_title, issue_item, open_issue_titles

KINDS = ("Epic", "Task")
# The first line of an issue that a scheduled commondevops job keeps open and closes itself:
# deviation_reminder.py and check_eol.py. Those issues carry no label, only this marker.
REMINDER_MARKERS = ("<!-- deviation-review:", "<!-- eol-watch:")


def _add_id(keys: set[tuple[str, str]], kind: str, item: dict[str, Any]) -> None:
    """Record one epic or task id."""
    keys.add((kind, str(item.get("id") or "")))


def _add_tasks(keys: set[tuple[str, str]], tasks: Any) -> None:
    """Record task ids from one list."""
    for task in tasks or []:
        _add_id(keys, "Task", task)


def _add_epics(keys: set[tuple[str, str]], epics: Any) -> None:
    """Record epic ids and the tasks nested under them."""
    for epic in epics or []:
        _add_id(keys, "Epic", epic)
        _add_tasks(keys, epic.get("tasks"))


def manifest_keys(data: dict[str, Any]) -> set[tuple[str, str]]:
    """Return every ``(Epic|Task, id)`` pair declared in the manifest."""
    keys: set[tuple[str, str]] = set()
    for milestone in data.get("milestones") or []:
        _add_epics(keys, milestone.get("epics"))
        _add_tasks(keys, milestone.get("tasks"))
    return keys


def _title_id(title: str) -> tuple[str, str] | None:
    """Return the ``(Epic|Task, id)`` that a title names, or None."""
    for kind in KINDS:
        code = _issue_code_from_title(title, kind)
        if code:
            return kind, code
    return None


def _is_reminder(repo: str, number: int) -> bool:
    """Return whether a scheduled job opened the issue and closes it itself."""
    body = str((issue_item(repo, number) or {}).get("body") or "")
    return body.startswith(REMINDER_MARKERS)


def report_orphans(repo: str, data: dict[str, Any]) -> int:
    """Print open issues missing from the manifest (GS-W10-01).

    An ``Epic:`` or ``Task:`` title with an ``[ID]`` that the manifest lacks is an orphan.
    A scheduled reminder is skipped. Any other issue without such an id is only a warning,
    because the manifest cannot own it.

    Args:
        repo (str): ``owner/name``.
        data (dict[str, Any]): The loaded manifest.

    Returns:
        int: The number of orphans.
    """
    keys = manifest_keys(data)
    count = 0
    for number, title in open_issue_titles(repo):
        named = _title_id(title)
        if named in keys:
            continue
        if named:
            print(
                f"warn: orphan open issue #{number} is not in the manifest: {title}",
                file=sys.stderr,
            )
            count += 1
        elif not _is_reminder(repo, number):
            print(f"warn: open issue #{number} has no Epic or Task [ID]: {title}", file=sys.stderr)
    return count
