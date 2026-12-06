#!/usr/bin/env python3
"""DOCKER-SEC-001. Scanner ignores stay inside vuln_ignore_max_days.

A Trivy expired_at and a grype ``# Review:`` date fail when they are past
or more than the horizon ahead of today. An unscoped Trivy id (no paths)
must name a deviation in its statement.
"""

from __future__ import annotations

import datetime as dt
import os
import re
import sys
from pathlib import Path

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REVIEW_RE = re.compile(r"(?m)^# Review: (\d{4}-\d{2}-\d{2})\s*$")


def horizon_days(thresholds: str) -> int:
    """Read vuln_ignore_max_days from a thresholds file."""
    match = re.search(r"(?m)^vuln_ignore_max_days:\s*(\d+)", thresholds)
    if match is None:
        raise ValueError("vuln_ignore_max_days is missing")
    return int(match.group(1))


def _apply_yaml_line(current: dict[str, str], raw: str) -> None:
    """Record expired_at, paths, or deviation fields on ``current``."""
    stripped = raw.strip()
    if stripped.startswith("expired_at:"):
        current["expired_at"] = raw.split(":", 1)[1].strip()
    elif stripped.startswith("paths:") or (
        stripped.startswith("- ") and "paths" in current
    ):
        current["paths"] = "yes"
    elif "deviation:" in raw:
        current["deviation"] = "yes"


def _yaml_entries(text: str) -> list[dict[str, str]]:
    """Parse Trivy YAML ignore entries into flat field dictionaries."""
    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for raw in text.splitlines():
        if raw.startswith("  - id:"):
            current = {"id": raw.split(":", 1)[1].strip()}
            entries.append(current)
        elif current is not None:
            _apply_yaml_line(current, raw)
    return entries


def check_trivy(path: Path, text: str, today: dt.date, limit: int) -> list[str]:
    """Return horizon and scope problems for one Trivy ignore file."""
    found: list[str] = []
    for entry in _yaml_entries(text):
        ident = entry.get("id", path.name).split("#", 1)[0].strip()
        raw = entry.get("expired_at", "").split("#", 1)[0].strip()
        if not DATE_RE.match(raw):
            found.append(f"{path}: {ident} has no expired_at")
            continue
        expiry = dt.date.fromisoformat(raw)
        if expiry < today:
            found.append(f"{path}: {ident} expired on {raw}")
        elif (expiry - today).days > limit:
            found.append(f"{path}: {ident} expires {raw}, past {limit} days")
        if "paths" not in entry and "deviation" not in text:
            found.append(f"{path}: {ident} has no path and cites no deviation")
    return found


def check_grype(path: Path, text: str, today: dt.date, limit: int) -> list[str]:
    """Return horizon problems for a grype ignore file."""
    found: list[str] = []
    dates = REVIEW_RE.findall(text)
    if "ignore:" in text and not dates:
        found.append(f"{path}: grype ignore has no # Review: date")
    for raw in dates:
        expiry = dt.date.fromisoformat(raw)
        if expiry < today:
            found.append(f"{path}: review {raw} is past")
        elif (expiry - today).days > limit:
            found.append(f"{path}: review {raw} is past {limit} days")
    return found


def check_tree(root: Path, today: dt.date, limit: int) -> list[str]:
    """Check ignore files under root, skipping submodules."""
    found: list[str] = []
    for path in sorted(root.rglob("*")):
        if any(part in {".git", "guardrails", "scaffold"} for part in path.parts):
            continue
        if path.name.startswith(".trivyignore"):
            found.extend(check_trivy(path, path.read_text(encoding="utf-8"), today, limit))
        elif path.name == ".grype.yaml":
            found.extend(check_grype(path, path.read_text(encoding="utf-8"), today, limit))
    return found


def main(argv: list[str]) -> int:
    """Check the repository. Tests call the functions directly."""
    root = Path(argv[1] if len(argv) > 1 else ".")
    override = os.environ.get("VULN_IGNORE_MAX_DAYS", "")
    if override:
        limit = int(override)
    else:
        thresholds = (root / "docs/guardrails/docker/profile.thresholds.yml").read_text(encoding="utf-8")
        limit = horizon_days(thresholds)
    found = check_tree(root, dt.date.today(), limit)
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    print("ignore horizon ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
