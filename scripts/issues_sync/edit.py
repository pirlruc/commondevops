# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Build ``gh issue edit`` argv for title, body, and labels.

The milestone is set by ``github.set_milestone``: ``--milestone`` finds open milestones only.
"""

from __future__ import annotations

from issues_sync.github import current_label_names
from issues_sync.labels import MANAGED_LABELS


def edit_issue_cmd(
    repo: str,
    number: int,
    title: str,
    body: str,
    labels: list[str],
) -> list[str]:
    """Return the ``gh issue edit`` command for one update."""
    cmd = [
        "gh",
        "issue",
        "edit",
        str(number),
        "--repo",
        repo,
        "--title",
        title,
        "--body",
        body,
    ]
    current = current_label_names(repo, number)
    desired = set(labels)
    for label in sorted(desired - current):
        cmd.extend(["--add-label", label])
    for label in sorted((current & MANAGED_LABELS) - desired):
        cmd.extend(["--remove-label", label])
    return cmd
