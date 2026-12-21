#!/usr/bin/env python3
"""DOCKER-SEC-001. Scanner ignores stay inside vuln_ignore_max_days.

A Trivy expired_at and a grype ``# Review:`` date fail when they are past
or more than the horizon ahead of today. An unscoped Trivy id (no paths)
must name a deviation inside its own entry. A plain .trivyignore has no path
scope, so each of its lines needs an exp: date and a deviation.
"""

from __future__ import annotations

import datetime as dt
import os
import re
import sys
from pathlib import Path

ENTRY_RE = re.compile(r"^\s*- id:\s*([^\s#]+)")
EXPIRED_RE = re.compile(r"(?m)^\s*expired_at:\s*['\"]?(\d{4}-\d{2}-\d{2})\b")
PLAIN_EXPIRY_RE = re.compile(r"\bexp:(\d{4}-\d{2}-\d{2})\b")
PATHS_RE = re.compile(r"(?m)^\s*paths:")
CITE_RE = re.compile(r"\bdeviation:?\s+[A-Z][A-Z0-9-]*-\d{3}\b")
REVIEW_RE = re.compile(r"(?m)^# Review: (\d{4}-\d{2}-\d{2})\s*$")


def horizon_days(thresholds: str) -> int:
    """Read vuln_ignore_max_days from a thresholds file."""
    match = re.search(r"(?m)^vuln_ignore_max_days:\s*(\d+)", thresholds)
    if match is None:
        raise ValueError("vuln_ignore_max_days is missing")
    return int(match.group(1))


def _yaml_entries(text: str) -> list[tuple[str, str]]:
    """Return ``(id, entry text)`` for each Trivy YAML ignore entry."""
    entries: list[tuple[str, str]] = []
    for raw in text.splitlines():
        started = ENTRY_RE.match(raw)
        if started:
            entries.append((started.group(1), raw))
        elif entries and raw.strip() and not raw.lstrip().startswith("#"):
            ident, block = entries[-1]
            entries[-1] = (ident, f"{block}\n{raw}")
    return entries


def _date_problem(raw: str, today: dt.date, limit: int) -> str | None:
    """Return why an expiry date is not accepted, or None."""
    expiry = dt.date.fromisoformat(raw)
    if expiry < today:
        return f"expired on {raw}"
    if (expiry - today).days > limit:
        return f"expires {raw}, past {limit} days"
    return None


def check_trivy(path: Path, text: str, today: dt.date, limit: int) -> list[str]:
    """Return horizon and scope problems for one Trivy YAML ignore file."""
    found: list[str] = []
    for ident, block in _yaml_entries(text):
        expiry = EXPIRED_RE.search(block)
        if expiry is None:
            found.append(f"{path}: {ident} has no expired_at")
            continue
        problem = _date_problem(expiry.group(1), today, limit)
        if problem:
            found.append(f"{path}: {ident} {problem}")
        if not PATHS_RE.search(block) and not CITE_RE.search(block):
            found.append(f"{path}: {ident} has no path and cites no deviation")
    return found


def check_trivy_plain(path: Path, text: str, today: dt.date, limit: int) -> list[str]:
    """Return problems for a plain .trivyignore, which has no path scope."""
    found: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        ident = line.split()[0]
        expiry = PLAIN_EXPIRY_RE.search(line)
        if expiry is None:
            found.append(f"{path}: {ident} has no exp: date")
            continue
        problem = _date_problem(expiry.group(1), today, limit)
        if problem:
            found.append(f"{path}: {ident} {problem}")
        if not CITE_RE.search(line):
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
        if path.name == ".trivyignore":
            found.extend(check_trivy_plain(path, path.read_text(encoding="utf-8"), today, limit))
        elif path.name.startswith(".trivyignore"):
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
