# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Post a rejected-issue resolution comment once."""

from __future__ import annotations

from issues_sync.index import listed_comments
from issues_sync.process import gh_json, run

RESOLUTION_MARKER = "<!-- issues-sync:resolution -->"


def resolution_comment_exists(repo: str, number: int) -> bool:
    """Return whether this issue already carries the sync resolution marker."""
    comments = gh_json(["api", f"repos/{repo}/issues/{number}/comments?per_page=100", "--paginate"])
    return any(RESOLUTION_MARKER in str(item.get("body") or "") for item in comments or [])


def resolution_comment_listed(repo: str, number: int) -> bool:
    """Return the same for a preview, from one comment listing for the whole repository."""
    return any(RESOLUTION_MARKER in body for body in listed_comments(repo, number))


def post_resolution_once(repo: str, number: int, resolution: str) -> bool:
    """Comment ``resolution`` unless the marker is already on the issue."""
    if resolution_comment_exists(repo, number):
        return False
    body = f"{RESOLUTION_MARKER}\n\n{resolution}"
    run(
        ["gh", "issue", "comment", str(number), "--repo", repo, "--body", body],
        retry=False,
    )
    return True
