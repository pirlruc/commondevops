# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""GitHub issue mutations used by issues-sync."""

from __future__ import annotations

import re
import time

from issues_sync.graphql import add_sub_issue, graphql_issue
from issues_sync.process import WRITE_DELAY_SECONDS, gh_json, run

__all__ = [
    "add_sub_issue",
    "create_issue",
    "current_label_names",
    "get_milestone_number",
    "graphql_issue",
    "set_issue_state",
]


def get_milestone_number(repo: str, title: str) -> int | None:
    """Return the GitHub milestone number for ``title``, or None.

    ``state=all`` is required: GitHub defaults to open milestones, and a closed
    finished phase would otherwise make the repo unsyncable.
    """
    milestones = gh_json(["api", f"repos/{repo}/milestones?state=all&per_page=100", "--paginate"])
    for item in milestones or []:
        if item.get("title") == title:
            return int(item["number"])
    return None


def create_issue(
    repo: str,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
) -> int:
    """Create a GitHub issue and return its number."""
    cmd = ["gh", "issue", "create", "--repo", repo, "--title", title, "--body", body]
    for label in labels:
        cmd.extend(["--label", label])
    if milestone:
        cmd.extend(["--milestone", milestone])
    out = run(cmd, retry=False)
    match = re.search(r"/issues/(\d+)", out)
    if not match:
        raise RuntimeError(f"Could not parse issue number from: {out}")
    time.sleep(WRITE_DELAY_SECONDS)
    return int(match.group(1))


def current_label_names(repo: str, number: int) -> set[str]:
    """Return the current label names on an issue."""
    issue = gh_json(["api", f"repos/{repo}/issues/{number}"])
    if not issue:
        raise RuntimeError(f"could not load labels for {repo}#{number}")
    return {str(lbl.get("name")) for lbl in issue.get("labels") or []}


def issue_body(repo: str, number: int) -> str:
    """Return the current issue body, or an empty string."""
    issue = gh_json(["api", f"repos/{repo}/issues/{number}"])
    if not issue:
        raise RuntimeError(f"could not load {repo}#{number}")
    return str(issue.get("body") or "")


def _close_done(repo: str, number: int, state: str) -> str:
    """Close an open issue as completed."""
    if state != "open":
        return "unchanged"
    run(["gh", "issue", "close", str(number), "--repo", repo], retry=False)
    return "closed"


def _close_rejected(repo: str, number: int, state: str, resolution: str) -> str:
    """Close an open issue as not planned, and record the resolution once."""
    from issues_sync.resolution import post_resolution_once

    if resolution:
        post_resolution_once(repo, number, resolution)
    if state != "open":
        return "unchanged"
    run(
        [
            "gh",
            "issue",
            "close",
            str(number),
            "--repo",
            repo,
            "--reason",
            "not planned",
        ],
        retry=False,
    )
    return "rejected"


def _reopen_if_closed(repo: str, number: int, state: str) -> str:
    """Reopen a closed issue when the manifest says open."""
    if state != "closed":
        return "unchanged"
    run(["gh", "issue", "reopen", str(number), "--repo", repo], retry=False)
    return "reopened"


def set_issue_state(repo: str, number: int, status: str, resolution: str | None = None) -> str:
    """Apply manifest status. Return closed, rejected, reopened, or unchanged."""
    issue = gh_json(["api", f"repos/{repo}/issues/{number}"])
    if not issue:
        raise RuntimeError(f"could not load {repo}#{number}")
    state = str(issue.get("state") or "")
    if status == "rejected":
        return _close_rejected(repo, number, state, resolution or "")
    if status == "done":
        return _close_done(repo, number, state)
    return _reopen_if_closed(repo, number, state)
