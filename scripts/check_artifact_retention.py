#!/usr/bin/env python3
"""Fail when a workflow keeps an artifact longer than the CI profile allows (CI-041).

Every ``actions/upload-artifact`` step of the workflows and of the actions below
``.github`` needs a ``retention-days`` of at most ``actions_artifact_retention_days``.
A step without one gets the repository default, which is up to 90 days. When the
value is an input, its default counts, because the caller owns any other value.

A repository that needs longer records a deviation with the id CI-041 and the key
``actions_artifact_retention_days``. Its ``repo_value`` is then the limit.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

KEY = "actions_artifact_retention_days"
PROFILE = Path(__file__).with_name("ci.profile.thresholds.yml")
_INPUT = re.compile(r"\$\{\{\s*inputs\.([A-Za-z0-9_-]+)\s*\}\}")


def _load(path: Path) -> dict[Any, Any]:
    """Parse one YAML file."""
    parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    return parsed if isinstance(parsed, dict) else {}


def limit(root: Path) -> int:
    """Return the limit in days: the profile value, or that of a recorded deviation.

    Args:
        root: Checkout of the caller.
    """
    path = root / "docs" / "guardrail-deviations.yml"
    entries = (_load(path).get("deviations") or []) if path.is_file() else []
    for entry in entries:
        if entry.get("id") == "CI-041" and entry.get("key") == KEY:
            return int(entry["repo_value"])
    return int(_load(PROFILE)[KEY])


def _inputs(document: dict[Any, Any]) -> dict[str, Any]:
    """Return the inputs of a reusable workflow or of an action."""
    triggers = document.get("on", document.get(True))
    call = triggers.get("workflow_call") if isinstance(triggers, dict) else None
    return (call or {}).get("inputs") or document.get("inputs") or {}


def _steps(document: dict[Any, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield each step with the name of its job. An action has one list of steps."""
    jobs = document.get("jobs") or {"action": document.get("runs") or {}}
    for name, job in jobs.items():
        for step in job.get("steps") or []:
            yield name, step


def _days(value: Any, inputs: dict[str, Any]) -> tuple[int | None, str]:
    """Return the days that a value stands for, and where they come from.

    Args:
        value: ``retention-days`` as written.
        inputs: Declared inputs of the file.

    Returns:
        None for the days when no number is known.
    """
    source = "retention-days"
    if found := _INPUT.fullmatch(str(value).strip()):
        source = f"the default of the input {found.group(1)}"
        value = (inputs.get(found.group(1)) or {}).get("default")
    text = str(value).strip()
    return (int(text) if text.isdigit() else None), source


def problems(document: dict[Any, Any], most: int) -> tuple[int, list[str]]:
    """Return the number of upload steps and one line for each that is wrong.

    Args:
        document: One parsed workflow or action.
        most: Days that an artifact may stay.
    """
    count, found = 0, []
    for name, step in _steps(document):
        if not str(step.get("uses", "")).startswith("actions/upload-artifact@"):
            continue
        count += 1
        days, source = _days((step.get("with") or {}).get("retention-days"), _inputs(document))
        # 0 means the repository default.
        if not days:
            found.append(f"{name}: {source} has no number of days, so the repository default applies (CI-041)")
        elif days > most:
            found.append(f"{name}: {source} is {days} days, more than {most} (CI-041)")
    return count, found


def main(argv: list[str]) -> int:
    """Check every workflow and action of one repository."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path("."))
    root = parser.parse_args(argv).root
    files = sorted((root / ".github" / "workflows").glob("*.y*ml"))
    if not files:
        print(f"error: no workflow in {root} (CI-035)", file=sys.stderr)
        return 1
    files += sorted((root / ".github" / "actions").glob("*/action.y*ml"))
    most = limit(root)
    total, errors = 0, []
    for path in files:
        count, found = problems(_load(path), most)
        total += count
        errors += [f"::error file={path.relative_to(root)}::{item}" for item in found]
    print("\n".join(errors) if errors else f"artifact retention ok ({total} uploads, at most {most} day(s))")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
