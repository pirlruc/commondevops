# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Create or update one GitHub issue from a manifest entry."""

from __future__ import annotations

import sys
import time

from issues_sync.checkboxes import preserve_checks
from issues_sync.dropped import dropped_lines
from issues_sync.edit import edit_issue_cmd
from issues_sync.github import create_issue, issue_body, set_milestone
from issues_sync.index import find_issue_by_code, issue_item
from issues_sync.process import WRITE_DELAY_SECONDS, run
from issues_sync.stale import differences


def update_issue(
    repo: str,
    number: int,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
) -> None:
    """Refresh title, body and managed labels, and the milestone when one is given."""
    run(edit_issue_cmd(repo, number, title, body, labels), retry=False)
    time.sleep(WRITE_DELAY_SECONDS)
    if milestone:
        set_milestone(repo, number, milestone)


def _refuse(kind: str, number: int, title: str, lost: list[str], stats: dict[str, int]) -> None:
    """Report an update that would drop text, and count it (GS-TASKTEXT-001)."""
    shown = "".join(f"\n  {line}" for line in lost[:5])
    more = f"\n  and {len(lost) - 5} more" if len(lost) > 5 else ""
    print(
        f"error: not updating {kind.lower()} #{number}: {title}; the update would drop "
        f"{len(lost)} line(s) that only GitHub holds. Move the text into the manifest "
        f"(a task takes description), then run again:{shown}{more}",
        file=sys.stderr,
    )
    stats["refused"] = stats.get("refused", 0) + 1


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
    changed = differences(issue_item(repo, number), title, body, labels, milestone)
    if not changed:
        print(f"unchanged {kind.lower()} #{number}: {title}")
    elif update:
        # An unchanged milestone is not written again.
        target = milestone if "milestone" in changed else None
        _refresh_existing(repo, number, kind, title, body, labels, target, dry_run, stats)
    else:
        # GS-SYNCSTALE-001: a change that only --update writes is named, not hidden.
        print(f"stale {kind.lower()} #{number}: {title} ({', '.join(changed)}); run with --update")
        stats["stale"] += 1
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
    """Update an existing issue when ``--update`` is set, unless that would lose text."""
    if dry_run:
        current = str((issue_item(repo, number) or {}).get("body") or "")
    else:
        current = issue_body(repo, number)
    lost = dropped_lines(current, body)
    if lost:
        _refuse(kind, number, title, lost, stats)
        return
    if not dry_run:
        written = preserve_checks(body, current)
        update_issue(repo, number, title, written, labels, milestone)
        print(f"updated {kind.lower()} #{number}: {title}")
    else:
        print(f"[dry-run] update {kind.lower()} #{number}: {title}")
    stats["updated"] += 1
