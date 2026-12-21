#!/usr/bin/env python3
"""Compare the counts of a canary with their floors (CI-035).

The file is a JSON object with one entry per target:

    {"news": {"count": 12, "floor": 5}, "archive": {"count": 0, "expect_empty": true}}

An empty answer is not an error for the client that reads it, so a drop to zero
needs a floor to be seen. A target that is expected to be empty says so.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _whole(value: Any, least: int) -> bool:
    """Return whether a value is a whole number from ``least`` up. True is not one."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= least


def judge(name: str, entry: Any) -> str:
    """Return what is wrong with one target, or an empty text.

    Args:
        name: Target name.
        entry: The entry of the target.
    """
    if not isinstance(entry, dict) or not _whole(entry.get("count"), 0):
        return f"{name} has no count of 0 or more"
    if entry.get("expect_empty") is True:
        return f"{name} was expected to be empty and has {entry['count']}" if entry["count"] else ""
    if not _whole(entry.get("floor"), 1):
        return f"{name} needs a floor of 1 or more, or expect_empty: true"
    return f"{name} has {entry['count']}, below its floor of {entry['floor']}" if entry["count"] < entry["floor"] else ""


def read_targets(path: Path) -> dict[str, Any]:
    """Return the targets of the file.

    Raises:
        ValueError: The file is missing, is not JSON, or has no target.
    """
    if not path.is_file():
        raise ValueError(f"the command did not write {path}")
    try:
        targets = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"{path} is not JSON: {error}") from error
    if not isinstance(targets, dict) or not targets:
        raise ValueError(f"{path} names no target")
    return targets


def main(argv: list[str]) -> int:
    """Judge every target and name each one that failed."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("counts", type=Path)
    options = parser.parse_args(argv)
    try:
        targets = read_targets(options.counts)
    except ValueError as error:
        print(f"::error::{error}")
        return 1
    problems = [problem for name, entry in targets.items() if (problem := judge(name, entry))]
    print(*(f"::error::{problem}" for problem in problems), f"{len(targets)} targets, {len(problems)} failed", sep="\n")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
