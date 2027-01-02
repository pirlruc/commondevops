# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Create, update, and link GitHub issues from a manifest."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from issues_sync.format import format_epic_body, format_task_body
from issues_sync.graphql import add_sub_issue, current_parent
from issues_sync.index import find_issue_by_code, forget_issue_index
from issues_sync.labels import EPIC_LABELS, TASK_LABELS
from issues_sync.manifest import (
    default_deviations_path,
    ensure_labels,
    ensure_milestones,
    load_deviations,
    load_manifest,
)
from issues_sync.orphans import manifest_keys, report_orphans
from issues_sync.status_apply import apply_status
from issues_sync.upsert import upsert_issue


def empty_stats() -> dict[str, int]:
    """Return a zeroed stats dict."""
    return {
        "epics_created": 0,
        "tasks_created": 0,
        "updated": 0,
        "stale": 0,
        "linked": 0,
        "closed": 0,
        "rejected": 0,
        "reopened": 0,
    }


def _apply_item_status(
    repo: str,
    number: int,
    item: dict[str, Any],
    dry_run: bool,
    stats: dict[str, int],
) -> None:
    """Close, reject, or reopen one manifest entry."""
    status = str(item.get("status") or "open")
    if status == "todo":
        status = "open"
    apply_status(
        repo,
        number,
        status,
        item.get("resolution"),
        dry_run,
        stats,
    )


def _preview_link(
    repo: str,
    epic_num: int,
    task_num: int,
    epic_id: str,
    task_id: str,
    stats: dict[str, int],
) -> None:
    """Print a dry-run link preview unless the link already exists.

    An existing task's parent is read, so a link that is already in place is
    neither printed nor counted, and a task under another epic is named.
    """
    exists = epic_num > 0 and task_num > 0
    current = current_parent(repo, task_num) if exists else None
    if current == epic_num:
        return
    task_ref = f"#{task_num}" if task_num > 0 else task_id
    epic_ref = f"#{epic_num}" if epic_num > 0 else epic_id
    if current is not None:
        print(
            f"[dry-run] task {task_ref} already has parent #{current}; "
            f"the sync stops instead of moving it to epic {epic_ref}"
        )
        return
    print(f"[dry-run] link task {task_ref} -> epic {epic_ref}")
    stats["linked"] += 1


def _link_task(
    repo: str,
    epic_num: int,
    task_num: int,
    epic_id: str,
    task_id: str,
    dry_run: bool,
    stats: dict[str, int],
) -> None:
    """Link a task to its parent epic, or print a dry-run preview."""
    if dry_run:
        _preview_link(repo, epic_num, task_num, epic_id, task_id, stats)
        return
    if epic_num > 0 and task_num > 0 and add_sub_issue(repo, epic_num, task_num):
        stats["linked"] += 1
        print(f"linked task #{task_num} -> epic #{epic_num}")


def sync_task(
    repo: str,
    task: dict[str, Any],
    epic_num: int,
    ms_name: str | None,
    dry_run: bool,
    update: bool,
    stats: dict[str, int],
    epic_id: str | None = None,
) -> None:
    """Upsert one task, optionally link it to an epic, and apply status."""
    tid = str(task["id"])
    task_title = f"Task: [{tid}] {task['title']}"
    refused = stats.get("refused", 0)
    task_num = upsert_issue(
        repo,
        "Task",
        tid,
        task_title,
        format_task_body(task),
        TASK_LABELS,
        ms_name,
        dry_run,
        update,
        stats,
    )
    if stats.get("refused", 0) > refused:
        return
    if epic_id is not None:
        _link_task(repo, epic_num, task_num, epic_id, tid, dry_run, stats)
    _apply_item_status(repo, task_num, task, dry_run, stats)


def sync_epic(
    repo: str,
    epic: dict[str, Any],
    ms_name: str | None,
    deviations_by_epic: dict[str, list[dict[str, Any]]],
    dry_run: bool,
    update: bool,
    stats: dict[str, int],
) -> None:
    """Upsert one epic, its tasks, links, and status."""
    eid = str(epic["id"])
    epic_title = f"Epic: [{eid}] {epic['title']}"
    refused = stats.get("refused", 0)
    epic_num = upsert_issue(
        repo,
        "Epic",
        eid,
        epic_title,
        format_epic_body(epic, deviations_by_epic.get(eid)),
        EPIC_LABELS,
        ms_name,
        dry_run,
        update,
        stats,
    )
    epic_refused = stats.get("refused", 0) > refused
    for task in epic.get("tasks") or []:
        sync_task(repo, task, epic_num, ms_name, dry_run, update, stats, epic_id=eid)
    if not epic_refused:
        _apply_item_status(repo, epic_num, epic, dry_run, stats)


def _sync_milestone(
    repo: str,
    milestone: dict[str, Any],
    deviations_by_epic: dict[str, list[dict[str, Any]]],
    dry_run: bool,
    update: bool,
    stats: dict[str, int],
) -> None:
    """Sync epics and standalone tasks for one milestone."""
    ms_name = milestone.get("name")
    for epic in milestone.get("epics") or []:
        sync_epic(repo, epic, ms_name, deviations_by_epic, dry_run, update, stats)
    for task in milestone.get("tasks") or []:
        sync_task(repo, task, 0, ms_name, dry_run, update, stats)


def sync_repo(
    repo: str,
    yaml_path: Path,
    dry_run: bool = False,
    update: bool = False,
    deviations_path: Path | None = None,
    guardrails_root: Path | None = None,
) -> dict[str, int]:
    """Sync one manifest to GitHub and return counters."""
    # A second run in one process must not read the index of the first (GS-BUG-08).
    forget_issue_index(repo)
    data = load_manifest(
        yaml_path, deviations_path=deviations_path, guardrails_root=guardrails_root
    )
    ensure_milestones(repo, data)
    ensure_labels(repo)
    deviations_by_epic = load_deviations(deviations_path or default_deviations_path(yaml_path))
    for kind, code in sorted(manifest_keys(data)):
        find_issue_by_code(repo, code, kind)
    report_orphans(repo, data)
    stats = empty_stats()
    for milestone in data.get("milestones") or []:
        _sync_milestone(repo, milestone, deviations_by_epic, dry_run, update, stats)
    return stats
