# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Close, reject, or reopen a GitHub issue from its manifest status."""

from __future__ import annotations

from issues_sync.github import set_issue_state
from issues_sync.index import get_issue_state
from issues_sync.resolution import resolution_comment_listed

_STATS = {"close": "closed", "close-rejected": "rejected", "reopen": "reopened"}


def _intended_action(state: str | None, status: str) -> str | None:
    """Return close, close-rejected, or reopen when a transition is intended."""
    if status == "rejected":
        return None if state == "closed" else "close-rejected"
    if status == "done":
        return None if state == "closed" else "close"
    if state != "open":
        return "reopen"
    return None


def _count(action: str, stats: dict[str, int]) -> None:
    """Increment the stats key for one status action."""
    stats[_STATS[action]] += 1


def _preview_new(status: str, stats: dict[str, int]) -> None:
    """Preview the close that follows creating a done or rejected issue."""
    if status == "done":
        print("[dry-run] close (new)")
        stats["closed"] += 1
    elif status == "rejected":
        print("[dry-run] close --reason 'not planned' (new)")
        stats["rejected"] += 1


def _preview_existing(
    repo: str,
    number: int,
    status: str,
    resolution: str | None,
    stats: dict[str, int],
) -> None:
    """Print a dry-run close or reopen line for an issue that already exists."""
    action = _intended_action(get_issue_state(repo, number), status)
    if action == "close-rejected":
        print(f"[dry-run] close --reason 'not planned' #{number}")
        _count(action, stats)
    elif action is not None:
        print(f"[dry-run] {action} #{number}")
        _count(action, stats)
    _preview_resolution(repo, number, status, resolution)


def _preview_resolution(repo: str, number: int, status: str, resolution: str | None) -> None:
    """Print a dry-run line when the resolution comment is not on the issue yet."""
    if status != "rejected" or not resolution:
        return
    if resolution_comment_listed(repo, number):
        return
    print(f"[dry-run] comment resolution #{number}")


def apply_status(
    repo: str,
    number: int,
    status: str,
    resolution: str | None,
    dry_run: bool,
    stats: dict[str, int],
) -> None:
    """Close, reject, or reopen based on manifest status; count real transitions."""
    if number <= 0:
        if dry_run:
            _preview_new(status, stats)
        return
    if dry_run:
        _preview_existing(repo, number, status, resolution, stats)
        return
    state = get_issue_state(repo, number)
    if state is not None and _intended_action(state, status) is None and not resolution:
        return
    result = set_issue_state(repo, number, status, resolution, state)
    if result in {"closed", "reopened", "rejected"}:
        stats[result] += 1
