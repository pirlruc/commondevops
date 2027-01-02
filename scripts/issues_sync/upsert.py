# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Create or update one GitHub issue from a manifest entry."""

from __future__ import annotations

import time

from issues_sync.checkboxes import preserve_checks
from issues_sync.edit import edit_issue_cmd
from issues_sync.github import create_issue, issue_body
from issues_sync.index import find_issue_by_code
from issues_sync.process import WRITE_DELAY_SECONDS, run


def update_issue(
    repo: str,
    number: int,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
) -> None:
    """Refresh title, body, managed labels, and milestone."""
    run(edit_issue_cmd(repo, number, title, body, labels, milestone), retry=False)
    time.sleep(WRITE_DELAY_SECONDS)


def upsert_issue(
    repo: str,
    kind: str,
    code: str,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
    dry_run: bool,
    update: bool,
    stats: dict[str, int],
) -> int:
    """Create or update one issue; return its number (0 in dry-run create)."""
    number = find_issue_by_code(repo, code, kind)
    created_key = "epics_created" if kind == "Epic" else "tasks_created"
    if number is None:
        return _create_missing(
            repo, kind, title, body, labels, milestone, dry_run, stats, created_key
        )
    if update:
        _refresh_existing(repo, number, kind, title, body, labels, milestone, dry_run, stats)
        return number
    print(f"exists {kind.lower()} #{number}: {title}")
    return number


def _create_missing(
    repo: str,
    kind: str,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
    dry_run: bool,
    stats: dict[str, int],
    created_key: str,
) -> int:
    """Create a missing issue, or print a dry-run line."""
    if dry_run:
        print(f"[dry-run] create {kind.lower()}: {title}")
        stats[created_key] += 1
        return 0
    number = create_issue(repo, title, body, labels, milestone)
    print(f"created {kind.lower()} #{number}: {title}")
    stats[created_key] += 1
    return number


def _refresh_existing(
    repo: str,
    number: int,
    kind: str,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
    dry_run: bool,
    stats: dict[str, int],
) -> None:
    """Update an existing issue when ``--update`` is set."""
    written = body
    if not dry_run:
        written = preserve_checks(body, issue_body(repo, number))
        update_issue(repo, number, title, written, labels, milestone)
        print(f"updated {kind.lower()} #{number}: {title}")
    else:
        print(f"[dry-run] update {kind.lower()} #{number}: {title}")
    stats["updated"] += 1
