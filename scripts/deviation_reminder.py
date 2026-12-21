#!/usr/bin/env python3
"""Keep one issue open for each deviation that is close to its review date.

The horizon check fails only after the date has passed, and it then stops a
change that has nothing to do with it. This reminder opens an issue some days
before, updates it on later runs, and closes it when the entry changed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

AUTHOR = "github-actions[bot]"
MARKER = "<!-- deviation-review:{} -->"
_IGNORE_FILES = ("**/.trivyignore*", "**/.grype.yaml", "**/.semgrepignore", "**/.hadolint.yaml")


@dataclass(frozen=True)
class Reminder:
    """One deviation that needs a review."""

    title: str
    body: str
    marker: str


def _date(entry: dict[str, Any]) -> dt.date:
    """Return the review date of one entry."""
    value = entry.get("review")
    if isinstance(value, dt.date):
        return value
    raise ValueError(f"{entry.get('id')} has no review date")


def ignore_lines(root: Path, ident: str) -> list[str]:
    """Return ``file:line: id`` for each scanner ignore that cites a deviation."""
    found: list[str] = []
    for path in sorted({path for pattern in _IGNORE_FILES for path in root.glob(pattern)}):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if ident in line and ("- id:" in line or path.name == ".trivyignore"):
                found.append(f"{path.relative_to(root)}:{number}: {line.split('#')[0].strip()}")
    return found


def reminder(root: Path, entry: dict[str, Any], today: dt.date) -> Reminder:
    """Return the issue for one deviation.

    Args:
        root: Repository root.
        entry: One item of ``deviations``.
        today: Current date.
    """
    ident, key, review = str(entry["id"]), str(entry.get("key", "")), _date(entry)
    days = (review - today).days
    marker = MARKER.format("/".join(filter(None, (ident, key))))
    when = f"is due in {days} days" if days >= 0 else f"is {-days} days late"
    ignores = ignore_lines(root, ident)
    lines = [
        marker,
        f"The review of `{ident}` {when}, on **{review}**.",
        "",
        f"- Key: `{key or 'none'}`",
        f"- Epic: {entry.get('epic', 'none')}",
        f"- Reason: {' '.join(str(entry.get('why', 'none')).split())}",
        "",
        "Scan again before you set a new date. Remove the entry and its ignore lines when a fix exists.",
        *(["", "Ignore lines:", "", *(f"- `{line}`" for line in ignores)] if ignores else []),
        "",
        "This issue closes when the entry in `docs/guardrail-deviations.yml` changes.",
    ]
    return Reminder(f"Review the deviation {ident} ({key or 'no key'}) by {review}", "\n".join(lines), marker)


def due(root: Path, days: int, today: dt.date) -> list[Reminder]:
    """Return a reminder for each entry whose date is at most ``days`` away."""
    parsed = yaml.safe_load((root / "docs/guardrail-deviations.yml").read_text(encoding="utf-8"))
    entries = [entry for entry in parsed["deviations"] or [] if (_date(entry) - today).days <= days]
    return [reminder(root, entry, today) for entry in entries]


def gh(*args: str, payload: dict[str, str] | None = None) -> Any:
    """Call ``gh api`` and return the parsed answer."""
    command = ["gh", "api", *args, *(["--input", "-"] if payload else [])]
    done = subprocess.run(
        command, input=json.dumps(payload) if payload else None, capture_output=True, text=True, check=True, timeout=60
    )
    return json.loads(done.stdout)


def open_reminders(repository: str) -> dict[str, dict[str, Any]]:
    """Return the open issues of this job by marker. Other authors do not count."""
    pages = gh("--paginate", "--slurp", f"repos/{repository}/issues?state=open&creator={AUTHOR}&per_page=100")
    issues = (issue for page in pages for issue in page if "pull_request" not in issue)
    head = MARKER.split("{}", maxsplit=1)[0]
    return {body.splitlines()[0]: issue for issue in issues if (body := issue["body"] or "").startswith(head)}


def write(repository: str, item: Reminder, issue: dict[str, Any] | None) -> None:
    """Create the issue of a reminder, or update the one that exists."""
    base = f"repos/{repository}/issues"
    target = (f"{base}/{issue['number']}", "--method", "PATCH") if issue else (base,)
    gh(*target, payload={"title": item.title, "body": item.body})


def close(repository: str, issue: dict[str, Any]) -> None:
    """Close an issue and say why."""
    target = f"repos/{repository}/issues/{issue['number']}"
    gh(f"{target}/comments", payload={"body": "The deviation entry changed or was removed."})
    gh(target, "--method", "PATCH", payload={"state": "closed"})


def sync(repository: str, wanted: list[Reminder], dry_run: bool) -> None:
    """Create, update, and close issues so that they match the reminders.

    Args:
        repository: ``owner/name``.
        wanted: Reminders that have to be open.
        dry_run: Print the changes only.
    """
    known = open_reminders(repository)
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
            close(repository, issue)


def main(argv: list[str], today: dt.date | None = None) -> int:
    """Read the deviations and sync the issues."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--days", type=int, default=8)
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args(argv)
    try:
        wanted = due(options.root, options.days, today or dt.datetime.now(dt.UTC).date())
    except (OSError, AttributeError, KeyError, TypeError, ValueError) as error:
        print(f"::error::docs/guardrail-deviations.yml: {error}")
        return 1
    sync(options.repository, wanted, options.dry_run)
    print(f"{len(wanted)} deviations are due within {options.days} days")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
