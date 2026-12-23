#!/usr/bin/env python3
"""Open an issue for each supported version that is close to its end of life.

The versions come from a file of the repository, so the watch follows what is in
use. Without a pattern the file has one version per line, and ``#`` starts a
comment. With a pattern, group 1 of each match is a version, so the file can be a
Dockerfile, a workflow, or JSON.

The dates come from https://endoflife.date. A version that it does not know, an
answer that is not a table, and a file without a version fail, and no issue
changes then (CI-035).
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path
from typing import Any

from eol_table import NO_DATE, cycle_of, end_of, fetch, lines_of, text_of
from tracking_issues import Reminder, sync

MARKER = "<!-- eol-watch:{} -->"


def read_versions(path: Path, pattern: str) -> list[str]:
    """Return each version of the file once, in its order.

    Args:
        path: File of the caller.
        pattern: Regular expression with one group, or empty for a plain list.

    Raises:
        ValueError: The pattern has no single group, or the file names no version.
    """
    text = path.read_text(encoding="utf-8")
    if pattern:
        compiled = re.compile(pattern, re.MULTILINE)
        if compiled.groups != 1:
            raise ValueError(f"the pattern needs one group, and it has {compiled.groups}")
        found = [match.group(1) or "" for match in compiled.finditer(text)]
    else:
        found = [line.split("#")[0].strip() for line in text.splitlines()]
    versions = list(dict.fromkeys(filter(None, found)))
    if not versions:
        raise ValueError(f"{path} names no version")
    return versions


def ends_of(versions: list[str], lines: dict[str, Any]) -> dict[str, dt.date | None]:
    """Return the end of life of the release line of each version.

    Raises:
        ValueError: The messages of every version that has no answer.
    """
    ends: dict[str, dt.date | None] = {}
    problems = []
    for version in versions:
        try:
            cycle = cycle_of(version, lines)
            ends[cycle] = end_of(cycle, lines)
        except ValueError as error:
            problems.append(str(error))
    if problems:
        raise ValueError("; ".join(problems))
    return ends


def reminder(product: str, cycle: str, end: dt.date, today: dt.date, source: str) -> Reminder:
    """Return the issue for one release line. The marker differs before and after the end."""
    state, verb = ("past", "reached") if end < today else ("soon", "reaches")
    title = f"{product} {cycle} {verb} its end of life"
    if end != NO_DATE:
        title += f" on {end}"
    marker = MARKER.format(f"{product}:{source}:{cycle}:{state}")
    lines = [
        marker,
        f"{title}, according to [endoflife.date](https://endoflife.date/{product}). It is in use in `{source}`.",
        "",
        "Move to a supported version, and change the file. This issue closes on the next run after that.",
    ]
    return Reminder(title, "\n".join(lines), marker)


def main(argv: list[str], today: dt.date | None = None) -> int:
    """Read the versions, compare them with the table, and sync the issues."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--product", required=True)
    parser.add_argument("--versions-file", type=Path, required=True)
    parser.add_argument("--versions-pattern", default="")
    parser.add_argument("--warn-days", type=int, default=90)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args(argv)
    now = today or dt.datetime.now(dt.UTC).date()
    try:
        versions = read_versions(options.versions_file, options.versions_pattern)
        ends = ends_of(versions, lines_of(fetch(options.product)))
    except (OSError, ValueError, re.error) as error:
        print(f"::error::{error}")
        return 1
    limit = now + dt.timedelta(days=options.warn_days)
    dated = {cycle: end for cycle, end in ends.items() if end is not None}
    print(*(f"{options.product} {cycle}: end of life {text_of(end)}" for cycle, end in ends.items()), sep="\n")
    source = str(options.versions_file)
    wanted = [reminder(options.product, cycle, end, now, source) for cycle, end in dated.items() if end <= limit]
    head = MARKER.split("{}", maxsplit=1)[0] + f"{options.product}:{source}:"
    sync(options.repository, wanted, head, "The version is not in use any more, or its date changed.", options.dry_run)
    print(f"{len(versions)} versions, {len(wanted)} within {options.warn_days} days of their end of life or past it")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
