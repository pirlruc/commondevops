# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Build ``gh issue edit`` argv for title, body, labels, and milestone."""

from __future__ import annotations

from issues_sync.github import current_label_names
from issues_sync.labels import MANAGED_LABELS


def edit_issue_cmd(
    repo: str,
    number: int,
    title: str,
    body: str,
    labels: list[str],
    milestone: str | None,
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
    if milestone:
        cmd.extend(["--milestone", milestone])
    return cmd
