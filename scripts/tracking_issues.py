"""Keep the open issues of a scheduled job equal to what the job found.

Each issue starts with a marker, so a second run updates it and opens no duplicate.
An issue whose reason is gone is closed with a comment.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from typing import Any

AUTHOR = "github-actions[bot]"


@dataclass(frozen=True)
class Reminder:
    """One issue that has to be open. The first line of its body is the marker."""

    title: str
    body: str
    marker: str


def gh(*args: str, payload: dict[str, str] | None = None) -> Any:
    """Call ``gh api`` and return the parsed answer."""
    command = ["gh", "api", *args, *(["--input", "-"] if payload else [])]
    done = subprocess.run(
        command, input=json.dumps(payload) if payload else None, capture_output=True, text=True, check=True, timeout=60
    )
    return json.loads(done.stdout)


def creators() -> list[str]:
    """Return the authors whose issues the job manages.

    The job token has no user, so its issues are the ones of ``AUTHOR``. A run
    with a personal token also manages the issues of that person.
    """
    try:
        login = str(gh("user")["login"])
    except subprocess.CalledProcessError:
        return [AUTHOR]
    return list(dict.fromkeys((login, AUTHOR)))


def open_reminders(repository: str, head: str) -> dict[str, dict[str, Any]]:
    """Return the open issues of one job by marker. Other authors do not count.

    Of two issues with one marker, the one of the job token wins.

    Args:
        repository: ``owner/name``.
        head: Text that every marker of the job starts with.
    """
    base = f"repos/{repository}/issues?state=open&per_page=100"
    found: dict[str, dict[str, Any]] = {}
    for creator in creators():
        pages = gh("--paginate", "--slurp", f"{base}&creator={creator}")
        issues = (issue for page in pages for issue in page if "pull_request" not in issue)
        found |= {body.splitlines()[0]: issue for issue in issues if (body := issue["body"] or "").startswith(head)}
    return found


def write(repository: str, item: Reminder, issue: dict[str, Any] | None) -> None:
    """Create the issue of a reminder, or update the one that exists."""
    base = f"repos/{repository}/issues"
    target = (f"{base}/{issue['number']}", "--method", "PATCH") if issue else (base,)
    gh(*target, payload={"title": item.title, "body": item.body})


def close(repository: str, issue: dict[str, Any], why: str) -> None:
    """Close an issue and say why."""
    target = f"repos/{repository}/issues/{issue['number']}"
    gh(f"{target}/comments", payload={"body": why})
    gh(target, "--method", "PATCH", payload={"state": "closed"})


def sync(repository: str, wanted: list[Reminder], head: str, why: str, dry_run: bool) -> None:
    """Create, update, and close issues so that they match the reminders.

    Args:
        repository: ``owner/name``.
        wanted: Reminders that have to be open.
        head: Text that every marker of the job starts with.
        why: Comment on an issue that closes.
        dry_run: Print the changes only.
    """
    known = open_reminders(repository, head)
    for item in wanted:
        issue = known.pop(item.marker, None)
        if issue and (issue["title"], issue["body"]) == (item.title, item.body):
            continue
        print(f"{'update' if issue else 'create'}: {item.title}")
        if not dry_run:
            write(repository, item, issue)
    for issue in known.values():
        print(f"close: {issue['title']}")
        if not dry_run:
            close(repository, issue, why)
