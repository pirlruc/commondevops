# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Issue body formatters for issues-sync."""

from __future__ import annotations

from typing import Any

from issues_sync.deviations import format_guardrails_section


def _overview_lines(overview: dict[str, Any], description: Any) -> list[str]:
    """Render Overview, plus extra description text when present."""
    lines = [
        "## Overview",
        "",
        f"**Problem:** {overview.get('problem', '')}",
        "",
        f"**Goal:** {overview.get('goal', '')}",
        "",
    ]
    if description:
        lines.extend([str(description), ""])
    return lines


def _body_section(heading: str, value: Any) -> list[str]:
    """Render an optional heading plus prose or a bullet list."""
    if not value:
        return []
    lines = ["", f"## {heading}", ""]
    if isinstance(value, list):
        for item in value:
            lines.append(f"- {item}")
        return lines
    lines.append(str(value))
    return lines


def _architecture_lines(arch: dict[str, Any], source: str) -> list[str]:
    """Render Architecture & Context."""
    modules = arch.get("modules") or []
    return [
        "## Architecture & Context",
        "",
        f"- **Target architecture:** {arch.get('target', '')}",
        f"- **Modules impacted:** {', '.join(modules)}",
        f"- **source_adr:** {source}",
        "",
    ]


def _criteria_lines(criteria: list[Any]) -> list[str]:
    """Render Epic Acceptance Criteria."""
    lines = ["## Epic Acceptance Criteria", ""]
    for criterion in criteria:
        lines.append(f"- [ ] {criterion}")
    return lines


def format_epic_body(epic: dict[str, Any], deviations: list[dict[str, Any]] | None = None) -> str:
    """Render an Epic issue body from the manifest entry."""
    lines = _overview_lines(epic.get("overview") or {}, epic.get("description"))
    lines.extend(_body_section("Decision (Y-statement)", epic.get("decision")))
    lines.extend(_body_section("Out of Scope", epic.get("out_of_scope")))
    lines.extend(_architecture_lines(epic.get("architecture") or {}, epic.get("source_adr", "")))
    lines.extend(_criteria_lines(epic.get("acceptance_criteria") or []))
    lines.extend(format_guardrails_section(epic, deviations))
    lines.append("")
    return "\n".join(lines)


def format_task_body(task: dict[str, Any]) -> str:
    """Render a Task issue body from the manifest entry."""
    instr = task.get("instructions") or {}
    files = instr.get("files") or []
    ver = task.get("verification") or []
    description = task.get("description")
    lines = ["## Description", "", str(description).rstrip(), ""] if description else []
    lines.extend(["## Instructions", "", "**Files:**", ""])
    for path in files:
        lines.append(f"- `{path}`")
    lines.extend(["", "## Verification", ""])
    for item in ver:
        lines.append(f"- [ ] {item}")
    lines.extend(format_guardrails_section(task))
    lines.append("")
    return "\n".join(lines)
