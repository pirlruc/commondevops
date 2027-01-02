# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Manifest status values that issues-sync acts on."""

from __future__ import annotations

from typing import Any

# `todo` is an older alias of `open`.
ALLOWED_STATUSES = frozenset({"open", "done", "rejected", "deferred", "todo"})


def _check_item(item: dict[str, Any], kind: str, errors: list[str]) -> None:
    """Record an unknown status or a rejected entry with no resolution."""
    code = str(item.get("id") or "?")
    status = str(item.get("status") or "open")
    if status not in ALLOWED_STATUSES:
        errors.append(f"{kind} {code} has unknown status: {status}")
    if status == "rejected" and not str(item.get("resolution") or "").strip():
        errors.append(f"{kind} {code} status rejected requires resolution")


def _string_list(items: Any, kind: str, code: str, field: str, errors: list[str]) -> None:
    """Record entries that are not a non-empty string.

    A YAML flow mapping (`{rg: ...}`) used to render as a dict and become a
    broken checklist line. Reject that here.
    """
    for index, item in enumerate(items or []):
        if isinstance(item, str) and item.strip():
            continue
        errors.append(f"{kind} {code} {field}[{index}] must be a non-empty string")


def _check_tasks(tasks: Any, errors: list[str]) -> None:
    """Validate every task in one list."""
    for task in tasks or []:
        _check_item(task, "task", errors)
        code = str(task.get("id") or "?")
        _string_list(task.get("verification"), "task", code, "verification", errors)


def _check_epics(epics: Any, errors: list[str]) -> None:
    """Validate every epic and the tasks nested under it."""
    for epic in epics or []:
        _check_item(epic, "epic", errors)
        code = str(epic.get("id") or "?")
        _string_list(epic.get("acceptance_criteria"), "epic", code, "acceptance_criteria", errors)
        _check_tasks(epic.get("tasks"), errors)


def status_errors(data: dict[str, Any]) -> list[str]:
    """Return status problems in the manifest. Empty means the statuses are valid."""
    errors: list[str] = []
    for milestone in data.get("milestones") or []:
        _check_epics(milestone.get("epics"), errors)
        _check_tasks(milestone.get("tasks"), errors)
    return errors
