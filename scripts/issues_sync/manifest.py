"""Manifest loading for issues-sync."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from issues_sync.deviation_check import default_guardrails_root, deviation_id_errors
from issues_sync.deviation_load import load_deviations
from issues_sync.errors import ManifestError
from issues_sync.github import get_milestone_number
from issues_sync.ids import DuplicateIdError, collect_manifest_ids
from issues_sync.labels import MANAGED_LABELS
from issues_sync.process import gh_json
from issues_sync.status_check import status_errors

__all__ = [
    "DuplicateIdError",
    "ManifestError",
    "default_deviations_path",
    "ensure_labels",
    "ensure_milestones",
    "load_deviations",
    "load_manifest",
    "validate_deviation_ids",
]


def ensure_labels(repo: str, names: set[str] | None = None) -> None:
    """Fail if any managed label is missing on GitHub."""
    wanted = names if names is not None else MANAGED_LABELS
    labels = gh_json(["api", f"repos/{repo}/labels?per_page=100", "--paginate"])
    existing = {str(item.get("name")) for item in labels or []}
    missing = sorted(wanted - existing)
    if missing:
        joined = ", ".join(missing)
        raise ManifestError(
            f"label(s) not found on {repo}: {joined}. Run setup-issue-scaffold.sh first."
        )


def ensure_milestones(repo: str, data: dict[str, Any]) -> None:
    """Fail if any manifest milestone is missing on GitHub."""
    names: list[str] = []
    for milestone in data.get("milestones") or []:
        name = milestone.get("name")
        if not name:
            raise ManifestError("milestone missing name")
        names.append(str(name))
    missing = [name for name in names if get_milestone_number(repo, name) is None]
    if missing:
        joined = ", ".join(missing)
        raise ManifestError(
            f"milestone(s) not found on {repo}: {joined}. Run setup-issue-scaffold.sh first."
        )


def default_deviations_path(yaml_path: Path) -> Path:
    """Return the default deviations file next to the manifest."""
    return yaml_path.parent / "guardrail-deviations.yml"


def validate_deviation_ids(deviations_path: Path, guardrails_root: Path) -> None:
    """Fail closed when a deviations.yml id is absent from the pinned pack."""
    errors = deviation_id_errors(deviations_path, guardrails_root)
    if errors:
        raise ManifestError("; ".join(errors))


def load_manifest(
    yaml_path: Path,
    *,
    deviations_path: Path | None = None,
    guardrails_root: Path | None = None,
) -> dict[str, Any]:
    """Parse the YAML manifest and check ids, including deviation ids."""
    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    collect_manifest_ids(data)
    errors = status_errors(data)
    if errors:
        raise ManifestError("; ".join(errors))
    load_deviations(deviations_path or default_deviations_path(yaml_path))
    validate_deviation_ids(
        deviations_path or default_deviations_path(yaml_path),
        guardrails_root or default_guardrails_root(yaml_path),
    )
    return data
