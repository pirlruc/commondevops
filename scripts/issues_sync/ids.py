# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Duplicate and missing-id checks for an issues manifest."""

from __future__ import annotations

from typing import Any

from issues_sync.shape import shape_errors


class DuplicateIdError(ValueError):
    """Raised when docs/issues.yml repeats an epic or task id."""


def _note_id(
    seen: set[str],
    other: set[str],
    code: str,
    kind: str,
    other_kind: str,
    dups: list[str],
) -> None:
    """Record duplicate and cross-kind collisions for one id."""
    if code in seen:
        dups.append(f"duplicate {kind} id: {code}")
    if code in other:
        dups.append(f"{kind} id collides with {other_kind} id: {code}")
    seen.add(code)


def _check_task(
    task: dict[str, Any],
    parent: str,
    seen_epics: set[str],
    seen_tasks: set[str],
    dups: list[str],
) -> None:
    """Validate one task id and title."""
    tid = str(task.get("id") or "")
    if not tid:
        dups.append(f"task missing id under {parent}")
        return
    _note_id(seen_tasks, seen_epics, tid, "task", "epic", dups)
    if not task.get("title"):
        dups.append(f"task {tid} missing title")


def _check_epic(
    epic: dict[str, Any],
    ms_name: str,
    seen_epics: set[str],
    seen_tasks: set[str],
    dups: list[str],
) -> None:
    """Validate one epic id, title, and nested tasks."""
    eid = str(epic.get("id") or "")
    if not eid:
        dups.append(f"epic missing id in milestone {ms_name}")
        return
    _note_id(seen_epics, seen_tasks, eid, "epic", "task", dups)
    if not epic.get("title"):
        dups.append(f"epic {eid} missing title")
    for task in epic.get("tasks") or []:
        _check_task(task, f"epic {eid}", seen_epics, seen_tasks, dups)


def _check_milestone(
    milestone: dict[str, Any],
    seen_epics: set[str],
    seen_tasks: set[str],
    dups: list[str],
) -> None:
    """Validate epics and standalone tasks in one milestone."""
    ms_name = str(milestone.get("name") or "?")
    for epic in milestone.get("epics") or []:
        _check_epic(epic, ms_name, seen_epics, seen_tasks, dups)
    for task in milestone.get("tasks") or []:
        _check_task(task, f"milestone {ms_name}", seen_epics, seen_tasks, dups)


def collect_manifest_ids(data: dict[str, Any]) -> None:
    """Fail closed if any epic or task id is repeated or required fields are missing."""
    seen_epics: set[str] = set()
    seen_tasks: set[str] = set()
    dups: list[str] = shape_errors(data)
    if dups:
        # The id checks below read each entry as a mapping.
        raise DuplicateIdError("; ".join(dups))
    for milestone in data.get("milestones") or []:
        _check_milestone(milestone, seen_epics, seen_tasks, dups)
    if dups:
        raise DuplicateIdError("; ".join(dups))
