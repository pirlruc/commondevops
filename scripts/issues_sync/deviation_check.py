# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Fail-closed checks that deviation ids exist in the pinned pack."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from issues_sync.deviation_epics import check_epic_exists
from issues_sync.deviation_review import check_review_dates, load_deviation_entries
from issues_sync.deviation_schema import (
    _load_jsonschema,
    _normalize_dates,
    check_deviation_schema,
)
from issues_sync.pack_ids import collect_pack_ids, unknown_ids

__all__ = [
    "_load_jsonschema",
    "_normalize_dates",
    "_uninitialized_gitlink",
    "check_deviation_schema",
    "check_epic_exists",
    "check_review_dates",
    "default_guardrails_root",
    "deviation_id_errors",
    "deviation_id_list",
]


def default_guardrails_root(yaml_path: Path) -> Path:
    """Return the pinned pack next to the manifest (``docs/guardrails``)."""
    return yaml_path.parent / "guardrails"


def deviation_id_list(path: Path) -> list[str]:
    """Return deviation ids; empty string means an entry omitted ``id``."""
    return [str(entry.get("id") or "") for entry in load_deviation_entries(path)]


def _existing_ancestor(path: Path) -> Path:
    """Nearest directory at or above ``path`` that exists."""
    current = path.resolve()
    while not current.is_dir() and current != current.parent:
        current = current.parent
    return current


def _uninitialized_gitlink(guardrails_root: Path) -> bool:
    """True when the pack path is a gitlink the checkout has not populated."""
    base = _existing_ancestor(guardrails_root)
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=base,
        capture_output=True,
        text=True,
        check=False,
    )
    if top.returncode != 0:
        return False
    root = Path(top.stdout.strip())
    try:
        rel = guardrails_root.resolve().relative_to(root)
    except ValueError:
        return False
    completed = subprocess.run(
        ["git", "ls-tree", "HEAD", rel.as_posix()],
        cwd=root,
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
                f"note: {guardrails_root} is not checked out, so deviation ids "
                "were not compared to the pack",
                file=sys.stderr,
            )
            return []
        return [str(exc)]
    missing = unknown_ids(wanted, pack)
    if not missing:
        return []
    joined = ", ".join(missing)
    return [f"deviation id(s) not in pinned pack {guardrails_root}: {joined}"]
