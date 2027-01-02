# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Manifest loading for issues-sync."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from issues_sync.deviation_check import (
    check_deviation_schema,
    check_epic_exists,
    check_review_dates,
    default_guardrails_root,
    deviation_id_errors,
)
from issues_sync.deviation_epics import manifest_epic_ids
from issues_sync.deviation_load import load_deviations
from issues_sync.errors import ManifestError
from issues_sync.github import milestone_titles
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
    existing = milestone_titles(repo)
    missing = [name for name in names if name not in existing]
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
    """Parse the YAML manifest and check ids, including deviation checks."""
    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    collect_manifest_ids(data)
    errors = status_errors(data)
    if errors:
        raise ManifestError("; ".join(errors))
    dev_path = deviations_path or default_deviations_path(yaml_path)
    pack_root = guardrails_root or default_guardrails_root(yaml_path)
    by_epic = load_deviations(dev_path)
    validate_deviation_ids(dev_path, pack_root)
    dev_errors = (
        check_epic_exists(by_epic, manifest_epic_ids(data))
        + check_review_dates(dev_path)
        + check_deviation_schema(dev_path, pack_root)
    )
    if dev_errors:
        raise ManifestError("; ".join(dev_errors))
    return data
