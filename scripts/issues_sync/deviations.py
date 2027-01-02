# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Render guardrail references and deviation entries into issue bodies."""

from __future__ import annotations

from typing import Any

_DEV_FIELDS = (
    ("key", "Threshold", True),
    ("org_default", "Org default", False),
    ("repo_value", "Repo value", False),
    ("why", "Why", False),
    ("owner", "Owner", False),
    ("approved_by", "Approved by", False),
    ("review", "Review date", False),
    ("details", "Details", True),
)


def format_deviation(dev: dict[str, Any]) -> list[str]:
    """Render one deviation entry as markdown bullet lines."""
    lines = [f"- **Guardrail ID:** `{dev.get('id', '?')}`"]
    for field, label, tick in _DEV_FIELDS:
        value = dev.get(field)
        if value is None or value == "":
            continue
        rendered = f"`{value}`" if tick else value
        lines.append(f"  - {label}: {rendered}")
    return lines


def _deviation_lines(deviations: list[dict[str, Any]]) -> list[str]:
    """Render deviation bullets, or an empty list."""
    if not deviations:
        return []
    lines = ["**Deviations** (source: `docs/guardrail-deviations.yml`):", ""]
    for dev in deviations:
        lines.extend(format_deviation(dev))
    lines.append("")
    return lines


def format_guardrails_section(
    item: dict[str, Any],
    deviations: list[dict[str, Any]] | None = None,
) -> list[str]:
    """Render the Guardrails section for an epic or task body."""
    refs = item.get("guardrail_refs") or []
    deviations = deviations or []
    if not refs and not deviations:
        return []
    lines = ["", "## Guardrails", ""]
    if refs:
        lines.append("**Referenced IDs:** " + ", ".join(f"`{r}`" for r in refs))
        lines.append("")
    return lines + _deviation_lines(deviations)
