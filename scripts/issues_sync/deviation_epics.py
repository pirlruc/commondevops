# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Epic-existence checks for docs/guardrail-deviations.yml (S6).

Every deviation entry references an authorizing Epic ID (`epic:`). If that
Epic is absent from `docs/issues.yml`, `issues-sync.py` previously skipped
rendering the deviation silently. This module fails closed instead.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def manifest_epic_ids(data: Mapping[str, Any]) -> set[str]:
    """Collect every epic id declared across milestones in ``docs/issues.yml``.

    Ignores malformed milestone or epic nodes so schema validation remains
    separate from epic-set extraction.
    """
    ids: set[str] = set()
    for milestone in data.get("milestones") or []:
        if not isinstance(milestone, dict):
            continue
        for epic in milestone.get("epics") or []:
            if isinstance(epic, dict) and epic.get("id"):
                ids.add(str(epic["id"]))
    return ids


def check_epic_exists(
    deviations_by_epic: Mapping[str, object],
    epic_ids: set[str],
) -> list[str]:
    """Fail when a deviation cites an epic id absent from the manifest.

    Returns sorted human-readable error strings for every missing epic id.
    """
    return [
        f"deviation epic {epic_id} not found in manifest"
        for epic_id in sorted(deviations_by_epic)
        if epic_id not in epic_ids
    ]
