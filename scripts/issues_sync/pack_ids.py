# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Inventory Guardrail IDs from the pinned docs/guardrails pack."""

from __future__ import annotations

import re
from pathlib import Path

_ID_RE = re.compile(r"\[([A-Z]{2,}(?:-[A-Z0-9]+)+)\]")


def collect_pack_ids(guardrails_root: Path) -> set[str]:
    """Return IDs written as ``[CI-001]`` in ``**/guardrails.md`` under the pin."""
    if not guardrails_root.is_dir():
        raise FileNotFoundError(f"pinned guardrails pack not found: {guardrails_root}")
    files = sorted(path for path in guardrails_root.rglob("guardrails.md") if path.is_file())
    if not files:
        raise FileNotFoundError(f"no guardrails.md under {guardrails_root}")
    ids: set[str] = set()
    for path in files:
        ids.update(_ID_RE.findall(path.read_text(encoding="utf-8")))
    return ids


def unknown_ids(wanted: list[str], pack: set[str]) -> list[str]:
    """Return sorted unique wanted ids that are not in the pack."""
    return sorted({code for code in wanted if code not in pack})
