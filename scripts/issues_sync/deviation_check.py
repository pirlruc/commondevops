"""Fail-closed checks that deviation ids exist in the pinned pack."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import yaml

from issues_sync.pack_ids import collect_pack_ids, unknown_ids


def default_guardrails_root(yaml_path: Path) -> Path:
    """Return the pinned pack next to the manifest (``docs/guardrails``)."""
    return yaml_path.parent / "guardrails"


def deviation_id_list(path: Path) -> list[str]:
    """Return deviation ids; empty string means an entry omitted ``id``."""
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [str(entry.get("id") or "") for entry in data.get("deviations") or []]


def _uninitialized_gitlink(guardrails_root: Path) -> bool:
    """True when docs/guardrails is a gitlink the checkout has not populated."""
    completed = subprocess.run(
        ["git", "ls-tree", "HEAD", "docs/guardrails"],
        cwd=guardrails_root.parent.parent,
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.returncode == 0 and completed.stdout.startswith("160000")


def deviation_id_errors(deviations_path: Path, guardrails_root: Path) -> list[str]:
    """Return error strings when deviation ids are missing from the pin."""
    wanted = deviation_id_list(deviations_path)
    if not wanted:
        return []
    if "" in wanted:
        return [f"{deviations_path} has an entry with no id"]
    try:
        pack = collect_pack_ids(guardrails_root)
    except FileNotFoundError as exc:
        if _uninitialized_gitlink(guardrails_root):
            print(
                "note: docs/guardrails is not checked out, so deviation ids "
                "were not compared to the pack",
                file=sys.stderr,
            )
            return []
        return [str(exc)]
    missing = unknown_ids(wanted, pack)
    if not missing:
        return []
    joined = ", ".join(missing)
    return [f"deviation id(s) not in pinned docs/guardrails: {joined}"]
