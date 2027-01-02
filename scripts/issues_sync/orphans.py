# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Report open GitHub issues that the manifest does not own."""

from __future__ import annotations

import sys
from typing import Any

from issues_sync.index import _issue_code_from_title, open_issue_titles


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


def _owned(title: str, keys: set[tuple[str, str]]) -> bool:
    """Return whether an open issue title matches a manifest Epic or Task id."""
    for kind in ("Epic", "Task"):
        code = _issue_code_from_title(title, kind)
        if code and (kind, code) in keys:
            return True
    return False


def report_orphans(repo: str, data: dict[str, Any]) -> int:
    """Print open issues missing from the manifest. Return how many were printed."""
    keys = manifest_keys(data)
    count = 0
    for number, title in open_issue_titles(repo):
        if _owned(title, keys):
            continue
        print(
            f"warn: orphan open issue #{number} is not in the manifest: {title}",
            file=sys.stderr,
        )
        count += 1
    return count
