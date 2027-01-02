# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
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
    "milestone_titles",
    "graphql_issue",
    "set_issue_state",
    "set_milestone",
]


def _milestones(repo: str) -> dict[str, dict[str, object]]:
    """Return every milestone, open or closed, by title.

    ``state=all`` is required: GitHub defaults to open milestones, and a closed
    finished phase would otherwise make the repo unsyncable.
    """
    milestones = gh_json(["api", f"repos/{repo}/milestones?state=all&per_page=100", "--paginate"])
    return {str(item.get("title")): item for item in milestones or []}


def _milestone(repo: str, title: str) -> dict[str, object]:
    """Return one milestone, or fail when the repository has none with ``title``."""
    found = _milestones(repo).get(title)
    if found is None:
        raise RuntimeError(f"milestone {title!r} not found on {repo}")
    return found


def milestone_titles(repo: str) -> set[str]:
    """Return the title of every milestone, open or closed."""
    return set(_milestones(repo))


def set_milestone(repo: str, number: int, title: str) -> None:
    """Put an issue in a milestone, open or closed.

    ``gh issue edit --milestone`` and ``gh issue create --milestone`` find a title among
    the open milestones only, so an issue of a closed phase could not be written. The
    REST call takes the milestone number, which a closed milestone keeps.
    """
    _patch_milestone(repo, number, _milestone(repo, title))


def _patch_milestone(repo: str, number: int, milestone: dict[str, object]) -> None:
    """Set the milestone of an issue by the milestone's number."""
    url = f"repos/{repo}/issues/{number}"
    run(
        ["gh", "api", url, "-X", "PATCH", "-F", f"milestone={milestone.get('number')}"], retry=False
    )
    time.sleep(WRITE_DELAY_SECONDS)


def _milestone_timing(repo: str, title: str | None) -> tuple[list[str], dict[str, object] | None]:
    """Return the create arguments for an open milestone, or a closed one to set after."""
    if not title:
        return [], None
    target = _milestone(repo, title)
    if target.get("state", "open") == "open":
        return ["--milestone", title], None
    return [], target


def create_issue(
    repo: str,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
) -> int:
    """Create a GitHub issue and return its number.

    The milestone is read first, so a missing one fails before the issue exists. An open
    milestone goes into the create call; a closed one, which ``--milestone`` cannot find,
    is set by number after it.
    """
    early, late = _milestone_timing(repo, milestone)
    cmd = ["gh", "issue", "create", "--repo", repo, "--title", title, "--body", body]
    for label in labels:
        cmd.extend(["--label", label])
    cmd.extend(early)
    out = run(cmd, retry=False)
    match = re.search(r"/issues/(\d+)", out)
    if not match:
        raise RuntimeError(f"Could not parse issue number from: {out}")
    time.sleep(WRITE_DELAY_SECONDS)
    number = int(match.group(1))
    if late is not None:
        _patch_milestone(repo, number, late)
    return number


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


def _load_state(repo: str, number: int) -> str:
    """Read the GitHub ``state`` of one issue."""
    issue = gh_json(["api", f"repos/{repo}/issues/{number}"])
    if not issue:
        raise RuntimeError(f"could not load {repo}#{number}")
    return str(issue.get("state") or "")


def set_issue_state(
    repo: str,
    number: int,
    status: str,
    resolution: str | None = None,
    state: str | None = None,
) -> str:
    """Apply manifest status. Return closed, rejected, reopened, or unchanged.

    ``state`` is the issue state already known from the index. Without it the
    issue is read first (GS-IMP-01).
    """
    if state is None:
        state = _load_state(repo, number)
    if status == "rejected":
        return _close_rejected(repo, number, state, resolution or "")
    if status == "done":
        return _close_done(repo, number, state)
    return _reopen_if_closed(repo, number, state)
