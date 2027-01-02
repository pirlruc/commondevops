# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Reject keys docs/issues-schema.md does not list.

A nested ``milestones:`` under a milestone is an unknown key. issues-sync used
to ignore it, so a milestone indented into another one never reached GitHub.
"""

from __future__ import annotations

from typing import Any

_ROOT = frozenset({"repo", "milestones"})
_MILESTONE = frozenset({"name", "status", "epics", "tasks"})
_EPIC = frozenset(
    {
        "id",
        "title",
        "status",
        "resolution",
        "overview",
        "decision",
        "out_of_scope",
        "description",
        "architecture",
        "acceptance_criteria",
        "guardrail_refs",
        "source_adr",
        "tasks",
    }
)
_TASK = frozenset(
    {
        "id",
        "title",
        "status",
        "resolution",
        "description",
        "instructions",
        "verification",
        "guardrail_refs",
    }
)
_OVERVIEW = frozenset({"problem", "goal"})
_ARCH = frozenset({"target", "modules"})
_INSTRUCTIONS = frozenset({"files"})


def _extra(label: str, item: dict[str, Any], allowed: frozenset[str]) -> list[str]:
    """Return one error when item has a key outside allowed."""
    names = sorted(set(item) - allowed)
    if not names:
        return []
    return [f"{label} has unknown key(s): {', '.join(names)}"]


def _task(task: Any, parent: str) -> list[str]:
    """Return errors for one task mapping."""
    if not isinstance(task, dict):
        return [f"task under {parent} is not a mapping"]
    label = f"task {task.get('id') or '?'} under {parent}"
    errors = _extra(label, task, _TASK)
    instructions = task.get("instructions")
    if isinstance(instructions, dict):
        errors.extend(_extra(f"{label} instructions", instructions, _INSTRUCTIONS))
    return errors


def _epic(epic: Any, milestone: str) -> list[str]:
    """Return errors for one epic mapping."""
    if not isinstance(epic, dict):
        return [f"epic in milestone {milestone} is not a mapping"]
    label = f"epic {epic.get('id') or '?'} in milestone {milestone}"
    errors = _extra(label, epic, _EPIC)
    overview = epic.get("overview")
    if isinstance(overview, dict):
        errors.extend(_extra(f"{label} overview", overview, _OVERVIEW))
    architecture = epic.get("architecture")
    if isinstance(architecture, dict):
        errors.extend(_extra(f"{label} architecture", architecture, _ARCH))
    for task in epic.get("tasks") or []:
        errors.extend(_task(task, label))
    return errors


def _milestone(milestone: Any) -> list[str]:
    """Return errors for one milestone, including a nested milestones key."""
    if not isinstance(milestone, dict):
        return ["milestone is not a mapping"]
    name = str(milestone.get("name") or "?")
    errors = _extra(f"milestone {name}", milestone, _MILESTONE)
    for epic in milestone.get("epics") or []:
        errors.extend(_epic(epic, name))
    for task in milestone.get("tasks") or []:
        errors.extend(_task(task, f"milestone {name}"))
    return errors


def shape_errors(data: dict[str, Any]) -> list[str]:
    """Return schema-shape errors. Empty means the keys are known."""
    errors = _extra("manifest", data, _ROOT)
    for milestone in data.get("milestones") or []:
        errors.extend(_milestone(milestone))
    return errors


def _expect_unknown(data: dict[str, Any]) -> None:
    """Exit when a nested milestones key is accepted."""
    errors = shape_errors(data)
    if not any("unknown key" in item for item in errors):
        raise SystemExit(f"nested milestone was not rejected: {errors}")


def _self_test() -> None:
    """A nested milestones key fails. A normal milestone passes."""
    _expect_unknown({"milestones": [{"name": "A", "milestones": []}]})
    good = {
        "milestones": [
            {
                "name": "A",
                "epics": [
                    {
                        "id": "A-001",
                        "title": "One",
                        "overview": {"problem": "p", "goal": "g"},
                        "tasks": [{"id": "A-001-T1", "title": "Do"}],
                    }
                ],
            }
        ]
    }
    errors = shape_errors(good)
    if errors:
        raise SystemExit(f"valid milestone was rejected: {errors}")
    print("issues-sync shape self-test ok")


if __name__ == "__main__":
    _self_test()
