# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Load docs/guardrail-deviations.yml and require an authorizing epic."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from issues_sync.errors import ManifestError


def _take_deviation(
    entry: Any,
    by_epic: dict[str, list[dict[str, Any]]],
    missing: list[str],
) -> None:
    """Group one deviation, or record that it has no authorizing epic."""
    if not isinstance(entry, dict):
        return
    epic_id = entry.get("epic")
    if not epic_id:
        missing.append(str(entry.get("id") or "<no id>"))
        return
    by_epic.setdefault(str(epic_id), []).append(entry)


def _require_epics(missing: list[str]) -> None:
    """Fail when any deviation omitted ``epic:``."""
    if not missing:
        return
    joined = ", ".join(missing)
    raise ManifestError(f"guardrail deviation missing epic: {joined}")


def load_deviations(path: Path) -> dict[str, list[dict[str, Any]]]:
    """Group deviation entries by the epic id that authorizes them."""
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    by_epic: dict[str, list[dict[str, Any]]] = {}
    missing: list[str] = []
    for entry in data.get("deviations") or []:
        _take_deviation(entry, by_epic, missing)
    _require_epics(missing)
    return by_epic
