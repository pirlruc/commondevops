#!/usr/bin/env python3
"""Keep one issue open for each deviation that is close to its review date.

The horizon check fails only after the date has passed, and it then stops a
change that has nothing to do with it. This reminder opens an issue some days
before, updates it on later runs, and closes it when the entry changed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any

import yaml
from tracking_issues import Reminder, sync

MARKER = "<!-- deviation-review:{} -->"
HEAD = MARKER.split("{}", maxsplit=1)[0]
_IGNORE_FILES = ("**/.trivyignore*", "**/.grype.yaml", "**/.semgrepignore", "**/.hadolint.yaml")
# Other repositories, installed packages, and git itself. Their ignores are not ours.
_SKIPPED_FOLDERS = ("/.git/", "/.venv/", "/node_modules/")
_SUBMODULES = ("docs/guardrails/", ".github/scaffold/")


def _date(entry: dict[str, Any]) -> dt.date:
    """Return the review date of one entry."""
    value = entry.get("review")
    # A datetime is also a date, and it does not compare with one.
    if isinstance(value, dt.datetime):
        raise ValueError(f"{entry.get('id')}: review is a date and a time, write YYYY-MM-DD")
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        raise ValueError(f"{entry.get('id')} has no review date") from None


def _is_own(path: str) -> bool:
    """Return whether a repo-relative path belongs to the repository."""
    return not path.startswith(_SUBMODULES) and not any(folder in f"/{path}" for folder in _SKIPPED_FOLDERS)


def _ignore_files(root: Path) -> list[Path]:
    """Return the scanner ignore files of the repository."""
    found = {path for pattern in _IGNORE_FILES for path in root.glob(pattern)}
    return sorted(path for path in found if _is_own(path.relative_to(root).as_posix()))


def ignore_lines(root: Path, ident: str) -> list[str]:
    """Return ``file:line: id`` for each scanner ignore that cites a deviation."""
    found: list[str] = []
    for path in _ignore_files(root):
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
    sync(options.repository, wanted, HEAD, "The deviation entry changed or was removed.", options.dry_run)
    print(f"{len(wanted)} deviations are due within {options.days} days")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
